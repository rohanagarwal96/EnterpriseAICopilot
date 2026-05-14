"""AST-based Python source file chunker."""
import ast
from pathlib import Path

from embeddings.chunkers import Chunk
from embeddings.utils import count_tokens

_MAX_TOKENS = 400
_OVERLAP_TOKENS = 50


def chunk(text: str, file_path: Path) -> list[Chunk]:
    """Split a Python source file into chunks by top-level definitions."""
    try:
        return _ast_chunk(text, file_path)
    except SyntaxError:
        return _fixed_chunk(text, file_path)


def _ast_chunk(text: str, file_path: Path) -> list[Chunk]:
    """Walk top-level AST nodes and emit one Chunk per function/class definition."""
    tree = ast.parse(text)
    lines = text.splitlines()
    chunks: list[Chunk] = []

    for node in ast.iter_child_nodes(tree):  # top-level only
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        end_line = getattr(node, "end_lineno", len(lines))
        chunk_text = "\n".join(lines[node.lineno - 1 : end_line])
        chunk_type = "class" if isinstance(node, ast.ClassDef) else "function"

        if count_tokens(chunk_text) <= _MAX_TOKENS:
            chunks.append(
                Chunk(
                    text=chunk_text,
                    chunk_type=chunk_type,
                    chunk_name=node.name,
                    line_start=node.lineno,
                    line_end=end_line,
                )
            )
        else:
            # Oversized: split the text into fixed blocks with overlap
            sub = _fixed_chunk(chunk_text, file_path, offset=node.lineno - 1)
            for s in sub:
                s.chunk_name = f"{node.name}:{s.chunk_name}"
            chunks.extend(sub)

    return chunks if chunks else _fixed_chunk(text, file_path)


def _fixed_chunk(text: str, file_path: Path, offset: int = 0) -> list[Chunk]:
    """Split text into fixed-size token windows with overlap; fallback for oversized or unparseable files."""
    import tiktoken

    enc = tiktoken.get_encoding("cl100k_base")
    tokens = enc.encode(text)
    lines = text.splitlines()
    chunks: list[Chunk] = []
    start = 0
    idx = 0
    while start < len(tokens):
        end = min(start + _MAX_TOKENS, len(tokens))
        chunk_text = enc.decode(tokens[start:end])
        chunks.append(
            Chunk(
                text=chunk_text,
                chunk_type="block",
                chunk_name=f"{file_path.name}:{idx}",
                line_start=offset + 1,
                line_end=offset + len(lines),
            )
        )
        start += _MAX_TOKENS - _OVERLAP_TOKENS
        idx += 1
    return chunks
