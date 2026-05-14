"""Tests for scope-based multi-collection RAG retrieval."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


def _make_qdrant_hit(content: str, scope: str = "codebase:read") -> MagicMock:
    hit = MagicMock()
    hit.score = 0.9
    hit.payload = {
        "content": content,
        "file_path": "src/foo.py",
        "chunk_type": "function",
        "chunk_name": "foo",
        "source": "paperless-ngx",
        "scope": scope,
        "line_start": 1,
        "line_end": 5,
    }
    return hit


def _make_response(hits: list) -> MagicMock:
    r = MagicMock()
    r.points = hits
    return r


@pytest.mark.asyncio
async def test_codebase_scope_only_queries_codebase_collection() -> None:
    mock_qdrant = AsyncMock()
    mock_qdrant.query_points = AsyncMock(
        return_value=_make_response([_make_qdrant_hit("codebase chunk")])
    )
    mock_embed = AsyncMock()
    mock_embed.aembed_query = AsyncMock(return_value=[0.1] * 1536)
    mock_settings = MagicMock()
    mock_settings.enable_query_cache = False

    with (
        patch("app.rag.retriever.get_qdrant", return_value=mock_qdrant),
        patch("app.rag.retriever.get_embeddings", return_value=mock_embed),
        patch("app.rag.retriever.get_settings", return_value=mock_settings),
    ):
        from app.rag.retriever import retrieve
        chunks = await retrieve("test query", scopes=["codebase:read"])

    # Only codebase collection should be queried
    call_collections = [
        call.kwargs["collection_name"]
        for call in mock_qdrant.query_points.call_args_list
    ]
    assert call_collections == ["codebase"]
    assert len(chunks) == 1
    assert chunks[0].content == "codebase chunk"


@pytest.mark.asyncio
async def test_multi_scope_queries_both_collections_and_merges_by_score() -> None:
    codebase_hit = _make_qdrant_hit("codebase chunk", "codebase:read")
    codebase_hit.score = 0.95
    confluence_hit = _make_qdrant_hit("confluence chunk", "confluence:read")
    confluence_hit.score = 0.80

    call_count = 0

    async def mock_query_points(**kwargs: object) -> MagicMock:
        nonlocal call_count
        call_count += 1
        if kwargs.get("collection_name") == "codebase":
            return _make_response([codebase_hit])
        return _make_response([confluence_hit])

    mock_qdrant = AsyncMock()
    mock_qdrant.query_points = mock_query_points
    mock_embed = AsyncMock()
    mock_embed.aembed_query = AsyncMock(return_value=[0.1] * 1536)
    mock_settings = MagicMock()
    mock_settings.enable_query_cache = False

    with (
        patch("app.rag.retriever.get_qdrant", return_value=mock_qdrant),
        patch("app.rag.retriever.get_embeddings", return_value=mock_embed),
        patch("app.rag.retriever.get_settings", return_value=mock_settings),
    ):
        from app.rag.retriever import retrieve
        chunks = await retrieve("test", scopes=["codebase:read", "confluence:read"])

    assert call_count == 2  # both collections queried
    assert chunks[0].content == "codebase chunk"   # higher score first
    assert chunks[1].content == "confluence chunk"


@pytest.mark.asyncio
async def test_empty_scopes_returns_empty_list_without_querying_qdrant() -> None:
    mock_qdrant = AsyncMock()
    mock_embed = AsyncMock()
    mock_settings = MagicMock()
    mock_settings.enable_query_cache = False

    with (
        patch("app.rag.retriever.get_qdrant", return_value=mock_qdrant),
        patch("app.rag.retriever.get_embeddings", return_value=mock_embed),
        patch("app.rag.retriever.get_settings", return_value=mock_settings),
    ):
        from app.rag.retriever import retrieve
        chunks = await retrieve("anything", scopes=[])

    assert chunks == []
    mock_qdrant.query_points.assert_not_called()


@pytest.mark.asyncio
async def test_unknown_scope_is_ignored_and_returns_empty_list() -> None:
    mock_qdrant = AsyncMock()
    mock_embed = AsyncMock()
    mock_settings = MagicMock()
    mock_settings.enable_query_cache = False

    with (
        patch("app.rag.retriever.get_qdrant", return_value=mock_qdrant),
        patch("app.rag.retriever.get_embeddings", return_value=mock_embed),
        patch("app.rag.retriever.get_settings", return_value=mock_settings),
    ):
        from app.rag.retriever import retrieve
        chunks = await retrieve("test", scopes=["nonexistent:scope"])

    assert chunks == []
    mock_qdrant.query_points.assert_not_called()
