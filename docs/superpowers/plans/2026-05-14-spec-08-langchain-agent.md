# SPEC-08 LangChain Agent Core — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the LangGraph ReAct agent with Redis-persisted conversation memory, stub tool registry, and streaming SSE `/api/chat` endpoint replacing the SPEC-07 stub.

**Architecture:** `build_agent()` composes LangGraph's `create_react_agent` with `get_llm(streaming=True)`, stub tools, and `AsyncRedisSaver`; `POST /api/chat` calls `agent.astream_events(version="v2")` and forwards `on_chat_model_stream` events to the client as Server-Sent Events; `session_id` flows as `thread_id` in LangGraph config for Redis-backed conversation history.

**Tech Stack:** LangGraph 1.2+, langgraph-checkpoint-redis, langchain-core, FastAPI StreamingResponse, pytest-asyncio

---

## File Map

| File | Action | Responsibility |
|---|---|---|
| `backend/requirements.txt` | Modify | Add `langgraph-checkpoint-redis>=0.0.6` |
| `backend/app/agent/__init__.py` | Create | Package marker |
| `backend/app/agent/prompts.py` | Create | `SYSTEM_PROMPT` string constant |
| `backend/app/agent/tools.py` | Create | `get_tools(user_token)` stub registry |
| `backend/app/agent/memory.py` | Create | `get_memory() -> AsyncRedisSaver` |
| `backend/app/agent/core.py` | Create | `build_agent(session_id, user_token)` factory |
| `backend/app/models/__init__.py` | Create | Package marker |
| `backend/app/models/chat.py` | Create | `ChatRequest` Pydantic model |
| `backend/app/api/routes/chat.py` | Modify | Replace 501 stub with SSE streaming route |
| `backend/tests/unit/test_agent_memory.py` | Create | Tests for `get_memory()` |
| `backend/tests/unit/test_agent_core.py` | Create | Tests for `build_agent()` |
| `backend/tests/unit/test_chat_route.py` | Create | Tests for `POST /api/chat` SSE |

---

## Task 1: Spec Branch and Requirements

**Files:**
- Modify: `backend/requirements.txt`

- [ ] **Step 1: Create spec branch**

```bash
git checkout main
git checkout -b spec/08-langchain-agent-core
```

- [ ] **Step 2: Append to `backend/requirements.txt`**

Read the file. Append:
```
langgraph-checkpoint-redis>=0.0.6
```

- [ ] **Step 3: Install**

```bash
cd backend && pip install -r requirements.txt --quiet
```

- [ ] **Step 4: Verify AsyncRedisSaver is importable**

```bash
python -c "from langgraph.checkpoint.redis.aio import AsyncRedisSaver; print('ok')"
```

Expected: `ok`

If this fails with `ModuleNotFoundError`, try the alternative import path:
```bash
python -c "from langgraph.checkpoint.redis import AsyncRedisSaver; print('ok')"
```

Note which import path works — use it consistently throughout this spec.

- [ ] **Step 5: Commit**

```bash
git add backend/requirements.txt
git commit -m "[SPEC-08] add langgraph-checkpoint-redis to requirements"
```

---

## Task 2: Agent Package — Prompts, Tools, Memory, Core

**Files:**
- Create: `backend/app/agent/__init__.py`
- Create: `backend/app/agent/prompts.py`
- Create: `backend/app/agent/tools.py`
- Create: `backend/app/agent/memory.py`
- Create: `backend/app/agent/core.py`
- Create: `backend/tests/unit/test_agent_memory.py`
- Create: `backend/tests/unit/test_agent_core.py`

- [ ] **Step 1: Create `backend/app/agent/__init__.py`**

Empty file (0 bytes).

- [ ] **Step 2: Create `backend/app/agent/prompts.py`**

