# SPEC-21 Query Response Cache — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Cache LLM completions in Redis so that repeated identical requests skip the Azure OpenAI call — cache hits on `/api/chat` stream the cached text instantly as SSE; cache hits on `/api/query` return the answer dict immediately.

**Architecture:** A new `backend/app/cache/response_cache.py` module owns key building (`llm_cache:<sha256>`), async get/set (reusing the existing `get_cache_redis()` client), mode-based TTLs, and module-level hit/miss/write counters. The chat route checks/writes the cache around `astream_events`; nl_query does the same around `ainvoke`. `ChatRequest` gains `no_cache: bool = False`. A `GET /api/admin/cache-stats` endpoint reads the counters.

**Tech Stack:** Python 3.11, `hashlib.sha256`, `redis.asyncio` (already present via `get_cache_redis()`), FastAPI `StreamingResponse`, pytest `AsyncMock`.

---

## File Map

| Action | Path | Responsibility |
|--------|------|----------------|
| Create | `backend/app/cache/__init__.py` | Package marker (empty) |
| Create | `backend/app/cache/response_cache.py` | `make_response_key`, `response_cache_get/set`, `get_stats`, counters |
| Modify | `backend/app/models/chat.py` | Add `no_cache: bool = False` to `ChatRequest` |
| Modify | `backend/app/api/routes/chat.py` | Cache read/write around streaming |
| Modify | `backend/app/api/routes/nl_query.py` | Cache read/write around `ainvoke` |
| Modify | `backend/app/api/routes/admin.py` | Add `GET /api/admin/cache-stats` |
| Create | `backend/tests/unit/test_response_cache.py` | 7 unit tests for the cache module |
| Create | `backend/tests/unit/test_cache_stats.py` | 2 tests for the admin endpoint |
| Modify | `backend/tests/unit/test_chat_route.py` | 2 tests for cache hit + no_cache bypass |
| Modify | `backend/tests/unit/test_nl_query.py` | 1 test for cache hit path |

**Key context:**
- `get_cache_redis()` (in `app.rag.cache`) returns an async `Redis` client with `decode_responses=True` — `.get()` returns `str | None`, never `bytes`.
- `build_agent` returns `(agent, audit_cb)` tuple — all mocks must use `return_value=(mock_agent, MagicMock())`.
- `nl_query.py` current return type is `dict[str, str]`, must stay that way.

---

## Task 1: Create the spec branch

- [ ] **Step 1: Create branch**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
git checkout main
git checkout -b spec/21-query-cache
```

Expected: `Switched to a new branch 'spec/21-query-cache'`

---

## Task 2: response_cache.py — cache module (TDD)

**Files:**
- Create: `backend/app/cache/__init__.py`
- Create: `backend/app/cache/response_cache.py`
- Create: `backend/tests/unit/test_response_cache.py`

- [ ] **Step 1: Write failing tests**

Create `backend/tests/unit/test_response_cache.py`:

```python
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
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
cd "C:\Rohan\Enterprise AI Copilot\backend"
pytest tests/unit/test_response_cache.py -v
```

Expected: `ImportError: No module named 'app.cache'`

- [ ] **Step 3: Create the cache package and module**

Create `backend/app/cache/__init__.py` (empty).

Create `backend/app/cache/response_cache.py`:

```python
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
```

**Note:** `get_cache_redis()` uses `decode_responses=True`, so `.get()` returns `str | None` — no `.decode()` needed.

- [ ] **Step 4: Run tests — verify 7 pass**

```bash
pytest tests/unit/test_response_cache.py -v
```

Expected: `7 passed`

- [ ] **Step 5: Run full unit suite — no regressions**

```bash
pytest tests/unit/ -v 2>&1 | tail -10
```

- [ ] **Step 6: Commit**

```bash
git add backend/app/cache/__init__.py \
        backend/app/cache/response_cache.py \
        backend/tests/unit/test_response_cache.py
git commit -m "[SPEC-21] add response_cache module: key building, get/set, stats

- make_response_key: llm_cache:<sha256(msg|sorted_scopes|mode)>
- response_cache_get/set: async Redis via get_cache_redis(), mode-based TTLs
- TTLs: code=30m, docs=60m, query=15m, default=30m
- Module-level hit/miss/write counters; get_stats() returns hit_rate
- 7 unit tests passing"
```

---

## Task 3: Chat route — cache wiring + ChatRequest.no_cache (TDD)

**Files:**
- Modify: `backend/app/models/chat.py`
- Modify: `backend/app/api/routes/chat.py`
- Modify: `backend/tests/unit/test_chat_route.py`

- [ ] **Step 1: Write failing cache tests for the chat route**

Read `backend/tests/unit/test_chat_route.py` to understand the existing `client` fixture and import style. Then **append** these two tests to the end of the file:

```python
async def test_chat_returns_cached_response_without_calling_build_agent(
    client: AsyncClient,
) -> None:
    """On cache hit, response comes from Redis; build_agent must NOT be called."""
    from unittest.mock import AsyncMock, patch

    with (
        patch(
            "app.api.routes.chat.response_cache_get",
            new_callable=AsyncMock,
            return_value="Hello from cache",
        ),
        patch("app.api.routes.chat.build_agent") as mock_build,
    ):
        response = await client.post(
            "/api/chat",
            json={"message": "hello", "session_id": "s1"},
        )

    assert response.status_code == 200
    assert "Hello from cache" in response.text
    mock_build.assert_not_called()


