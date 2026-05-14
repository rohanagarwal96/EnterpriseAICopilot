from pathlib import Path

from langchain_openai import AzureOpenAIEmbeddings
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchValue

from config import get_settings

COLLECTION = "codebase"
_MAX_CHARS = 8_000


def _get_embeddings() -> AzureOpenAIEmbeddings:
    s = get_settings()
    return AzureOpenAIEmbeddings(
        azure_endpoint=s.azure_openai_endpoint,
        azure_deployment=s.azure_openai_embedding_deployment,
        openai_api_version=s.azure_openai_api_version,
        openai_api_key=s.azure_openai_api_key,
    )


def _get_qdrant() -> AsyncQdrantClient:
    return AsyncQdrantClient(url=get_settings().qdrant_url)


def _repo_path() -> Path:
    return Path(get_settings().paperless_repo_path)


def _safe_resolve(base: Path, relative: str) -> Path:
    resolved = (base / relative).resolve()
    if not str(resolved).startswith(str(base.resolve())):
        raise ValueError(f"path traversal detected: {relative!r}")
    return resolved


async def search_codebase(query: str) -> str:
    vector = await _get_embeddings().aembed_query(query)
    client = _get_qdrant()
    response = await client.query_points(
        collection_name=COLLECTION,
        query=vector,
        limit=8,
        with_payload=True,
    )
    if not response.points:
        return "No results found."
    parts = []
    for r in response.points:
        p = r.payload or {}
        header = f"[{p.get('file_path', 'unknown')}:{p.get('line_start', '?')}]"
        parts.append(f"{header}\n{p.get('content', '')}")
    return "\n\n".join(parts)


async def get_file(file_path: str) -> str:
    base = _repo_path()
    try:
        full = _safe_resolve(base, file_path)
    except ValueError as exc:
        return f"Error: {exc}"
    if not full.exists():
        return f"Error: file not found: {file_path}"
    if not full.is_file():
        return f"Error: not a file: {file_path}"
    content = full.read_text(errors="replace")
    if len(content) > _MAX_CHARS:
        content = content[:_MAX_CHARS] + "\n... [truncated — file exceeds 8 000 chars]"
    return content


async def list_directory(directory_path: str) -> str:
    base = _repo_path()
    try:
        full = _safe_resolve(base, directory_path)
    except ValueError as exc:
        return f"Error: {exc}"
    if not full.exists():
        return f"Error: directory not found: {directory_path!r}"
    if not full.is_dir():
        return f"Error: not a directory: {directory_path!r}"
    entries = sorted(full.iterdir(), key=lambda p: (p.is_file(), p.name))
    if not entries:
        return "(empty directory)"
    return "\n".join("[DIR]  " + e.name if e.is_dir() else "[FILE] " + e.name for e in entries)


async def get_symbol(symbol_name: str) -> str:
    client = _get_qdrant()
    exact, _ = await client.scroll(
        collection_name=COLLECTION,
        scroll_filter=Filter(
            must=[FieldCondition(key="chunk_name", match=MatchValue(value=symbol_name))]
        ),
        limit=3,
        with_payload=True,
    )
    hits = list(exact)
    if not hits:
        vector = await _get_embeddings().aembed_query(symbol_name)
        response = await client.query_points(
            collection_name=COLLECTION,
            query=vector,
            limit=3,
            with_payload=True,
        )
        hits = response.points
    if not hits:
        return f"Symbol not found: {symbol_name!r}"
    parts = []
    for r in hits:
        p = r.payload or {}
        parts.append(f"[{p.get('file_path', '?')}:{p.get('line_start', '?')}]\n{p.get('content', '')}")
    return "\n\n".join(parts)
