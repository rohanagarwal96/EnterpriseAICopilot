"""Tests for the RAG embedding query cache."""
import json
import pytest
from unittest.mock import AsyncMock, patch


# ── hash_query ────────────────────────────────────────────────────────────────

def test_hash_query_is_deterministic() -> None:
    from app.rag.cache import hash_query
    assert hash_query("hello", ["codebase:read"]) == hash_query("hello", ["codebase:read"])


def test_hash_query_scope_order_insensitive() -> None:
    from app.rag.cache import hash_query
    assert hash_query("q", ["a", "b"]) == hash_query("q", ["b", "a"])


def test_hash_query_different_queries_produce_different_keys() -> None:
    from app.rag.cache import hash_query
    assert hash_query("q1", ["s"]) != hash_query("q2", ["s"])


def test_hash_query_different_scopes_produce_different_keys() -> None:
    from app.rag.cache import hash_query
    assert hash_query("q", ["s1"]) != hash_query("q", ["s2"])


def test_hash_query_returns_16_character_hex_string() -> None:
    from app.rag.cache import hash_query
    result = hash_query("test", ["scope:read"])
    assert len(result) == 16
    assert all(c in "0123456789abcdef" for c in result)


# ── cache_get ────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_cache_get_returns_none_on_miss() -> None:
    mock_redis = AsyncMock()
    mock_redis.get.return_value = None
    with patch("app.rag.cache.get_cache_redis", return_value=mock_redis):
        from app.rag.cache import cache_get
        result = await cache_get("rag:codebase:abc123")
    assert result is None


@pytest.mark.asyncio
async def test_cache_get_returns_deserialized_list_on_hit() -> None:
    mock_redis = AsyncMock()
    data = [{"content": "foo", "score": 0.9, "file_path": "f.py"}]
    mock_redis.get.return_value = json.dumps(data)
    with patch("app.rag.cache.get_cache_redis", return_value=mock_redis):
        from app.rag.cache import cache_get
        result = await cache_get("some-key")
    assert result == data


# ── cache_set ────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_cache_set_calls_redis_set_with_serialized_data_and_ttl() -> None:
    mock_redis = AsyncMock()
    chunks = [{"content": "bar", "score": 0.7}]
    with patch("app.rag.cache.get_cache_redis", return_value=mock_redis):
        from app.rag.cache import cache_set
        await cache_set("my-key", chunks, 3600)
    mock_redis.set.assert_awaited_once_with("my-key", json.dumps(chunks), ex=3600)