async def test_chat_does_not_check_cache_when_no_cache_is_true(
    client: AsyncClient,
) -> None:
    """When no_cache=True, response_cache_get must NOT be called."""
    from unittest.mock import AsyncMock, MagicMock, patch

    async def _empty_stream(*_args: object, **_kwargs: object) -> object:
        return
        yield  # makes it an async generator

    mock_agent = MagicMock()
    mock_agent.astream_events = _empty_stream

    with (
        patch(
            "app.api.routes.chat.response_cache_get",
            new_callable=AsyncMock,
        ) as mock_get,
        patch(
            "app.api.routes.chat.response_cache_set",
            new_callable=AsyncMock,
        ),
        patch(
            "app.api.routes.chat.build_agent",
            return_value=(mock_agent, MagicMock()),
        ),
    ):
        response = await client.post(
            "/api/chat",
            json={"message": "hello", "session_id": "s1", "no_cache": True},
        )

    assert response.status_code == 200
    mock_get.assert_not_called()
```

- [ ] **Step 2: Run new tests — verify they fail**

```bash
cd "C:\Rohan\Enterprise AI Copilot\backend"
pytest tests/unit/test_chat_route.py::test_chat_returns_cached_response_without_calling_build_agent \
       tests/unit/test_chat_route.py::test_chat_does_not_check_cache_when_no_cache_is_true -v
```

Expected: `ImportError` — `response_cache_get` not yet importable from `app.api.routes.chat`.

- [ ] **Step 3: Add no_cache to ChatRequest**

Replace `backend/app/models/chat.py` entirely:

```python
"""Pydantic models for the chat endpoint."""
from typing import Literal

from pydantic import BaseModel, field_validator


class FileContext(BaseModel):
    """Optional editor context attached to a chat request."""

    current_file_path: str = ""
    current_file_content: str = ""
    cursor_line: int = 0

    @field_validator("current_file_content")
    @classmethod
    def truncate_content(cls, v: str) -> str:
        return v[:2000]


class ChatRequest(BaseModel):
    """Request body for POST /api/chat."""

    message: str
    session_id: str
    mode: Literal["default", "code", "docs", "query"] = "default"
    context: FileContext | None = None
    no_cache: bool = False
```

- [ ] **Step 4: Replace chat.py with cache-aware version**

Replace `backend/app/api/routes/chat.py` entirely:

```python
"""Chat endpoint — streaming SSE response from LangChain agent."""
from collections.abc import AsyncGenerator

import structlog
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig

from app.agent.core import build_agent
from app.api.deps import CurrentUser
from app.cache.response_cache import make_response_key, response_cache_get, response_cache_set
from app.models.auth import UserContext
from app.models.chat import ChatRequest
from app.rag.retriever import retrieve

logger = structlog.get_logger()

router = APIRouter(tags=["chat"])


@router.post("/chat")
async def chat(
    request: ChatRequest,
    user: UserContext = CurrentUser,
) -> StreamingResponse:
    """Stream agent responses as Server-Sent Events (text/event-stream)."""
    message = request.message

    if request.context and request.context.current_file_path:
        file_header = (
            f"[Current file: {request.context.current_file_path}, "
            f"line {request.context.cursor_line}]\n"
        )
        if request.context.current_file_content:
            file_header += f"```\n{request.context.current_file_content}\n```\n"
        message = file_header + "\n" + message

    if request.mode == "code" and request.context and request.context.current_file_content:
        retrieval_query = f"{request.message}\n{request.context.current_file_content}"
        try:
            await retrieve(retrieval_query, scopes=user.scopes)
        except Exception:  # noqa: BLE001
            logger.warning("rag_prewarm_failed", query_len=len(retrieval_query))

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

- [ ] **Step 5: Run all chat tests — verify all pass**

```bash
pytest tests/unit/test_chat_route.py tests/unit/test_code_suggestions.py -v 2>&1 | tail -15
```

Expected: all tests pass, including the 2 new cache tests.

- [ ] **Step 6: Run full unit suite — no regressions**