```python
"""System prompt for the enterprise AI copilot agent."""

SYSTEM_PROMPT = """You are an AI copilot for enterprise software developers.
You have access to tools that can search the codebase, query Confluence
documentation, look up Jira tickets, and query databases in natural language.

Always:
- Use tools before answering questions about code, docs, or tickets
- Cite the source of information (file path, Confluence page, Jira ticket ID)
- Be concise and technically precise
- Ask for clarification if a request is ambiguous

Never:
- Invent code that doesn't exist in the indexed codebase
- Make up Jira ticket details
- Execute database queries that modify data (SELECT only)
"""
```

- [ ] **Step 3: Create `backend/app/agent/tools.py`**

```python
"""Tool registry for the LangChain agent. Stub implementations replaced in SPEC-10-12."""
from langchain_core.tools import tool


def get_tools(user_token: str) -> list:
    """Return the list of tools available to the agent for the given user."""

    @tool
    def search_codebase(query: str) -> str:
        """Search the paperless-ngx codebase for relevant code."""
        return f"[STUB — implemented in SPEC-10] query: {query}"

    @tool
    def search_confluence(query: str) -> str:
        """Search Confluence documentation for relevant pages."""
        return f"[STUB — implemented in SPEC-11] query: {query}"

    @tool
    def search_jira(query: str) -> str:
        """Search Jira for relevant tickets."""
        return f"[STUB — implemented in SPEC-12] query: {query}"

    return [search_codebase, search_confluence, search_jira]
```

- [ ] **Step 4: Write failing tests for memory and core**

Create `backend/tests/unit/test_agent_memory.py`:
```python
"""Tests for agent memory module."""
from unittest.mock import MagicMock, patch


def test_get_memory_calls_from_conn_string_with_redis_url() -> None:
    with (
        patch("app.agent.memory.AsyncRedisSaver") as mock_cls,
        patch("app.agent.memory.get_settings") as mock_settings,
    ):
        mock_settings.return_value.redis_url = "redis://localhost:6379/0"
        mock_saver = MagicMock()
        mock_cls.from_conn_string.return_value = mock_saver

        from app.agent.memory import get_memory
        result = get_memory()

    mock_cls.from_conn_string.assert_called_once_with("redis://localhost:6379/0")
    assert result is mock_saver


def test_get_memory_uses_settings_redis_url() -> None:
    with (
        patch("app.agent.memory.AsyncRedisSaver") as mock_cls,
        patch("app.agent.memory.get_settings") as mock_settings,
    ):
        mock_settings.return_value.redis_url = "redis://custom-host:6380/1"
        mock_cls.from_conn_string.return_value = MagicMock()

        from app.agent.memory import get_memory
        get_memory()

    mock_cls.from_conn_string.assert_called_once_with("redis://custom-host:6380/1")
```

Create `backend/tests/unit/test_agent_core.py`:
```python
"""Tests for agent core build_agent factory."""
from unittest.mock import MagicMock, patch


def test_build_agent_returns_agent_from_create_react_agent() -> None:
    with (
        patch("app.agent.core.get_llm") as mock_llm,
        patch("app.agent.core.get_tools") as mock_tools,
        patch("app.agent.core.get_memory") as mock_memory,
        patch("app.agent.core.create_react_agent") as mock_create,
    ):
        mock_agent = MagicMock()
        mock_create.return_value = mock_agent

        from app.agent.core import build_agent
        result = build_agent("session-1", "token-abc")

    mock_create.assert_called_once()
    assert result is mock_agent


def test_build_agent_passes_user_token_to_get_tools() -> None:
    with (
        patch("app.agent.core.get_llm"),
        patch("app.agent.core.get_tools") as mock_tools,
        patch("app.agent.core.get_memory"),
        patch("app.agent.core.create_react_agent"),
    ):
        from app.agent.core import build_agent
        build_agent("session-1", "my-user-token")

    mock_tools.assert_called_once_with(user_token="my-user-token")


def test_build_agent_uses_streaming_llm() -> None:
    with (
        patch("app.agent.core.get_llm") as mock_llm,
        patch("app.agent.core.get_tools"),
        patch("app.agent.core.get_memory"),
        patch("app.agent.core.create_react_agent"),
    ):
        from app.agent.core import build_agent
        build_agent("session-1", "token")

    mock_llm.assert_called_once_with(streaming=True)
```

