"""Permission-scoped Qdrant RAG retriever with Redis caching."""
from qdrant_client.models import FieldCondition, Filter, MatchAny

from app.config import get_settings
from app.embeddings import get_embeddings
from app.rag.cache import cache_get, cache_set, hash_query
from app.rag.models import RetrievedChunk
from app.rag.qdrant_client import get_qdrant


async def retrieve(
    query: str,
    scopes: list[str],
    collection: str = "codebase",
    top_k: int = 8,
) -> list[RetrievedChunk]:
    """Embed query, filter by scope, return top_k relevant chunks (cached).

    Results are ordered by relevance score descending (Qdrant's default).
    Cache is keyed by collection + hash(query, sorted_scopes).

    Args:
        query: The natural language query to embed and search for.
        scopes: List of permission scopes the user holds (e.g. ``["codebase:read"]``).
            Only chunks whose ``scope`` metadata matches one of these values are returned.
        collection: Qdrant collection name to search in. Defaults to ``"codebase"``.
        top_k: Maximum number of chunks to return. Defaults to 8.

    Returns:
        A list of :class:`RetrievedChunk` objects ordered by relevance score descending.
    """
    settings = get_settings()
    cache_key = f"rag:{collection}:{hash_query(query, scopes)}"

    if settings.enable_query_cache:
        cached = await cache_get(cache_key)
        if cached is not None:
            return [RetrievedChunk.model_validate(c) for c in cached]

    query_vector = await get_embeddings().aembed_query(query)

    scope_filter = Filter(
        must=[FieldCondition(key="scope", match=MatchAny(any=scopes))]
    )

    response = await get_qdrant().query_points(
        collection_name=collection,
        query=query_vector,
        query_filter=scope_filter,
        limit=top_k,
        with_payload=True,
    )

    chunks: list[RetrievedChunk] = []
    for r in response.points:
        if r.payload is None:
            continue
        chunks.append(
            RetrievedChunk(
                content=r.payload["content"],
                file_path=r.payload["file_path"],
                chunk_type=r.payload["chunk_type"],
                chunk_name=r.payload.get("chunk_name", ""),
                score=r.score,
                source=r.payload["source"],
                scope=r.payload["scope"],
                line_start=r.payload.get("line_start"),
                line_end=r.payload.get("line_end"),
            )
        )

    if settings.enable_query_cache:
        await cache_set(
            cache_key,
            [c.model_dump() for c in chunks],
            settings.embedding_cache_ttl_seconds,
        )

    return chunks
