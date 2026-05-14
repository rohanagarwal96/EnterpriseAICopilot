"""Shared utilities for the codebase indexer."""
import hashlib
from pathlib import Path

import tiktoken

_ENCODING = tiktoken.get_encoding("cl100k_base")

_LANGUAGE_MAP: dict[str, str] = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".md": "markdown",
    ".html": "html",
}


def content_hash(text: str) -> str:
    """Return a SHA-256 hex digest of text. Deterministic."""
    return hashlib.sha256(text.encode()).hexdigest()


def count_tokens(text: str) -> int:
    """Return token count using cl100k_base (matches text-embedding-3-small)."""
    return len(_ENCODING.encode(text))


def detect_language(file_path: Path) -> str:
    """Return a language string based on file extension."""
    return _LANGUAGE_MAP.get(file_path.suffix.lower(), "unknown")
