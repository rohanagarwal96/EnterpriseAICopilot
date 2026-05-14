"""Shared Chunk dataclass for all chunkers."""
from dataclasses import dataclass


@dataclass
class Chunk:
    """A single indexable piece of a source file."""

    text: str
    chunk_type: str   # "function" | "class" | "block" | "section"
    chunk_name: str   # e.g. "DocumentConsumer.try_consume_file"
    line_start: int
    line_end: int
