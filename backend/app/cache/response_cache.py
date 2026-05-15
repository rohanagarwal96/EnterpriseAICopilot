"""LLM response cache: key building, Redis get/set, and hit/miss statistics."""
import hashlib

from app.rag.cache import get_cache_redis

_MODE_TTL: dict[str, int] = {
    "code": 1800,
    "docs": 3600,
    "query": 900,
    "default": 1800,
}

_hits: int = 0
_misses: int = 0
_writes: int = 0


def make_response_key(message: str, scopes: list[str], mode: str) -> str:
    """Build a Redis key from message content, user scopes, and agent mode.

    Args:
        message: The user message or question text.
        scopes: JWT scope list — sorted before hashing for determinism.
        mode: Agent mode ("default", "code", "docs", "query").

    Returns:
        Redis key with prefix "llm_cache:" followed by a 32-char hex digest.
    """
    payload = message + "|" + ",".join(sorted(scopes)) + "|" + mode
    digest = hashlib.sha256(payload.encode()).hexdigest()[:32]
    return f"llm_cache:{digest}"


async def response_cache_get(key: str) -> str | None:
    """Return cached LLM response text or None on cache miss.

    Increments the global hit or miss counter.

    Args:
        key: Redis key produced by make_response_key.

    Returns:
        Cached response string, or None if not found.
    """
    global _hits, _misses
    redis = get_cache_redis()
    raw: str | None = await redis.get(key)
    if raw is None:
        _misses += 1
        return None
    _hits += 1
    return raw


async def response_cache_set(key: str, text: str, mode: str) -> None:
    """Store an LLM response in Redis with the mode-appropriate TTL.

    Increments the global write counter.

    Args:
        key: Redis key produced by make_response_key.
        text: Full response text to cache.
        mode: Agent mode — determines TTL from _MODE_TTL.
    """
    global _writes
    ttl = _MODE_TTL.get(mode, _MODE_TTL["default"])
    redis = get_cache_redis()
    await redis.setex(key, ttl, text)
    _writes += 1


def get_stats() -> dict[str, object]:
    """Return current cache hit/miss statistics.

    Returns:
        Dict with hits, misses, writes, and hit_rate (0.0 if no requests yet).
    """
    total = _hits + _misses
    return {
        "hits": _hits,
        "misses": _misses,
        "writes": _writes,
        "hit_rate": _hits / total if total > 0 else 0.0,
    }