```bash
pytest tests/unit/ -v 2>&1 | tail -10
```

- [ ] **Step 7: Commit**

```bash
git add backend/app/models/chat.py \
        backend/app/api/routes/chat.py \
        backend/tests/unit/test_chat_route.py
git commit -m "[SPEC-21] add response cache to chat route; ChatRequest.no_cache

- ChatRequest: no_cache: bool = False
- Cache hit: stream cached text as single SSE chunk, skip build_agent
- Cache miss: accumulate tokens, write to Redis in try/else (not on error)
- no_cache=True: skip both read and write
- 2 new chat route cache tests passing"
```

---

## Task 4: NL query route — cache wiring (TDD)

**Files:**
- Modify: `backend/app/api/routes/nl_query.py`
- Modify: `backend/tests/unit/test_nl_query.py`

- [ ] **Step 1: Write a failing cache test for nl_query**

Read `backend/tests/unit/test_nl_query.py` to understand the existing `client` fixture, then **append** this test:

```python
async def test_nl_query_returns_cached_answer_without_calling_build_agent(
    client: AsyncClient,
) -> None:
    """On cache hit, answer comes from Redis; build_agent must NOT be called."""
    from unittest.mock import AsyncMock, patch

    with (
        patch(
            "app.api.routes.nl_query.response_cache_get",
            new_callable=AsyncMock,
            return_value="There are 42 documents.",
        ),
        patch("app.api.routes.nl_query.build_agent") as mock_build,
    ):
        response = await client.post(
            "/api/query",
            json={"question": "how many documents?", "session_id": "s1"},
        )

    assert response.status_code == 200
    assert response.json() == {"answer": "There are 42 documents."}
    mock_build.assert_not_called()
```

- [ ] **Step 2: Run test — verify it fails**

```bash
cd "C:\Rohan\Enterprise AI Copilot\backend"
pytest tests/unit/test_nl_query.py::test_nl_query_returns_cached_answer_without_calling_build_agent -v
```

Expected: `ImportError` — `response_cache_get` not yet in `nl_query.py`.

- [ ] **Step 3: Replace nl_query.py with cache-aware version**

Replace `backend/app/api/routes/nl_query.py` entirely:

```python
"""Natural language database query endpoint."""
from fastapi import APIRouter
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig

from app.agent.core import build_agent
from app.api.deps import CurrentUser
from app.cache.response_cache import make_response_key, response_cache_get, response_cache_set
from app.models.auth import UserContext
from app.models.query import QueryRequest

router = APIRouter(tags=["query"])


@router.post("/query")
async def nl_query(
    request: QueryRequest,
    user: UserContext = CurrentUser,
) -> dict[str, str]:
    """Execute a natural language database query and return formatted results."""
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
    result = await agent.ainvoke(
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

- [ ] **Step 4: Run nl_query tests — verify all pass**

```bash
pytest tests/unit/test_nl_query.py -v
```

Expected: all tests pass including the new cache hit test.

- [ ] **Step 5: Run full unit suite — no regressions**

```bash
pytest tests/unit/ -v 2>&1 | tail -10
```

- [ ] **Step 6: Commit**

```bash
git add backend/app/api/routes/nl_query.py \
        backend/tests/unit/test_nl_query.py
git commit -m "[SPEC-21] add response cache to nl_query route

- Cache hit: return cached answer immediately, skip build_agent
- Cache miss: run agent, cache non-empty answers with query TTL (15 min)
- 1 new nl_query cache test passing"
```

---

## Task 5: Admin cache-stats endpoint (TDD)

**Files:**
- Modify: `backend/app/api/routes/admin.py`
- Create: `backend/tests/unit/test_cache_stats.py`

- [ ] **Step 1: Write failing endpoint tests**

Create `backend/tests/unit/test_cache_stats.py`:

```python
"""Tests for SPEC-21: GET /api/admin/cache-stats endpoint."""
from collections.abc import AsyncGenerator, Generator
from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient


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


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    from app.api.middleware.auth import get_current_user
    from app.main import app
    from app.models.auth import UserContext

    async def _stub_user() -> UserContext:
        return UserContext(
            user_id="test-user",
            scopes=["codebase:read"],
            raw_token="test-token",
        )

    app.dependency_overrides[get_current_user] = _stub_user
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.pop(get_current_user, None)


async def test_cache_stats_returns_hit_miss_counts(client: AsyncClient) -> None:
    """Returns hits, misses, writes, and hit_rate from the response cache module."""
    import app.cache.response_cache as rc

    rc._hits = 4
    rc._misses = 1
    rc._writes = 3

    response = await client.get("/api/admin/cache-stats")

    assert response.status_code == 200
    data = response.json()
    assert data["hits"] == 4
    assert data["misses"] == 1
    assert data["writes"] == 3
    assert abs(data["hit_rate"] - 0.8) < 0.001


