"""Tests for SPEC-21: LLM response cache module."""
from collections.abc import Generator
from unittest.mock import AsyncMock, patch

import pytest


@pytest.fixture(autouse=True)
def reset_stats() -> Generator[None, None, None]:
    """Reset module-level counters before and after each test."""
    import app.cache.response_cache as rc

    rc._hits = 0
    rc._misses = 0
    rc._writes = 0
    yield
    rc._hits = 0
    rc._misses = 0
    rc._writes = 0


def test_make_response_key_has_llm_cache_prefix() -> None:
    from app.cache.response_cache import make_response_key

    key = make_response_key("hello", ["codebase:read"], "default")
    assert key.startswith("llm_cache:")


def test_make_response_key_is_deterministic() -> None:
    from app.cache.response_cache import make_response_key

    key1 = make_response_key("hello", ["codebase:read"], "default")
    key2 = make_response_key("hello", ["codebase:read"], "default")
    assert key1 == key2


def test_make_response_key_differs_by_scopes() -> None:
    """Different JWT scopes produce different cache keys (isolation)."""
    from app.cache.response_cache import make_response_key

    key1 = make_response_key("hello", ["codebase:read"], "default")
    key2 = make_response_key("hello", ["jira:read"], "default")
    assert key1 != key2


async def test_response_cache_get_returns_none_on_miss_and_increments_misses() -> None:
    import app.cache.response_cache as rc
    from app.cache.response_cache import response_cache_get

    mock_redis = AsyncMock()
    mock_redis.get.return_value = None

    with patch("app.cache.response_cache.get_cache_redis", return_value=mock_redis):
        result = await response_cache_get("llm_cache:abc123")

    assert result is None
    assert rc._misses == 1
    assert rc._hits == 0


async def test_response_cache_get_returns_text_on_hit_and_increments_hits() -> None:
    import app.cache.response_cache as rc
    from app.cache.response_cache import response_cache_get

    mock_redis = AsyncMock()
    mock_redis.get.return_value = "The answer is 42."

    with patch("app.cache.response_cache.get_cache_redis", return_value=mock_redis):
        result = await response_cache_get("llm_cache:abc123")

    assert result == "The answer is 42."
    assert rc._hits == 1
    assert rc._misses == 0


async def test_response_cache_set_uses_correct_mode_ttl() -> None:
    from app.cache.response_cache import response_cache_set

    mock_redis = AsyncMock()

    with patch("app.cache.response_cache.get_cache_redis", return_value=mock_redis):
        await response_cache_set("llm_cache:abc123", "some text", "query")

    mock_redis.setex.assert_called_once()
    key, ttl, text = mock_redis.setex.call_args[0]
    assert key == "llm_cache:abc123"
    assert ttl == 900  # query mode = 15 min
    assert text == "some text"


def test_get_stats_returns_correct_values() -> None:
    import app.cache.response_cache as rc
    from app.cache.response_cache import get_stats

    rc._hits = 3
    rc._misses = 1
    rc._writes = 2

    stats = get_stats()
    assert stats["hits"] == 3
    assert stats["misses"] == 1
    assert stats["writes"] == 2
    assert stats["hit_rate"] == pytest.approx(0.75)
