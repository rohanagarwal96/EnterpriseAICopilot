"""Fixed-size chunker for TypeScript, JavaScript, and similar files."""
from pathlib import Path

import tiktoken

from embeddings.chunkers import Chunk

_CHUNK_TOKENS = 300
_OVERLAP_TOKENS = 50
_ENC = tiktoken.get_encoding("cl100k_base")


def chunk(text: str, file_path: Path) -> list[Chunk]:
    """Split text into fixed-size token chunks with overlap."""
    tokens = _ENC.encode(text)
    lines = text.splitlines()
    chunks: list[Chunk] = []
    start = 0
    idx = 0
    while start < len(tokens):
        end = min(start + _CHUNK_TOKENS, len(tokens))
        chunk_text = _ENC.decode(tokens[start:end])
        chunks.append(
            Chunk(
                text=chunk_text,
                chunk_type="block",
                chunk_name=f"{file_path.name}:{idx}",
                line_start=1,
                line_end=len(lines),
            )
        )
        start += _CHUNK_TOKENS - _OVERLAP_TOKENS
        idx += 1
    return chunks
