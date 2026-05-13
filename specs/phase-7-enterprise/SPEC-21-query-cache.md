# SPEC-21: Query Response Cache

## Goal
Add a Redis-based response cache for LLM completions so that repeated or
near-identical user queries are served instantly without calling Azure OpenAI.
Cache keys incorporate the prompt hash and user scopes so different users with
different permissions never receive each other's cached responses.

## Dependencies
- SPEC-08 (agent core)
- SPEC-02 (Redis running)
- SPEC-17 (scopes available — needed for cache key construction)

## Scope
- LangChain `RedisCache` or custom cache implementation wired into the LLM
- Cache key: `SHA256(prompt + sorted_scopes)`
- Configurable TTL per query type (code: 30min, docs: 60min, query: 15min)
- Cache bypass: `"no_cache": true` flag in request bypasses lookup and write
- Cache metrics logged via structlog (hit/miss counts)
- `GET /api/admin/cache-stats` endpoint returning hit rate and entry count

## Out of Scope
- Semantic similarity caching (exact match only)
- Distributed cache invalidation
- Embedding cache (covered in SPEC-20)

## Acceptance Criteria
1. Sending the same `/api/chat` message twice returns the second response faster (< 100ms)
2. The second response is identical to the first (served from cache)
3. Changing the `scopes` in the JWT produces a cache miss even for the same message
4. `"no_cache": true` in the request bypasses both cache read and write
5. TTL values differ per mode (`code`, `docs`, `query`)
6. `GET /api/admin/cache-stats` returns hit/miss counts and total cached entries
7. `pytest tests/unit/test_response_cache.py -v` passes

## Technical Design

### Cache Key Construction
```python
import hashlib, json

CACHE_TTL_BY_MODE = {
    "code": 1800,    # 30 minutes
    "docs": 3600,    # 60 minutes
    "query": 900,    # 15 minutes
    "default": 1800,
}

def build_cache_key(message: str, scopes: list[str], mode: str) -> str:
    payload = json.dumps({
        "message": message.strip().lower(),
        "scopes": sorted(scopes),
        "mode": mode,
    }, sort_keys=True)
    return "llm_cache:" + hashlib.sha256(payload.encode()).hexdigest()
```

### Cache Middleware in Chat Route
```python
@router.post("/chat")
async def chat(request: ChatRequest, user: UserContext = CurrentUser):
    cache_key = build_cache_key(request.message, user.scopes, request.mode)

    # Cache read
    if not request.no_cache:
        cached = await redis_get(cache_key)
        if cached:
            structlog.get_logger().info("cache_hit", key=cache_key[:16])
            _cache_stats["hits"] += 1
            return StreamingResponse(
                iter([f"data: {cached}\n\ndata: [DONE]\n\n"]),
                media_type="text/event-stream",
            )
        _cache_stats["misses"] += 1

    # Normal agent invocation
    response_text = ""
    async def stream_and_cache():
        nonlocal response_text
        agent = build_agent(...)
        async for chunk in agent.astream(...):
            token = extract_token(chunk)
            if token:
                response_text += token
                yield f"data: {token}\n\n"
        yield "data: [DONE]\n\n"

        # Cache write
        if not request.no_cache and response_text:
            ttl = CACHE_TTL_BY_MODE.get(request.mode, 1800)
            await redis_set(cache_key, response_text, ttl=ttl)
            structlog.get_logger().info("cache_write", key=cache_key[:16], ttl=ttl)

    return StreamingResponse(stream_and_cache(), media_type="text/event-stream")
```

### Cache Stats (in-memory for dev)
```python
_cache_stats = {"hits": 0, "misses": 0}

@router.get("/admin/cache-stats")
async def cache_stats(user: UserContext = CurrentUser):
    total = _cache_stats["hits"] + _cache_stats["misses"]
    hit_rate = _cache_stats["hits"] / total if total > 0 else 0
    entry_count = len(redis_client.keys("llm_cache:*"))
    return {
        "hits": _cache_stats["hits"],
        "misses": _cache_stats["misses"],
        "hit_rate": round(hit_rate, 3),
        "cached_entries": entry_count,
    }
```

### Updated ChatRequest
```python
class ChatRequest(BaseModel):
    message: str
    session_id: str
    mode: Literal["default", "code", "docs", "query"] = "default"
    context: FileContext | None = None
    no_cache: bool = False              # ← new
```

## Test Plan

`tests/unit/test_response_cache.py`:
- Assert cache key changes when scopes change
- Assert cache key changes when mode changes
- Assert same message + same scopes + same mode → same key (deterministic)
- Assert `no_cache: true` skips Redis read and write (mocked Redis)
- Assert cache write occurs after first call (mocked Redis)
- Assert cache read returns stored value on second call

`tests/unit/test_cache_stats.py`:
- Assert hit/miss counts increment correctly
- Assert `/api/admin/cache-stats` returns expected shape

## Files Created / Modified
```
backend/
├── app/
│   ├── api/
│   │   └── routes/
│   │       ├── chat.py       (updated — cache read/write added)
│   │       └── admin.py      (updated — cache-stats endpoint)
│   └── cache/
│       ├── __init__.py       (new)
│       ├── keys.py           (new — build_cache_key)
│       └── redis_cache.py    (new — redis_get, redis_set helpers)
└── tests/
    └── unit/
        ├── test_response_cache.py  (new)
        └── test_cache_stats.py     (new)
```
