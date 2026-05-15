"""Tests for SPEC-20: Redis-backed embedding cache."""
import json
from unittest.mock import MagicMock, patch


def test_cache_hit_returns_vector_without_calling_api() -> None:
    """When Redis has the vector, embed_documents must NOT be called."""
    from app.rag.embed_cache import embed_batch_with_cache

    cached_vector = [0.1, 0.2, 0.3]
    text = "hello world"

    mock_redis = MagicMock()
    mock_redis.get.return_value = json.dumps(cached_vector).encode()

    with (
        patch("app.rag.embed_cache.get_sync_redis", return_value=mock_redis),
        patch("app.rag.embed_cache.get_embeddings") as mock_emb,
    ):
        result = embed_batch_with_cache([text])

    assert result == [cached_vector]
    mock_emb.return_value.embed_documents.assert_not_called()


def test_cache_miss_calls_api_and_stores_result_in_redis() -> None:
    """On cache miss: embed_documents called; result stored in Redis with TTL."""
    from app.rag.embed_cache import embed_batch_with_cache

    vector = [0.4, 0.5, 0.6]
    text = "new text"

    mock_redis = MagicMock()
    mock_redis.get.return_value = None

    with (
        patch("app.rag.embed_cache.get_sync_redis", return_value=mock_redis),
        patch("app.rag.embed_cache.get_embeddings") as mock_emb,
        patch("app.rag.embed_cache.get_settings") as mock_settings,
    ):
        mock_emb.return_value.embed_documents.return_value = [vector]
        mock_settings.return_value.embedding_cache_ttl_seconds = 86400

        result = embed_batch_with_cache([text])

    assert result == [vector]
    mock_redis.setex.assert_called_once()
    _, ttl, _ = mock_redis.setex.call_args[0]
    assert ttl == 86400


def test_partial_hit_only_embeds_uncached_texts() -> None:
    """Only cache-miss texts are sent to the embedding API."""
    from embeddings.utils import content_hash

    from app.rag.embed_cache import embed_batch_with_cache

    cached_vector = [0.1, 0.2, 0.3]
    new_vector = [0.7, 0.8, 0.9]
    cached_text = "cached text"
    new_text = "uncached text"

    cached_key = f"emb:{content_hash(cached_text)}"
    cache_store = {cached_key: json.dumps(cached_vector).encode()}

    mock_redis = MagicMock()
    mock_redis.get.side_effect = lambda key: cache_store.get(key)

    with (
        patch("app.rag.embed_cache.get_sync_redis", return_value=mock_redis),
        patch("app.rag.embed_cache.get_embeddings") as mock_emb,
        patch("app.rag.embed_cache.get_settings") as mock_settings,
    ):
        mock_emb.return_value.embed_documents.return_value = [new_vector]
        mock_settings.return_value.embedding_cache_ttl_seconds = 86400

        result = embed_batch_with_cache([cached_text, new_text])

    mock_emb.return_value.embed_documents.assert_called_once_with([new_text])
    assert result == [cached_vector, new_vector]


def test_cache_key_uses_emb_prefix_and_same_key_for_get_and_set() -> None:
    """Cache key starts with 'emb:' and the same key is used for get and setex."""
    from app.rag.embed_cache import embed_batch_with_cache

    text = "test content"
    vector = [0.1, 0.2]

    mock_redis = MagicMock()
    mock_redis.get.return_value = None

    with (
        patch("app.rag.embed_cache.get_sync_redis", return_value=mock_redis),
        patch("app.rag.embed_cache.get_embeddings") as mock_emb,
        patch("app.rag.embed_cache.get_settings") as mock_settings,
    ):
        mock_emb.return_value.embed_documents.return_value = [vector]
        mock_settings.return_value.embedding_cache_ttl_seconds = 86400

        embed_batch_with_cache([text])

    get_key = mock_redis.get.call_args[0][0]
    set_key = mock_redis.setex.call_args[0][0]
    assert get_key.startswith("emb:")
    assert set_key == get_key
