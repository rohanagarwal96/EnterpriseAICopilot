# SPEC-21 Design: Query Response Cache

**Date:** 2026-05-15
**Spec:** SPEC-21
**Status:** Approved

---

## Goal

Cache LLM completions in Redis so that repeated identical requests skip the
Azure OpenAI call entirely. A cache hit on `/api/chat` streams the cached text
as a single SSE chunk in sub-millisecond time. A cache hit on `/api/query`
returns the answer dict instantly. Scopes are included in the cache key so
users with different permissions never share cached responses.

---

## Approach

Approach A: New `backend/app/cache/response_cache.py` module. Contains key
building, async get/set (using the existing `get_cache_redis()` client), and
module-level hit/miss/write counters. Mode-based TTLs as a module-level dict.
`rag/cache.py` is untouched — it stays as the RAG chunk cache. The chat and
nl_query routes are updated to check/write the cache. `ChatRequest` gains
`no_cache: bool = False`. A new `GET /api/admin/cache-stats` endpoint is added
to the existing `admin.py`.

Cache key excludes `session_id` — the cache is shared across sessions for
identical (message, scopes, mode) tuples.

---

## Module Structure

```
backend/
├── app/
│   ├── cache/
│   │   ├── __init__.py             new (empty)
│   │   └── response_cache.py       new — key building, get/set, stats counters
│   ├── models/
│   │   └── chat.py                 modified — add no_cache: bool = False
│   ├── api/routes/
│   │   ├── chat.py                 modified — cache read/write around streaming
│   │   ├── nl_query.py             modified — cache read/write around ainvoke
│   │   └── admin.py                modified — add GET /api/admin/cache-stats
└── tests/unit/
    ├── test_response_cache.py       new — 7 unit tests for the cache module
    └── test_cache_stats.py          new — 2 tests for the admin endpoint
```

`rag/cache.py` is **not modified**.

---

## `response_cache.py` — new (`backend/app/cache/response_cache.py`)

```python
"""LLM response cache: key building, Redis get/set, and hit/miss statistics."""
import hashlib
from app.rag.cache import get_cache_redis

_MODE_TTL: dict[str, int] = {
    "code": 1800,     # 30 min
    "docs": 3600,     # 60 min
    "query": 900,     # 15 min
    "default": 1800,  # 30 min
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
    raw = await redis.get(key)
    if raw is None:
        _misses += 1
        return None
    _hits += 1
    return raw.decode() if isinstance(raw, bytes) else str(raw)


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
```

---

## `chat.py` changes

`ChatRequest` gains `no_cache: bool = False` in `backend/app/models/chat.py`.

The chat route is updated to:
1. Compute `cache_key = make_response_key(message, user.scopes, request.mode)` after context building
2. On cache hit (and `no_cache` is False): skip `build_agent`, stream the cached text as one SSE chunk + `[DONE]`
3. On cache miss: stream normally; accumulate tokens; write to Redis in the `else` clause of `try/except` (only runs on success — error responses are never cached)

```python
cache_key = make_response_key(message, user.scopes, request.mode)

if not request.no_cache:
    cached = await response_cache_get(cache_key)
    if cached:
        async def _stream_cached() -> AsyncGenerator[str, None]:
            yield f"data: {cached}\n\n"
            yield "data: [DONE]\n\n"
        return StreamingResponse(_stream_cached(), media_type="text/event-stream")

agent, audit_cb = build_agent(
    request.session_id,
    user_token=user.raw_token,
    user_scopes=user.scopes,
    mode=request.mode,
    user_id=user.user_id,
)
config: RunnableConfig = {
    "configurable": {"thread_id": request.session_id},
    "callbacks": [audit_cb],
}

async def stream_tokens() -> AsyncGenerator[str, None]:
    accumulated: list[str] = []
    try:
        async for event in agent.astream_events(
            {"messages": [HumanMessage(content=message)]},
            config=config,
            version="v2",
        ):
            if event["event"] == "on_chat_model_stream":
                chunk = event["data"]["chunk"]
                if chunk.content:
                    accumulated.append(chunk.content)
                    yield f"data: {chunk.content}\n\n"
    except Exception as exc:  # noqa: BLE001
        yield f"data: [ERROR] {exc}\n\n"
    else:
        if accumulated and not request.no_cache:
            await response_cache_set(cache_key, "".join(accumulated), request.mode)
    yield "data: [DONE]\n\n"

return StreamingResponse(stream_tokens(), media_type="text/event-stream")
```

---

## `nl_query.py` changes

The nl_query route is updated to check the response cache before calling
`build_agent`. `QueryRequest` does NOT gain a `no_cache` field (spec specifies
`no_cache` for `ChatRequest` only):

```python
cache_key = make_response_key(request.question, user.scopes, "query")

cached = await response_cache_get(cache_key)
if cached:
    return {"answer": cached}

agent, audit_cb = build_agent(
    request.session_id,
    user_token=user.raw_token,
    user_scopes=user.scopes,
    mode="query",
    user_id=user.user_id,
)
config: RunnableConfig = {
    "configurable": {"thread_id": request.session_id},
    "callbacks": [audit_cb],
}
result = await agent.ainvoke(  # type: ignore[call-overload]
    {"messages": [HumanMessage(content=request.question)]},
    config=config,
)
answer: str = next(
    (
        m.content
        for m in reversed(result["messages"])
        if isinstance(m, AIMessage) and isinstance(m.content, str)
    ),
    "",
)
if answer:
    await response_cache_set(cache_key, answer, "query")
return {"answer": answer}
```

---

## `admin.py` change — add cache-stats route

```python
from app.cache.response_cache import get_stats

@router.get("/admin/cache-stats")
async def cache_stats(user: UserContext = CurrentUser) -> dict[str, object]:
    """Return LLM response cache hit/miss statistics (resets on process restart)."""
    return get_stats()
```

---

## Testing

### `tests/unit/test_response_cache.py` — 7 tests

| # | Assertion |
|---|-----------|
| 1 | `make_response_key` returns string starting with `"llm_cache:"` |
| 2 | Same message + same scopes + same mode → same key (deterministic) |
| 3 | Different scopes → different key (cache isolation) |
| 4 | `response_cache_get` returns `None` on miss; increments `_misses` |
| 5 | `response_cache_get` returns text on hit; increments `_hits` |
| 6 | `response_cache_set` calls Redis `setex` with correct mode TTL (e.g. `"query"` → 900) |
| 7 | `get_stats` returns correct `hits`, `misses`, `writes`, `hit_rate` |

### `tests/unit/test_cache_stats.py` — 2 tests

| # | Assertion |
|---|-----------|
| 1 | `GET /api/admin/cache-stats` with auth returns `{hits, misses, writes, hit_rate}` |
| 2 | `GET /api/admin/cache-stats` without auth returns 401 |

---

## Out of Scope

- Per-session cache isolation (session_id intentionally excluded from key)
- Cache invalidation / manual cache clear endpoint
- Streaming cached responses at original token rate (single chunk is sufficient)
- `no_cache` flag on `QueryRequest` (spec specifies it only for `ChatRequest`)
- Persistent counter storage (counters reset on restart; Azure Monitor for production)
