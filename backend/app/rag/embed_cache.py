"""Redis-backed embedding cache — skips Azure OpenAI for unchanged content."""
from __future__ import annotations

import json
from typing import cast

import redis
from embeddings.utils import content_hash

from app.config import get_settings
from app.embeddings import get_embeddings

_sync_redis: redis.Redis | None = None


def get_sync_redis() -> redis.Redis:
    """Return module-level sync Redis client (lazy init).

    Uses a sync client because the Celery worker is synchronous.
    The FastAPI app uses the async client in app.rag.cache instead.
    """
    global _sync_redis  # noqa: PLW0603 — intentional module-level singleton
    if _sync_redis is None:
        _sync_redis = redis.Redis.from_url(get_settings().redis_url)
    return _sync_redis


def embed_batch_with_cache(texts: list[str]) -> list[list[float]]:
    """Return embedding vectors, serving cached results from Redis where available.

    Drop-in replacement for get_embeddings().embed_documents(texts). Checks Redis
    for each text's content hash before calling Azure OpenAI. Caches misses with
    embedding_cache_ttl_seconds TTL.

    Args:
        texts: List of text strings to embed.

    Returns:
        List of embedding vectors in the same order as texts.
    """
    r = get_sync_redis()
    ttl = get_settings().embedding_cache_ttl_seconds
    results: list[list[float] | None] = [None] * len(texts)
    miss_indices: list[int] = []
    miss_texts: list[str] = []

    for i, text in enumerate(texts):
        raw = r.get(f"emb:{content_hash(text)}")
        cached: bytes | None = cast(bytes | None, raw)
        if cached is not None:
            results[i] = json.loads(cached)
        else:
            miss_indices.append(i)
            miss_texts.append(text)

    if miss_texts:
        vectors: list[list[float]] = get_embeddings().embed_documents(miss_texts)
        for j, idx in enumerate(miss_indices):
            results[idx] = vectors[j]
            r.setex(
                f"emb:{content_hash(miss_texts[j])}",
                ttl,
                json.dumps(vectors[j]),
            )

    return results  # type: ignore[return-value]
