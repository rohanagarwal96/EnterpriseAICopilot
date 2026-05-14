"""Tests for RAG Pydantic models."""
from app.rag.models import RetrievedChunk


def test_retrieved_chunk_constructs_with_required_fields() -> None:
    chunk = RetrievedChunk(
        content="def foo(): pass",
        file_path="src/foo.py",
        chunk_type="function",
        chunk_name="foo",
        score=0.95,
        source="paperless-ngx",
        scope="codebase:read",
    )
    assert chunk.content == "def foo(): pass"
    assert chunk.score == 0.95
    assert chunk.line_start is None
    assert chunk.line_end is None


def test_retrieved_chunk_constructs_with_optional_line_numbers() -> None:
    chunk = RetrievedChunk(
        content="x = 1",
        file_path="src/x.py",
        chunk_type="block",
        chunk_name="x",
        score=0.5,
        source="paperless-ngx",
        scope="codebase:read",
        line_start=10,
        line_end=20,
    )
    assert chunk.line_start == 10
    assert chunk.line_end == 20