- [ ] **Step 5: Run — verify FAIL**

```bash
cd backend
python -m pytest tests/unit/test_agent_memory.py tests/unit/test_agent_core.py -v 2>&1 | tail -5
```

Expected: `ModuleNotFoundError: No module named 'app.agent.memory'`

- [ ] **Step 6: Create `backend/app/agent/memory.py`**

```python
"""Conversation memory using LangGraph async Redis checkpointer."""
from langgraph.checkpoint.redis.aio import AsyncRedisSaver

from app.config import get_settings


def get_memory() -> AsyncRedisSaver:
    """Return an async Redis checkpointer for conversation history persistence."""
    return AsyncRedisSaver.from_conn_string(get_settings().redis_url)
```

If `from langgraph.checkpoint.redis.aio import AsyncRedisSaver` fails, use the working import path found in Task 1 Step 4.

- [ ] **Step 7: Create `backend/app/agent/core.py`**

```python
"""LangGraph ReAct agent factory."""
from langgraph.prebuilt import create_react_agent

from app.agent.memory import get_memory
from app.agent.prompts import SYSTEM_PROMPT
from app.agent.tools import get_tools
from app.llm import get_llm


def build_agent(session_id: str, user_token: str):
    """Build a compiled LangGraph ReAct agent for the given session and user."""
    return create_react_agent(
        model=get_llm(streaming=True),
        tools=get_tools(user_token=user_token),
        checkpointer=get_memory(),
        state_modifier=SYSTEM_PROMPT,
    )
```

- [ ] **Step 8: Run — verify 5 tests PASS**

```bash
cd backend
python -m pytest tests/unit/test_agent_memory.py tests/unit/test_agent_core.py -v
```

Expected: `5 passed`

- [ ] **Step 9: Commit**

```bash
git add backend/app/agent/ backend/tests/unit/test_agent_memory.py backend/tests/unit/test_agent_core.py
git commit -m "[SPEC-08] add agent package (prompts, tools, memory, core) -- 5 tests passing"
```

---

## Task 3: ChatRequest Model and Updated Chat Route

**Files:**
- Create: `backend/app/models/__init__.py`
- Create: `backend/app/models/chat.py`
- Modify: `backend/app/api/routes/chat.py`
- Create: `backend/tests/unit/test_chat_route.py`

- [ ] **Step 1: Create `backend/app/models/__init__.py`**

Empty file (0 bytes).

- [ ] **Step 2: Create `backend/app/models/chat.py`**

```python
"""Pydantic models for the chat endpoint."""
from pydantic import BaseModel


class ChatRequest(BaseModel):
    """Request body for POST /api/chat."""

    message: str
    session_id: str
    user_token: str = "dev-token"  # replaced by auth middleware in SPEC-16
```

- [ ] **Step 3: Write failing tests for the chat route**