async def test_cache_stats_without_auth_returns_401() -> None:
    from app.main import app

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as unauthenticated:
        response = await unauthenticated.get("/api/admin/cache-stats")
    assert response.status_code == 401
```

- [ ] **Step 2: Run tests — verify they fail with 404**

```bash
cd "C:\Rohan\Enterprise AI Copilot\backend"
pytest tests/unit/test_cache_stats.py -v
```

Expected: 404 — route not yet registered.

- [ ] **Step 3: Update admin.py**

Replace `backend/app/api/routes/admin.py` entirely:

```python
"""Admin endpoints — audit log, index status, and cache stats (dev only)."""
import json

from fastapi import APIRouter

from app.api.deps import CurrentUser
from app.api.middleware.audit import _audit_log
from app.cache.response_cache import get_stats
from app.models.auth import UserContext
from app.rag.cache import get_cache_redis

router = APIRouter(tags=["admin"])


@router.get("/admin/audit-log")
async def get_audit_log(user: UserContext = CurrentUser) -> dict[str, list[dict[str, object]]]:
    """Return the last 100 audit events from the in-memory ring buffer.

    Dev only — in production, route to Azure Monitor instead.
    """
    return {"events": [e.model_dump() for e in _audit_log]}


@router.get("/admin/index-status")
async def index_status(user: UserContext = CurrentUser) -> dict[str, object]:
    """Return last incremental index run metadata from Redis.

    Returns status=never_run if no indexing run has completed yet.
    Dev only — in production, query Azure Monitor or a persistent store.
    """
    redis = get_cache_redis()
    raw = await redis.get("index:last_run")
    if not raw:
        return {"status": "never_run"}
    data: dict[str, object] = json.loads(raw)
    return {"status": "ok", **data}


@router.get("/admin/cache-stats")
async def cache_stats(user: UserContext = CurrentUser) -> dict[str, object]:
    """Return LLM response cache hit/miss statistics.

    Counters reset on process restart — use Azure Monitor for production metrics.
    """
    return get_stats()
```

- [ ] **Step 4: Run tests — verify 2 pass**

```bash
pytest tests/unit/test_cache_stats.py -v
```

Expected: `2 passed`

- [ ] **Step 5: Run full unit suite**

```bash
pytest tests/unit/ -v 2>&1 | tail -10
```

Expected: all tests pass (should now be ~155 total).

- [ ] **Step 6: Commit**

```bash
git add backend/app/api/routes/admin.py \
        backend/tests/unit/test_cache_stats.py
git commit -m "[SPEC-21] add GET /api/admin/cache-stats endpoint

- Returns {hits, misses, writes, hit_rate} from response_cache module counters
- Auth-protected via CurrentUser (401 without token)
- 2 endpoint tests passing"
```

---

## Task 6: Pre-merge check + merge + README

- [ ] **Step 1: Run full backend unit test suite with coverage**

```bash
cd "C:\Rohan\Enterprise AI Copilot\backend"
pytest tests/unit/ -v --cov=app --cov-report=term-missing 2>&1 | tail -30
```

Expected: all tests pass (7 + 2 + 3 = 12 new tests), coverage good for new code.

- [ ] **Step 2: Run pre-merge check**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
bash scripts/pre-merge-check.sh
```

Expected: exit 0. Fix any ruff/mypy failures before continuing. Do NOT skip with `--no-verify`.

- [ ] **Step 3: Merge to main**

```bash
git checkout main
git merge spec/21-query-cache
```

- [ ] **Step 4: Update README specs table**

In `README.md`, change the SPEC-21 row:
- FROM: `| SPEC-21 | Query Response Cache | spec/21-query-cache | ⏳ Not Started |`
- TO: `| SPEC-21 | Query Response Cache | spec/21-query-cache | ✅ Complete |`

- [ ] **Step 5: Append changelog entry**

Add to the bottom of the Changelog section:

```markdown
### SPEC-21 — Query Response Cache (merged: 2026-05-15)
- Added backend/app/cache/response_cache.py: make_response_key, response_cache_get/set, get_stats
- Mode-based TTLs: code=30m, docs=60m, query=15m, default=30m; key includes scopes for isolation
- Chat route: cache hit streams cached text as single SSE chunk; miss accumulates and caches on success
- NL query route: cache hit returns answer dict; miss caches non-empty answers
- ChatRequest.no_cache: bool = False — bypasses both read and write
- Added GET /api/admin/cache-stats (hits, misses, writes, hit_rate)
- Tests: 12 new unit tests, all passing
```

- [ ] **Step 6: Commit README**

```bash
git add README.md
git commit -m "[SPEC-21] update README: mark complete, add changelog entry"
```
