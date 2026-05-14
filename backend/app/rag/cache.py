"""Embedding query cache backed by Redis."""
import hashlib
import json

from redis.asyncio import Redis

from app.config import get_settings

_redis: Redis | None = None


def get_cache_redis() -> Redis:
    """Return the module-level Redis singleton, creating it on first call."""
    global _redis  # noqa: PLW0603 — intentional module-level singleton
    if _redis is None:
        _redis = Redis.from_url(get_settings().redis_url, decode_responses=True)
    return _redis


def hash_query(query: str, scopes: list[str]) -> str:
    """16-char hex digest of query + sorted scopes — cache-key safe."""
    payload = json.dumps({"q": query, "s": sorted(scopes)}, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


async def cache_get(key: str) -> list[dict[str, object]] | None:
    """Return cached JSON list or None on miss.

    Returns None on Redis connection errors (e.g., closed event loop in tests).
    """
    try:
        raw = await get_cache_redis().get(key)
        if raw is None:
            return None
        result: list[dict[str, object]] = json.loads(raw)
        return result
    except (RuntimeError, Exception) as e:  # RuntimeError: Event loop is closed
        # Silently fail on connection errors — cache miss, query proceeds
        return None


async def cache_set(key: str, data: list[dict[str, object]], ttl: int) -> None:
    """Serialize and store data with the given TTL (seconds).

    Silently fails on Redis connection errors (e.g., closed event loop in tests).
    """
    try:
        await get_cache_redis().set(key, json.dumps(data), ex=ttl)
    except (RuntimeError, Exception):  # RuntimeError: Event loop is closed
        # Silently fail on connection errors — just skip caching
        pass