Create `backend/tests/unit/test_chat_route.py`:
```python
"""Tests for POST /api/chat SSE streaming endpoint."""
from collections.abc import AsyncGenerator
from unittest.mock import MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:  # type: ignore[misc]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def _mock_stream(*args, **kwargs) -> AsyncGenerator[dict, None]:
    """Async generator that yields one token event then stops."""
    chunk = MagicMock()
    chunk.content = "hello"
    yield {"event": "on_chat_model_stream", "data": {"chunk": chunk}}


async def _error_stream(*args, **kwargs) -> AsyncGenerator[dict, None]:
    """Async generator that raises immediately."""
    raise RuntimeError("agent crashed")
    yield  # makes this function an async generator  # noqa: unreachable


async def test_chat_returns_event_stream_content_type(client: AsyncClient) -> None:
    mock_agent = MagicMock()
    mock_agent.astream_events = _mock_stream

    with patch("app.api.routes.chat.build_agent", return_value=mock_agent):
        response = await client.post(
            "/api/chat",
            json={"message": "hi", "session_id": "test-123"},
        )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]


async def test_chat_response_contains_done_sentinel(client: AsyncClient) -> None:
    mock_agent = MagicMock()
    mock_agent.astream_events = _mock_stream

    with patch("app.api.routes.chat.build_agent", return_value=mock_agent):
        response = await client.post(
            "/api/chat",
            json={"message": "hi", "session_id": "test-123"},
        )
    assert "data: [DONE]" in response.text


async def test_chat_response_contains_token_content(client: AsyncClient) -> None:
    mock_agent = MagicMock()
    mock_agent.astream_events = _mock_stream

    with patch("app.api.routes.chat.build_agent", return_value=mock_agent):
        response = await client.post(
            "/api/chat",
            json={"message": "hi", "session_id": "test-123"},
        )
    assert "data: hello" in response.text


async def test_chat_missing_session_id_returns_422(client: AsyncClient) -> None:
    response = await client.post("/api/chat", json={"message": "hi"})
    assert response.status_code == 422


async def test_chat_agent_error_yields_error_then_done(client: AsyncClient) -> None:
    mock_agent = MagicMock()
    mock_agent.astream_events = _error_stream

    with patch("app.api.routes.chat.build_agent", return_value=mock_agent):
        response = await client.post(
            "/api/chat",
            json={"message": "hi", "session_id": "err-session"},
        )
    assert "data: [ERROR]" in response.text
    assert "data: [DONE]" in response.text
```

- [ ] **Step 4: Run — verify new tests FAIL**

```bash
cd backend
python -m pytest tests/unit/test_chat_route.py::test_chat_returns_event_stream_content_type -v 2>&1 | tail -5
```

Expected: test collects but fails with `assert 501 == 200` (the route is still a stub).

- [ ] **Step 5: Replace `backend/app/api/routes/chat.py`**

```python
"""Chat endpoint — streaming SSE response from LangChain agent."""
from collections.abc import AsyncGenerator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage

from app.agent.core import build_agent
from app.models.chat import ChatRequest

router = APIRouter(tags=["chat"])


@router.post("/chat")
async def chat(request: ChatRequest) -> StreamingResponse:
    """Stream agent responses as Server-Sent Events (text/event-stream)."""
    agent = build_agent(request.session_id, request.user_token)
    config = {"configurable": {"thread_id": request.session_id}}

    async def stream_tokens() -> AsyncGenerator[str, None]:
        try:
            async for event in agent.astream_events(
                {"messages": [HumanMessage(content=request.message)]},
                config=config,
                version="v2",
            ):
                if event["event"] == "on_chat_model_stream":
                    chunk = event["data"]["chunk"]
                    if chunk.content:
                        yield f"data: {chunk.content}\n\n"
        except Exception as exc:  # noqa: BLE001 — agent errors must surface to client, not crash the stream
            yield f"data: [ERROR] {exc}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(stream_tokens(), media_type="text/event-stream")
```

- [ ] **Step 6: Run — verify all 5 chat route tests PASS**

```bash
cd backend
python -m pytest tests/unit/test_chat_route.py -v
```

Expected: `5 passed`

- [ ] **Step 7: Run all unit tests to check no regressions**

```bash
cd backend
python -m pytest tests/unit/ -v
```

Expected: all tests pass (previous 12 + 5 memory/core + 5 chat route = 22 total, or close to it).

If `test_app.py::test_chat_stub_returns_501` fails (because the chat route now returns 200 instead of 501), remove that test — the stub has been replaced.

- [ ] **Step 8: Commit**

```bash
git add backend/app/models/ backend/app/api/routes/chat.py backend/tests/unit/test_chat_route.py
git commit -m "[SPEC-08] replace 501 chat stub with SSE streaming route -- 5 new tests passing"
```

---

## Task 4: Docker Streaming Verification

- [ ] **Step 1: Rebuild and restart backend**

```bash
docker compose build backend
docker compose up -d backend --wait
```

Expected: backend reaches `(healthy)`.

