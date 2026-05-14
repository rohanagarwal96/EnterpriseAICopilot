#!/usr/bin/env python3
"""Index the paperless-ngx codebase into Qdrant for RAG retrieval."""
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Callable, Optional

# Path surgery: expose 'embeddings.*' and 'app.*' from any CWD
_SCRIPT_DIR = Path(__file__).parent
_REPO_ROOT = _SCRIPT_DIR.parent
# Remove script dir if auto-added (prevents 'embeddings.embeddings.*' double-import)
if str(_SCRIPT_DIR) in sys.path:
    sys.path.remove(str(_SCRIPT_DIR))
sys.path.insert(0, str(_REPO_ROOT))           # for 'from embeddings.xxx import'
sys.path.insert(0, str(_REPO_ROOT / "backend"))  # for 'from app.xxx import'

import typer
from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TaskProgressColumn, TextColumn
from qdrant_client.models import PointStruct

from app.config import get_settings
from embeddings.chunkers import Chunk
from embeddings.chunkers.markdown_chunker import chunk as md_chunk
from embeddings.chunkers.python_chunker import chunk as py_chunk
from embeddings.chunkers.ts_chunker import chunk as ts_chunk
from embeddings.qdrant_helper import QdrantHelper
from embeddings.utils import content_hash, detect_language

_SUPPORTED_EXTENSIONS = {".py", ".ts", ".tsx", ".js", ".jsx", ".md", ".html"}
_CHUNKERS: dict[str, Callable[[str, Path], list[Chunk]]] = {
    "python": py_chunk,
    "typescript": ts_chunk,
    "javascript": ts_chunk,
    "markdown": md_chunk,
}

app = typer.Typer(add_completion=False)
console = Console()


def _get_repo_commit(repo_path: Path) -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip() if result.returncode == 0 else "unknown"


def _make_point_id(hash_str: str) -> str:
    """Deterministic UUID from first 32 hex chars of hash."""
    return str(uuid.UUID(hash_str[:32]))


def run_indexer(
    repo_path: Path,
    collection: str,
    qdrant_url: str,
    full_reindex: bool,
    dry_run: bool,
    embed_fn: Optional[Callable[[list[str]], list[list[float]]]] = None,
) -> dict[str, int]:
    """Core indexing logic. Returns {new, skipped, deleted} counts.

    embed_fn: override for testing (defaults to get_embeddings().embed_documents).
    """
    helper = QdrantHelper(qdrant_url)

    if not dry_run:
        helper.ensure_collection(collection, vector_size=1536, recreate=full_reindex)

    repo_commit = _get_repo_commit(repo_path)

    if embed_fn is None:
        from app.embeddings import get_embeddings
        embed_fn = get_embeddings().embed_documents

    source_files = [
        f for f in repo_path.rglob("*")
        if f.is_file() and f.suffix in _SUPPORTED_EXTENSIONS
    ]

    total_new = total_skipped = total_deleted = 0

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Indexing...", total=len(source_files))

        for file_path in source_files:
            progress.update(task, advance=1, description=f"[cyan]{file_path.name}[/cyan]")

            try:
                text = file_path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue

            language = detect_language(file_path)
            chunker = _CHUNKERS.get(language, ts_chunk)
            chunks = chunker(text, file_path)
            if not chunks:
                continue

            relative = str(file_path.relative_to(repo_path))

            if dry_run:
                total_new += len(chunks)
                continue

            existing = helper.get_existing_hashes(collection, relative)
            existing_by_hash = {v: k for k, v in existing.items()}

            new_chunks: list[tuple[Chunk, str]] = []
            new_hashes: set[str] = set()
            for ch in chunks:
                h = content_hash(ch.text)
                new_hashes.add(h)
                if h in existing_by_hash:
                    total_skipped += 1
                else:
                    new_chunks.append((ch, h))

            stale_ids = [pid for pid, ph in existing.items() if ph not in new_hashes]
            if stale_ids:
                helper.delete_points(collection, stale_ids)
                total_deleted += len(stale_ids)

            if new_chunks:
                texts = [c.text for c, _ in new_chunks]
                vectors = embed_fn(texts)

                points = [
                    PointStruct(
                        id=_make_point_id(h),
                        vector=vector,
                        payload={
                            "file_path": relative,
                            "relative_path": relative,
                            "language": language,
                            "chunk_type": ch.chunk_type,
                            "chunk_name": ch.chunk_name,
                            "content_hash": h,
                            "source": "paperless-ngx",
                            "repo_commit": repo_commit,
                            "line_start": ch.line_start,
                            "line_end": ch.line_end,
                            "scope": "codebase:read",
                        },
                    )
                    for (ch, h), vector in zip(new_chunks, vectors)
                ]
                helper.upsert_chunks(collection, points)
                total_new += len(new_chunks)

    console.print(
        f"[green]Done[/green]: {total_new} new, {total_skipped} skipped, {total_deleted} deleted"
    )
    return {"new": total_new, "skipped": total_skipped, "deleted": total_deleted}


@app.command()
def main(
    repo_path: Path = typer.Option(..., "--repo-path", help="Path to cloned paperless-ngx repo"),
    collection: str = typer.Option("codebase", help="Qdrant collection name"),
    qdrant_url: Optional[str] = typer.Option(None, help="Qdrant URL (default: from .env)"),
    full_reindex: bool = typer.Option(False, help="Wipe collection and re-index all files"),
    dry_run: bool = typer.Option(False, help="Parse and chunk without writing to Qdrant"),
) -> None:
    """Index a codebase into Qdrant for RAG retrieval."""
    settings = get_settings()
    url = qdrant_url or settings.qdrant_url
    run_indexer(repo_path, collection, url, full_reindex, dry_run)


if __name__ == "__main__":
    app()
