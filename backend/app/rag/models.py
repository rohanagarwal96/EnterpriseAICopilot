"""Pydantic models for the RAG retrieval layer."""
from pydantic import BaseModel


class RetrievedChunk(BaseModel):
    """A single retrieved document chunk returned by the retriever."""

    content: str
    file_path: str
    chunk_type: str
    chunk_name: str
    score: float
    source: str
    scope: str
    line_start: int | None = None
    line_end: int | None = None
