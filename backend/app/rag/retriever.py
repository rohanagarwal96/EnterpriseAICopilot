"""Permission-scoped Qdrant RAG retriever with Redis caching."""
from app.config import get_settings
from app.embeddings import get_embeddings
from app.rag.cache import cache_get, cache_set, hash_query
from app.rag.models import RetrievedChunk
from app.rag.qdrant_client import get_qdrant

SCOPE_COLLECTION_MAP: dict[str, str] = {
    "codebase:read": "codebase",
    "confluence:read": "confluence",
    "jira:read": "jira",
}


async def retrieve(
    query: str,
    scopes: list[str],
    top_k: int = 8,
) -> list[RetrievedChunk]:
    """Return top_k chunks across all collections the user's scopes permit.

    Collection selection is the scope enforcement boundary — no Qdrant metadata
    filter is applied within a collection. Empty or unknown scopes return [].

    Args:
        query: Natural language search query.
        scopes: User's permission scopes from their JWT (e.g. ["codebase:read"]).
        top_k: Maximum chunks to return after merging and re-ranking.

    Returns:
        Chunks sorted by relevance score descending, at most top_k items.
    """
    allowed_collections = [
        SCOPE_COLLECTION_MAP[s] for s in scopes if s in SCOPE_COLLECTION_MAP
    ]
    if not allowed_collections:
        return []

    per_collection_k = max(top_k // len(allowed_collections), 2)
    all_chunks: list[RetrievedChunk] = []
    for collection in allowed_collections:
        chunks = await _retrieve_from_collection(
            query=query,
            collection=collection,
            top_k=per_collection_k,
        )
        all_chunks.extend(chunks)

    return sorted(all_chunks, key=lambda c: c.score, reverse=True)[:top_k]


async def _retrieve_from_collection(
    query: str,
    collection: str,
    top_k: int,
) -> list[RetrievedChunk]:
    """Query a single Qdrant collection and return up to top_k chunks (cached).

    No scope metadata filter is applied — callers are responsible for passing
    only collections the user is permitted to access.
    """
    settings = get_settings()
    # Scope is encoded in the collection name; cache key is collection + query only.
    cache_key = f"rag:{collection}:{hash_query(query, [])}"

    if settings.enable_query_cache:
        cached = await cache_get(cache_key)
        if cached is not None:
            return [RetrievedChunk.model_validate(c) for c in cached]

    query_vector = await get_embeddings().aembed_query(query)

    response = await get_qdrant().query_points(
        collection_name=collection,
        query=query_vector,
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