- [ ] **Step 2: Verify streaming with curl --no-buffer (AC#6)**

```bash
curl --no-buffer -s -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "hello, who are you?", "session_id": "test-stream-01"}'
```

Expected: SSE lines appear incrementally (tokens stream in, not all at once), ending with:
```
data: [DONE]
```

This confirms genuine per-token streaming from Azure OpenAI through LangGraph to the client.

- [ ] **Step 3: Verify conversation memory (AC#2 and AC#3)**

First message:
```bash
curl --no-buffer -s -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "My favorite color is blue.", "session_id": "memory-test-01"}'
```

Second message in same session:
```bash
curl --no-buffer -s -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What is my favorite color?", "session_id": "memory-test-01"}'
```

Expected: second response references "blue" — history is preserved in Redis.

- [ ] **Step 4: Verify new session starts fresh (AC#4)**

```bash
curl --no-buffer -s -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What is my favorite color?", "session_id": "brand-new-session-99"}'
```

Expected: agent says it does not know (no prior context for this session_id).

---

## Task 5: pre-merge-check, Merge, and README

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Run pre-merge-check.sh**

```bash
bash scripts/pre-merge-check.sh
echo "Exit: $?"
```

Expected: exit 0.

- [ ] **Step 2: Merge to main**

```bash
git checkout main
git merge spec/08-langchain-agent-core
```

- [ ] **Step 3: Update README SPEC-08 row**

Read `README.md`. Find the SPEC-08 row. Change:
```
| SPEC-08 | LangChain Agent Core | spec/08-langchain-agent-core | ⏳ Not Started |
```
To:
```
| SPEC-08 | LangChain Agent Core | spec/08-langchain-agent-core | ✅ Complete |
```

- [ ] **Step 4: Append Changelog entry**

Find `## Changelog`. Append at end:
```markdown
### SPEC-08 — LangChain Agent Core (merged: 2026-05-14)
- Added backend/app/agent/: core.py (build_agent factory), tools.py (3 stub tools), memory.py (AsyncRedisSaver), prompts.py
- Added backend/app/models/chat.py: ChatRequest Pydantic model
- Replaced POST /api/chat 501 stub with SSE streaming via astream_events(version="v2")
- Conversation history persisted in Redis; new session_id starts fresh
- Tests: 2 memory + 3 core + 5 chat route = 10 new unit tests, all passing
- curl --no-buffer verified per-token streaming and Redis memory persistence
```

- [ ] **Step 5: Commit README**

```bash
git add README.md
git commit -m "[SPEC-08] mark complete in README after merge"
```

---

## Self-Review Checklist

- [x] **Spec coverage:**
  - AC1 (POST /api/chat returns SSE): Task 3 chat route + Task 4 Step 2
  - AC2 (follow-up returns prior question): Task 4 Step 3
  - AC3 (history persists across restart): AsyncRedisSaver + Task 4 Step 3
  - AC4 (new session_id starts fresh): Task 4 Step 4
  - AC5 (tool errors handled gracefully): `except Exception` in `stream_tokens()` → `[ERROR]` event
  - AC6 (tokens appear incrementally): `astream_events(version="v2")` + Task 4 Step 2
  - AC7 (`pytest tests/unit/test_agent*.py` passes): Task 2 + Task 3

- [x] **Placeholder scan:** No TBDs. All code blocks complete.

- [x] **Type consistency:**
  - `build_agent(session_id: str, user_token: str)` — defined in Task 2 core.py, called in Task 3 chat.py and tests ✓
  - `get_tools(user_token: str) -> list` — defined in Task 2 tools.py, called in core.py ✓
  - `get_memory() -> AsyncRedisSaver` — defined in Task 2 memory.py, called in core.py ✓
  - `ChatRequest` — defined in Task 3 models/chat.py, used in Task 3 chat.py ✓
  - `SYSTEM_PROMPT: str` — defined in Task 2 prompts.py, used in Task 2 core.py ✓

- [x] **Import path note:** Task 1 Step 4 verifies which import path works for `AsyncRedisSaver`. Task 2 Step 6 says to use the working path. If `langgraph.checkpoint.redis.aio` does not exist, the alternative is `langgraph.checkpoint.redis`. Implementer must check at runtime.
