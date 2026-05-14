"""Integration test: real Qdrant query against the indexed codebase collection.

Prerequisites:
  - Qdrant running with 'codebase' collection re-indexed with content field
  - Real Azure OpenAI credentials in .env (for embedding the query)

Run: cd backend && pytest tests/integration/test_qdrant_retrieval.py -v -m integration
"""
import pytest


@pytest.mark.integration
async def test_retrieve_returns_chunks_for_document_consumption_query() -> None:
    """Real Qdrant query returns at least one RetrievedChunk."""
    from app.rag.retriever import retrieve

    chunks = await retrieve(
        "how does document consumption work",
        scopes=["codebase:read"],
    )
    assert len(chunks) >= 1


@pytest.mark.integration
async def test_retrieve_chunks_have_non_empty_content_field() -> None:
    """All returned chunks have non-empty content — verifies the payload fix."""
    from app.rag.retriever import retrieve

    chunks = await retrieve(
        "document consumption",
        scopes=["codebase:read"],
        top_k=5,
    )
    assert len(chunks) >= 1
    assert all(chunk.content for chunk in chunks), "Found chunk with empty content"


@pytest.mark.integration
async def test_retrieve_results_are_ordered_by_score_descending() -> None:
    """Results come back in descending relevance order."""
    from app.rag.retriever import retrieve

    chunks = await retrieve(
        "document consumption pipeline",
        scopes=["codebase:read"],
        top_k=5,
    )
    if len(chunks) >= 2:
        for i in range(len(chunks) - 1):
            assert chunks[i].score >= chunks[i + 1].score, (
                f"Score out of order at index {i}: {chunks[i].score} < {chunks[i+1].score}"
            )
