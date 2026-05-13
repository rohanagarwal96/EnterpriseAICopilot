# SPEC-09: Vector Database Setup

## Goal
Build the Qdrant client wrapper and RAG retriever that the agent uses to search
the indexed codebase. This spec provides the `retrieve()` function that takes a
query and a permission scope list, and returns the most relevant chunks — ready
to be injected into the agent's context window.

## Dependencies
- SPEC-02 (Qdrant running locally)
- SPEC-03 (embeddings module)
- SPEC-04 (codebase collection populated in Qdrant)

## Scope
- `backend/app/rag/qdrant_client.py` — Qdrant client singleton
- `backend/app/rag/retriever.py` — `retrieve(query, scopes, collection, top_k)` function
- `backend/app/rag/cache.py` — embedding-level query cache using Redis
- Collection initialisation helper (creates collections if they don't exist)
- Metadata filter construction from user scopes
- Result formatting: returns list of `RetrievedChunk` Pydantic models

## Out of Scope
- Permission scope enforcement logic (SPEC-17 extends this module)
- Indexing / upserting (SPEC-04 handles that)
- Confluence or Jira collections (added when MCP servers are built)

## Acceptance Criteria
1. `retrieve("how does document consumption work", scopes=["codebase:read"])` returns a list of `RetrievedChunk` objects
2. Results are ordered by relevance score (highest first)
3. Chunks with `scope` not in the provided `scopes` list are excluded from results
4. A repeated identical query returns cached results (no second embedding call)
5. `top_k` parameter correctly limits the number of results returned
6. `pytest tests/unit/test_retriever.py -v` passes with mocked Qdrant

## Technical Design

### RetrievedChunk model
```python
from pydantic import BaseModel

class RetrievedChunk(BaseModel):
    content: str
    file_path: str
    chunk_type: str
    chunk_name: str
    score: float
    source: str
    scope: str
    line_start: int | None = None
    line_end: int | None = None
```

### Qdrant Client Singleton (app/rag/qdrant_client.py)
```python
from functools import lru_cache
from qdrant_client import QdrantClient as _QdrantClient
from app.config import get_settings

@lru_cache
def get_qdrant() -> _QdrantClient:
    return _QdrantClient(url=get_settings().qdrant_url)
```

### Retriever (app/rag/retriever.py)
```python
async def retrieve(
    query: str,
    scopes: list[str],
    collection: str = "codebase",
    top_k: int = 8,
) -> list[RetrievedChunk]:

    # 1. Check Redis cache
    cache_key = f"rag:{collection}:{hash_query(query, scopes)}"
    cached = await redis_get(cache_key)
    if cached:
        return [RetrievedChunk(**c) for c in cached]

    # 2. Embed the query
    query_vector = await get_embeddings().aembed_query(query)

    # 3. Build scope filter
    scope_filter = Filter(
        must=[FieldCondition(
            key="scope",
            match=MatchAny(any=scopes)
        )]
    )

    # 4. Query Qdrant
    results = get_qdrant().search(
        collection_name=collection,
        query_vector=query_vector,
        query_filter=scope_filter,
        limit=top_k,
        with_payload=True,
    )

    # 5. Format results
    chunks = [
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
        for r in results
    ]

    # 6. Cache results
    await redis_set(cache_key, [c.model_dump() for c in chunks], ttl=3600)

    return chunks
```

### Query Cache (app/rag/cache.py)
Cache key includes query text + scopes list (sorted) to ensure scope changes
bust the cache correctly.

```python
import hashlib, json

def hash_query(query: str, scopes: list[str]) -> str:
    payload = json.dumps({"q": query, "s": sorted(scopes)}, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]
```

TTL: 3600 seconds (1 hour). Configurable via `EMBEDDING_CACHE_TTL_SECONDS`.

### Collection Initialisation Helper
```python
def ensure_collection(name: str, vector_size: int = 1536) -> None:
    """Create collection if it does not exist."""
    client = get_qdrant()
    existing = [c.name for c in client.get_collections().collections]
    if name not in existing:
        client.create_collection(
            collection_name=name,
            vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
        )
```

## Test Plan

`tests/unit/test_retriever.py`:
- Assert `retrieve()` returns `RetrievedChunk` list (mocked Qdrant + embeddings)
- Assert scope filter is correctly constructed and passed to Qdrant
- Assert out-of-scope chunks are excluded
- Assert cached results are returned on second call (mocked Redis)
- Assert `top_k` limits results correctly

`tests/unit/test_rag_cache.py`:
- Assert `hash_query` is deterministic
- Assert different scopes produce different cache keys

`tests/integration/test_qdrant_retrieval.py` (requires Qdrant + indexed data):
- Assert real query against `codebase` collection returns relevant paperless-ngx chunks

## Files Created / Modified
```
backend/
├── app/
│   └── rag/
│       ├── __init__.py        (new)
│       ├── qdrant_client.py   (new)
│       ├── retriever.py       (new)
│       ├── cache.py           (new)
│       └── models.py          (new — RetrievedChunk)
├── requirements.txt           (updated — qdrant-client)
└── tests/
    ├── unit/
    │   ├── test_retriever.py
    │   └── test_rag_cache.py
    └── integration/
        └── test_qdrant_retrieval.py
```
