"""Tests for the RAG retrieve() function."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


def _make_qdrant_hit(
    content: str,
    score: float,
    scope: str = "codebase:read",
    chunk_name: str = "foo",
) -> MagicMock:
    """Build a mock Qdrant ScoredPoint."""
    hit = MagicMock()
    hit.score = score
    hit.payload = {
        "content": content,
        "file_path": "src/foo.py",
        "chunk_type": "function",
        "chunk_name": chunk_name,
        "source": "paperless-ngx",
        "scope": scope,
        "line_start": 1,
        "line_end": 10,
    }
    return hit


def _make_qdrant_response(hits: list) -> MagicMock:
    """Build a mock QueryResponse with .points list."""
    response = MagicMock()
    response.points = hits
    return response


@pytest.mark.asyncio
async def test_retrieve_returns_list_of_retrieved_chunks() -> None:
    mock_qdrant = AsyncMock()
    mock_qdrant.query_points.return_value = _make_qdrant_response(
        [_make_qdrant_hit("def foo(): pass", 0.95)]
    )
    mock_embeddings = AsyncMock()
    mock_embeddings.aembed_query.return_value = [0.1] * 1536
    mock_settings = MagicMock()
    mock_settings.enable_query_cache = False

    with (
        patch("app.rag.retriever.get_qdrant", return_value=mock_qdrant),
        patch("app.rag.retriever.get_embeddings", return_value=mock_embeddings),
        patch("app.rag.retriever.get_settings", return_value=mock_settings),
    ):
        from app.rag.retriever import retrieve
        chunks = await retrieve("find foo", scopes=["codebase:read"])

    assert len(chunks) == 1
    assert chunks[0].content == "def foo(): pass"
    assert chunks[0].score == 0.95
    assert chunks[0].file_path == "src/foo.py"


@pytest.mark.asyncio
async def test_retrieve_passes_top_k_as_limit_to_qdrant() -> None:
    mock_qdrant = AsyncMock()
    mock_qdrant.query_points.return_value = _make_qdrant_response([])
    mock_embeddings = AsyncMock()
    mock_embeddings.aembed_query.return_value = [0.0] * 1536
    mock_settings = MagicMock()
    mock_settings.enable_query_cache = False

    with (
        patch("app.rag.retriever.get_qdrant", return_value=mock_qdrant),
        patch("app.rag.retriever.get_embeddings", return_value=mock_embeddings),
        patch("app.rag.retriever.get_settings", return_value=mock_settings),
    ):
        from app.rag.retriever import retrieve
        await retrieve("q", scopes=["codebase:read"], top_k=3)

    call_kwargs = mock_qdrant.query_points.call_args.kwargs
    assert call_kwargs["limit"] == 3


@pytest.mark.asyncio
async def test_retrieve_scope_filter_uses_match_any_with_provided_scopes() -> None:
    from qdrant_client.models import MatchAny
    mock_qdrant = AsyncMock()
    mock_qdrant.query_points.return_value = _make_qdrant_response([])
    mock_embeddings = AsyncMock()
    mock_embeddings.aembed_query.return_value = [0.0] * 1536
    mock_settings = MagicMock()
    mock_settings.enable_query_cache = False

    with (
        patch("app.rag.retriever.get_qdrant", return_value=mock_qdrant),
        patch("app.rag.retriever.get_embeddings", return_value=mock_embeddings),
        patch("app.rag.retriever.get_settings", return_value=mock_settings),
    ):
        from app.rag.retriever import retrieve
        await retrieve("q", scopes=["codebase:read", "confluence:read"])

    call_kwargs = mock_qdrant.query_points.call_args.kwargs
    scope_filter = call_kwargs["query_filter"]
    condition = scope_filter.must[0]
    assert isinstance(condition.match, MatchAny)
    assert set(condition.match.any) == {"codebase:read", "confluence:read"}


@pytest.mark.asyncio
async def test_retrieve_cache_hit_skips_embedding_call() -> None:
    cached_data = [
        {
            "content": "cached chunk",
            "file_path": "f.py",
            "chunk_type": "function",
            "chunk_name": "f",
            "score": 0.8,
            "source": "paperless-ngx",
            "scope": "codebase:read",
            "line_start": None,
            "line_end": None,
        }
    ]
    mock_settings = MagicMock()
    mock_settings.enable_query_cache = True
    mock_embeddings = AsyncMock()

    with (
        patch("app.rag.retriever.get_settings", return_value=mock_settings),
        patch("app.rag.retriever.cache_get", new=AsyncMock(return_value=cached_data)),
        patch("app.rag.retriever.get_embeddings", return_value=mock_embeddings),
    ):
        from app.rag.retriever import retrieve
        chunks = await retrieve("q", scopes=["codebase:read"])

    mock_embeddings.aembed_query.assert_not_called()
    assert len(chunks) == 1
    assert chunks[0].content == "cached chunk"


@pytest.mark.asyncio
async def test_retrieve_cache_miss_calls_cache_set_with_correct_ttl() -> None:
    mock_qdrant = AsyncMock()
    mock_qdrant.query_points.return_value = _make_qdrant_response(
        [_make_qdrant_hit("result", 0.9)]
    )
    mock_embeddings = AsyncMock()
    mock_embeddings.aembed_query.return_value = [0.0] * 1536
    mock_settings = MagicMock()
    mock_settings.enable_query_cache = True
    mock_settings.embedding_cache_ttl_seconds = 3600
    mock_cache_set = AsyncMock()

    with (
        patch("app.rag.retriever.get_qdrant", return_value=mock_qdrant),
        patch("app.rag.retriever.get_embeddings", return_value=mock_embeddings),
        patch("app.rag.retriever.get_settings", return_value=mock_settings),
        patch("app.rag.retriever.cache_get", new=AsyncMock(return_value=None)),
        patch("app.rag.retriever.cache_set", new=mock_cache_set),
    ):
        from app.rag.retriever import retrieve
        await retrieve("q", scopes=["codebase:read"])

    mock_cache_set.assert_awaited_once()
    assert mock_cache_set.call_args.args[2] == 3600  # ttl is 3rd positional arg


@pytest.mark.asyncio
async def test_retrieve_cache_disabled_skips_both_cache_get_and_cache_set() -> None:
    mock_qdrant = AsyncMock()
    mock_qdrant.query_points.return_value = _make_qdrant_response([])
    mock_embeddings = AsyncMock()
    mock_embeddings.aembed_query.return_value = [0.0] * 1536
    mock_settings = MagicMock()
    mock_settings.enable_query_cache = False
    mock_cache_get = AsyncMock()
    mock_cache_set = AsyncMock()

    with (
        patch("app.rag.retriever.get_qdrant", return_value=mock_qdrant),
        patch("app.rag.retriever.get_embeddings", return_value=mock_embeddings),
        patch("app.rag.retriever.get_settings", return_value=mock_settings),
        patch("app.rag.retriever.cache_get", new=mock_cache_get),
        patch("app.rag.retriever.cache_set", new=mock_cache_set),
    ):
        from app.rag.retriever import retrieve
        await retrieve("q", scopes=["codebase:read"])

    mock_cache_get.assert_not_called()
    mock_cache_set.assert_not_called()
