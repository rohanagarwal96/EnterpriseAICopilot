# SPEC-13 Context-Aware Code Suggestions — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Wire the codebase RAG retriever and `search_codebase` MCP tool into a dedicated `mode="code"` agent flow via `POST /api/chat`, with file context injection into the LLM message and retrieval pre-warming.

**Architecture:** Approach A — `build_agent` gains a `mode` param that selects a system prompt from a `SYSTEM_PROMPTS` dict in `core.py`. The chat route prepends file context to the user message and pre-warms the Redis RAG cache before building the agent. Placeholder prompts for `docs` and `query` modes are defined now; SPEC-14 and SPEC-15 replace them.

**Tech Stack:** FastAPI, LangChain/LangGraph `create_react_agent`, Pydantic v2 `field_validator`, `app.rag.retriever.retrieve`, pytest with `unittest.mock` (`AsyncMock`, `MagicMock`, `patch`), httpx `AsyncClient` + `ASGITransport`.

---

## File Map

| Action | Path | Responsibility |
|--------|------|----------------|
| Modify | `backend/app/models/chat.py` | Add `FileContext`, extend `ChatRequest` with `mode` + `context` |
| Modify | `backend/app/agent/prompts.py` | Rename `SYSTEM_PROMPT→DEFAULT_PROMPT`, add `CODE_SUGGESTION_PROMPT`, add placeholder `DOC_GENERATION_PROMPT`, `NL_QUERY_PROMPT` |
| Modify | `backend/app/agent/core.py` | Add `SYSTEM_PROMPTS` dict, add `mode` param to `build_agent` |
| Modify | `backend/app/api/routes/chat.py` | Context injection + retrieval steering + pass `mode` to `build_agent` |
| Create | `backend/tests/unit/test_code_suggestions.py` | 7 unit tests (models, prompts, core, route) |
| Create | `backend/tests/integration/test_code_suggestions_e2e.py` | 2 integration tests (RAG, file paths) |

---

## Task 1: Create the spec branch

**Files:** none (git only)

- [ ] **Step 1: Create branch from main**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
git checkout main
git pull origin main
git checkout -b spec/13-code-suggestions
```

Expected: `Switched to a new branch 'spec/13-code-suggestions'`

---

## Task 2: FileContext + ChatRequest — data models (TDD)

**Files:**
- Modify: `backend/app/models/chat.py`
- Create: `backend/tests/unit/test_code_suggestions.py`

- [ ] **Step 1: Write failing tests**

Create `backend/tests/unit/test_code_suggestions.py`:

```python
"""Tests for SPEC-13: Context-Aware Code Suggestions."""
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# FileContext + ChatRequest model tests
# ---------------------------------------------------------------------------

def test_file_context_truncates_content_at_2000_chars() -> None:
    from app.models.chat import FileContext

    ctx = FileContext(current_file_content="x" * 3000)
    assert len(ctx.current_file_content) == 2000


def test_file_context_preserves_content_under_limit() -> None:
    from app.models.chat import FileContext

    ctx = FileContext(current_file_content="short content")
    assert ctx.current_file_content == "short content"


def test_chat_request_accepts_mode_code() -> None:
    from app.models.chat import ChatRequest

    req = ChatRequest(message="hi", session_id="s1", mode="code")
    assert req.mode == "code"


def test_chat_request_mode_defaults_to_default() -> None:
    from app.models.chat import ChatRequest

    req = ChatRequest(message="hi", session_id="s1")
    assert req.mode == "default"


def test_chat_request_accepts_file_context() -> None:
    from app.models.chat import ChatRequest, FileContext

    ctx = FileContext(current_file_path="src/paperless/consumer.py", cursor_line=42)
    req = ChatRequest(message="hi", session_id="s1", context=ctx)
    assert req.context is not None
    assert req.context.current_file_path == "src/paperless/consumer.py"
    assert req.context.cursor_line == 42
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
cd backend
pytest tests/unit/test_code_suggestions.py -v
```

Expected: `FAILED` / `ImportError: cannot import name 'FileContext' from 'app.models.chat'`

- [ ] **Step 3: Implement FileContext and update ChatRequest**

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
```

- [ ] **Step 4: Run tests — verify they pass**

```bash
pytest tests/unit/test_code_suggestions.py -v
```

Expected: `5 passed`

- [ ] **Step 5: Verify no regressions in existing chat route tests**

```bash
pytest tests/unit/test_chat_route.py -v
```

Expected: `5 passed` (the existing tests send `{"message": "hi", "session_id": "..."}` which still matches the updated model since `mode` and `context` have defaults)

- [ ] **Step 6: Commit**

```bash
git add backend/app/models/chat.py backend/tests/unit/test_code_suggestions.py
git commit -m "[SPEC-13] add FileContext model and extend ChatRequest with mode/context

- FileContext: current_file_path, current_file_content (truncated 2000 chars), cursor_line
- ChatRequest: mode Literal enum (default/code/docs/query), optional FileContext
- 5 unit tests passing"
```

---

## Task 3: Prompts — rename DEFAULT_PROMPT, add CODE_SUGGESTION_PROMPT (TDD)

**Files:**
- Modify: `backend/app/agent/prompts.py`
- Modify: `backend/app/agent/core.py` (import fix only — no logic change yet)
- Modify: `backend/tests/unit/test_code_suggestions.py` (append prompt tests)

- [ ] **Step 1: Append failing prompt tests to test_code_suggestions.py**

Add to the bottom of `backend/tests/unit/test_code_suggestions.py`:

```python
# ---------------------------------------------------------------------------
# Prompt constants tests
# ---------------------------------------------------------------------------

def test_default_prompt_exists_and_is_non_empty() -> None:
    from app.agent.prompts import DEFAULT_PROMPT

    assert isinstance(DEFAULT_PROMPT, str)
    assert len(DEFAULT_PROMPT) > 20


def test_code_suggestion_prompt_instructs_search_codebase() -> None:
    from app.agent.prompts import CODE_SUGGESTION_PROMPT

    assert "search_codebase" in CODE_SUGGESTION_PROMPT


def test_code_suggestion_prompt_instructs_citing_file_paths() -> None:
    from app.agent.prompts import CODE_SUGGESTION_PROMPT

    assert "file_path" in CODE_SUGGESTION_PROMPT or "file path" in CODE_SUGGESTION_PROMPT.lower()
```

- [ ] **Step 2: Run the new tests — verify they fail**

```bash
pytest tests/unit/test_code_suggestions.py::test_default_prompt_exists_and_is_non_empty \
       tests/unit/test_code_suggestions.py::test_code_suggestion_prompt_instructs_search_codebase \
       tests/unit/test_code_suggestions.py::test_code_suggestion_prompt_instructs_citing_file_paths \
       -v
```

Expected: `ImportError: cannot import name 'DEFAULT_PROMPT' from 'app.agent.prompts'`

- [ ] **Step 3: Update prompts.py — rename + add new constants**

Replace `backend/app/agent/prompts.py` entirely:

```python
"""System prompts for the enterprise AI copilot agent."""

DEFAULT_PROMPT = """You are an AI copilot for enterprise software developers.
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

CODE_SUGGESTION_PROMPT = """You are a code suggestion assistant with access \
to the paperless-ngx codebase.

When asked about code:
1. ALWAYS call search_codebase first to find relevant implementations
2. Base your suggestions on actual code found in the codebase
3. Cite file paths and line numbers for every code reference
4. If the codebase doesn't contain relevant code, say so clearly

Format code suggestions as:
- Explanation of the pattern
- Code block with the suggestion
- Source: <file_path>:<line_start>-<line_end>
"""

# Placeholders — replaced by SPEC-14 and SPEC-15 respectively
DOC_GENERATION_PROMPT = DEFAULT_PROMPT
NL_QUERY_PROMPT = DEFAULT_PROMPT
```

- [ ] **Step 4: Fix the import in core.py (SYSTEM_PROMPT no longer exists)**

In `backend/app/agent/core.py`, change the import line:

Old:
```python
from app.agent.prompts import SYSTEM_PROMPT
```

New:
```python
from app.agent.prompts import DEFAULT_PROMPT
```

And change `prompt=SYSTEM_PROMPT` to `prompt=DEFAULT_PROMPT` in the `create_react_agent` call:

```python
"""LangGraph ReAct agent factory."""
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import create_react_agent

from app.agent.memory import get_memory
from app.agent.prompts import DEFAULT_PROMPT
from app.agent.tools import get_tools
from app.llm import get_llm


def build_agent(
    session_id: str,
    user_token: str,
    user_scopes: list[str],
) -> CompiledStateGraph:  # type: ignore[type-arg]
    """Build a compiled LangGraph ReAct agent for the given session and user."""
    return create_react_agent(
        model=get_llm(streaming=True),
        tools=get_tools(user_token=user_token, user_scopes=user_scopes),
        checkpointer=get_memory(),
        prompt=DEFAULT_PROMPT,
    )
```

- [ ] **Step 5: Run all unit tests — verify new tests pass and no regressions**

```bash
pytest tests/unit/ -v
```

Expected: all previously passing tests still pass + 3 new prompt tests pass

- [ ] **Step 6: Commit**

```bash
git add backend/app/agent/prompts.py backend/app/agent/core.py \
        backend/tests/unit/test_code_suggestions.py
git commit -m "[SPEC-13] rename SYSTEM_PROMPT to DEFAULT_PROMPT; add CODE_SUGGESTION_PROMPT

- DEFAULT_PROMPT: renamed from SYSTEM_PROMPT (same content)
- CODE_SUGGESTION_PROMPT: instructs search_codebase first, cite file_path:line
- DOC_GENERATION_PROMPT, NL_QUERY_PROMPT: placeholder aliases for SPEC-14/15
- core.py import updated; 3 new prompt tests passing"
```

---

## Task 4: Agent core — mode routing in build_agent (TDD)

**Files:**
- Modify: `backend/app/agent/core.py`
- Modify: `backend/tests/unit/test_code_suggestions.py` (append mode routing tests)

- [ ] **Step 1: Append failing mode routing tests**

Add to the bottom of `backend/tests/unit/test_code_suggestions.py`:

```python
# ---------------------------------------------------------------------------
# build_agent mode routing tests
# ---------------------------------------------------------------------------

def test_build_agent_code_mode_uses_code_suggestion_prompt() -> None:
    with (
        patch("app.agent.core.get_llm"),
        patch("app.agent.core.get_tools"),
        patch("app.agent.core.get_memory"),
        patch("app.agent.core.create_react_agent") as mock_create,
    ):
        from app.agent.core import build_agent
        from app.agent.prompts import CODE_SUGGESTION_PROMPT

        build_agent("s1", "tok", user_scopes=[], mode="code")

    _, kwargs = mock_create.call_args
    assert kwargs["prompt"] == CODE_SUGGESTION_PROMPT


def test_build_agent_default_mode_uses_default_prompt() -> None:
    with (
        patch("app.agent.core.get_llm"),
        patch("app.agent.core.get_tools"),
        patch("app.agent.core.get_memory"),
        patch("app.agent.core.create_react_agent") as mock_create,
    ):
        from app.agent.core import build_agent
        from app.agent.prompts import DEFAULT_PROMPT

        build_agent("s1", "tok", user_scopes=[], mode="default")

    _, kwargs = mock_create.call_args
    assert kwargs["prompt"] == DEFAULT_PROMPT


def test_build_agent_unknown_mode_falls_back_to_default_prompt() -> None:
    with (
        patch("app.agent.core.get_llm"),
        patch("app.agent.core.get_tools"),
        patch("app.agent.core.get_memory"),
        patch("app.agent.core.create_react_agent") as mock_create,
    ):
        from app.agent.core import build_agent
        from app.agent.prompts import DEFAULT_PROMPT

        build_agent("s1", "tok", user_scopes=[], mode="not_a_real_mode")

    _, kwargs = mock_create.call_args
    assert kwargs["prompt"] == DEFAULT_PROMPT
```

- [ ] **Step 2: Run the new tests — verify they fail**

```bash
pytest tests/unit/test_code_suggestions.py::test_build_agent_code_mode_uses_code_suggestion_prompt \
       tests/unit/test_code_suggestions.py::test_build_agent_default_mode_uses_default_prompt \
       tests/unit/test_code_suggestions.py::test_build_agent_unknown_mode_falls_back_to_default_prompt \
       -v
```

Expected: `TypeError: build_agent() got an unexpected keyword argument 'mode'`

- [ ] **Step 3: Implement SYSTEM_PROMPTS dict and mode param in core.py**

Replace `backend/app/agent/core.py` entirely:

```python
"""LangGraph ReAct agent factory."""
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import create_react_agent

from app.agent.memory import get_memory
from app.agent.prompts import (
    CODE_SUGGESTION_PROMPT,
    DEFAULT_PROMPT,
    DOC_GENERATION_PROMPT,
    NL_QUERY_PROMPT,
)
from app.agent.tools import get_tools
from app.llm import get_llm

SYSTEM_PROMPTS: dict[str, str] = {
    "default": DEFAULT_PROMPT,
    "code": CODE_SUGGESTION_PROMPT,
    "docs": DOC_GENERATION_PROMPT,
    "query": NL_QUERY_PROMPT,
}


def build_agent(
    session_id: str,
    user_token: str,
    user_scopes: list[str],
    mode: str = "default",
) -> CompiledStateGraph:  # type: ignore[type-arg]
    """Build a compiled LangGraph ReAct agent for the given session and user."""
    system_prompt = SYSTEM_PROMPTS.get(mode, DEFAULT_PROMPT)
    return create_react_agent(
        model=get_llm(streaming=True),
        tools=get_tools(user_token=user_token, user_scopes=user_scopes),
        checkpointer=get_memory(),
        prompt=system_prompt,
    )
```

- [ ] **Step 4: Run all unit tests — verify new tests pass and no regressions**

```bash
pytest tests/unit/ -v
```

Expected: all existing tests pass + 3 new mode routing tests pass.
The existing `test_agent_core.py` calls `build_agent("session-1", "token-abc", user_scopes=["codebase:read"])` without `mode` — this still works because `mode` defaults to `"default"`.

- [ ] **Step 5: Commit**

```bash
git add backend/app/agent/core.py backend/tests/unit/test_code_suggestions.py
git commit -m "[SPEC-13] add mode routing to build_agent

- SYSTEM_PROMPTS dict maps mode strings to prompt constants
- build_agent gains mode param (default='default')
- unknown modes fall back to DEFAULT_PROMPT
- 3 new mode routing tests passing"
```

---

## Task 5: Chat route — context injection + retrieval steering (TDD)

**Files:**
- Modify: `backend/app/api/routes/chat.py`
- Modify: `backend/tests/unit/test_code_suggestions.py` (append route tests)

- [ ] **Step 1: Add httpx import to the top of test_code_suggestions.py**

Open `backend/tests/unit/test_code_suggestions.py` and add this line to the imports block at the top of the file (after the existing `from unittest.mock import AsyncMock, MagicMock, patch` line):

```python
from httpx import ASGITransport, AsyncClient
```

- [ ] **Step 2: Append failing chat route tests**

Add to the bottom of `backend/tests/unit/test_code_suggestions.py`:

```python
# ---------------------------------------------------------------------------
# Chat route: context injection + retrieval steering tests
# ---------------------------------------------------------------------------

from app.api.middleware.auth import get_current_user
from app.main import app
from app.models.auth import UserContext


def _stub_user() -> UserContext:
    return UserContext(
        user_id="test-user",
        scopes=["codebase:read", "confluence:read", "jira:read"],
        raw_token="test-token",
    )


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:  # type: ignore[misc]
    app.dependency_overrides[get_current_user] = _stub_user
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.pop(get_current_user, None)


async def _noop_stream(*args: object, **kwargs: object) -> AsyncGenerator[dict, None]:
    """Async generator that yields nothing (for capture-only tests)."""
    return
    yield  # noqa: unreachable — makes this an async generator


async def _token_stream(*args: object, **kwargs: object) -> AsyncGenerator[dict, None]:
    """Async generator that yields one token event."""
    chunk = MagicMock()
    chunk.content = "hello"
    yield {"event": "on_chat_model_stream", "data": {"chunk": chunk}}


async def test_chat_route_prepends_file_path_and_cursor_to_message(
    client: AsyncClient,
) -> None:
    captured_content: list[str] = []

    async def capturing_stream(*args: object, **kwargs: object) -> AsyncGenerator[dict, None]:
        input_dict = args[0]  # type: ignore[index]
        for msg in input_dict["messages"]:  # type: ignore[attr-defined]
            captured_content.append(msg.content)  # type: ignore[attr-defined]
        return
        yield  # noqa: unreachable

    mock_agent = MagicMock()
    mock_agent.astream_events = capturing_stream

    with patch("app.api.routes.chat.build_agent", return_value=mock_agent):
        await client.post(
            "/api/chat",
            json={
                "message": "what does this do?",
                "session_id": "s1",
                "mode": "code",
                "context": {
                    "current_file_path": "src/paperless/consumer.py",
                    "cursor_line": 15,
                    "current_file_content": "",
                },
            },
        )

    assert len(captured_content) == 1
    assert "[Current file: src/paperless/consumer.py, line 15]" in captured_content[0]
    assert "what does this do?" in captured_content[0]


async def test_chat_route_includes_file_content_as_fenced_block(
    client: AsyncClient,
) -> None:
    captured_content: list[str] = []

    async def capturing_stream(*args: object, **kwargs: object) -> AsyncGenerator[dict, None]:
        input_dict = args[0]  # type: ignore[index]
        for msg in input_dict["messages"]:  # type: ignore[attr-defined]
            captured_content.append(msg.content)  # type: ignore[attr-defined]
        return
        yield  # noqa: unreachable

    mock_agent = MagicMock()
    mock_agent.astream_events = capturing_stream

    with patch("app.api.routes.chat.build_agent", return_value=mock_agent):
        await client.post(
            "/api/chat",
            json={
                "message": "explain this",
                "session_id": "s2",
                "mode": "code",
                "context": {
                    "current_file_path": "src/foo.py",
                    "cursor_line": 5,
                    "current_file_content": "def consume(): pass",
                },
            },
        )

    assert len(captured_content) == 1
    assert "def consume(): pass" in captured_content[0]
    assert "```" in captured_content[0]


async def test_chat_route_leaves_message_unchanged_without_file_path(
    client: AsyncClient,
) -> None:
    captured_content: list[str] = []

    async def capturing_stream(*args: object, **kwargs: object) -> AsyncGenerator[dict, None]:
        input_dict = args[0]  # type: ignore[index]
        for msg in input_dict["messages"]:  # type: ignore[attr-defined]
            captured_content.append(msg.content)  # type: ignore[attr-defined]
        return
        yield  # noqa: unreachable

    mock_agent = MagicMock()
    mock_agent.astream_events = capturing_stream

    with patch("app.api.routes.chat.build_agent", return_value=mock_agent):
        await client.post(
            "/api/chat",
            json={"message": "original message", "session_id": "s3"},
        )

    assert len(captured_content) == 1
    assert captured_content[0] == "original message"


async def test_chat_route_calls_retrieve_in_code_mode_with_file_content(
    client: AsyncClient,
) -> None:
    mock_agent = MagicMock()
    mock_agent.astream_events = _token_stream

    with (
        patch("app.api.routes.chat.build_agent", return_value=mock_agent),
        patch("app.api.routes.chat.retrieve", new_callable=AsyncMock) as mock_retrieve,
    ):
        mock_retrieve.return_value = []
        await client.post(
            "/api/chat",
            json={
                "message": "how does OCR work?",
                "session_id": "s4",
                "mode": "code",
                "context": {
                    "current_file_path": "src/foo.py",
                    "cursor_line": 5,
                    "current_file_content": "def ocr_process(): pass",
                },
            },
        )

    mock_retrieve.assert_called_once()
    query_arg = mock_retrieve.call_args[0][0]
    assert "how does OCR work?" in query_arg
    assert "def ocr_process(): pass" in query_arg


async def test_chat_route_does_not_call_retrieve_without_file_content(
    client: AsyncClient,
) -> None:
    mock_agent = MagicMock()
    mock_agent.astream_events = _token_stream

    with (
        patch("app.api.routes.chat.build_agent", return_value=mock_agent),
        patch("app.api.routes.chat.retrieve", new_callable=AsyncMock) as mock_retrieve,
    ):
        await client.post(
            "/api/chat",
            json={"message": "hi", "session_id": "s5", "mode": "code"},
        )

    mock_retrieve.assert_not_called()
```

- [ ] **Step 3: Run the new tests — verify they fail**

```bash
pytest tests/unit/test_code_suggestions.py -k "test_chat_route" -v
```

Expected: Tests fail because the route still uses `request.message` directly and doesn't import `retrieve`.

Specifically expect:
- The file-path/cursor tests will fail because the message is not modified
- The `retrieve` tests will fail because `retrieve` is not imported in the route

- [ ] **Step 4: Implement context injection and retrieval steering in chat.py**

Replace `backend/app/api/routes/chat.py` entirely:

```python
"""Chat endpoint — streaming SSE response from LangChain agent."""
from collections.abc import AsyncGenerator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig

from app.agent.core import build_agent
from app.api.deps import CurrentUser
from app.models.auth import UserContext
from app.models.chat import ChatRequest
from app.rag.retriever import retrieve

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
        # Pre-warms the backend RAG Redis cache (keyed by query+scopes).
        # Note: the agent's search_codebase tool routes through the MCP server
        # and queries Qdrant directly — it does NOT share this cache path.
        # This pre-warm benefits future direct-RAG calls, not the agent tool.
        await retrieve(retrieval_query, scopes=user.scopes)

    agent = build_agent(
        request.session_id,
        user_token=user.raw_token,
        user_scopes=user.scopes,
        mode=request.mode,
    )
    config: RunnableConfig = {"configurable": {"thread_id": request.session_id}}

    async def stream_tokens() -> AsyncGenerator[str, None]:
        try:
            async for event in agent.astream_events(
                {"messages": [HumanMessage(content=message)]},
                config=config,
                version="v2",
            ):
                if event["event"] == "on_chat_model_stream":
                    chunk = event["data"]["chunk"]
                    if chunk.content:
                        yield f"data: {chunk.content}\n\n"
        except Exception as exc:  # noqa: BLE001
            yield f"data: [ERROR] {exc}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(stream_tokens(), media_type="text/event-stream")
```

- [ ] **Step 5: Run all unit tests — verify all pass**

```bash
pytest tests/unit/ -v
```

Expected: all previously passing tests pass + 5 new route tests pass.
Total in `test_code_suggestions.py` should be 16 tests passing (5 model + 3 prompt + 3 mode routing + 5 route).

- [ ] **Step 6: Commit**

```bash
git add backend/app/api/routes/chat.py backend/tests/unit/test_code_suggestions.py
git commit -m "[SPEC-13] update chat route: context injection and retrieval steering

- Prepend file path/cursor/content header to LLM message when context provided
- Pre-warm Redis RAG cache with combined query when mode=code + file content given
- Pass request.mode to build_agent for prompt selection
- 5 new chat route unit tests passing; all existing chat tests unaffected"
```

---

## Task 6: Integration tests

**Files:**
- Create: `backend/tests/integration/test_code_suggestions_e2e.py`

- [ ] **Step 1: Create integration test file**

Create `backend/tests/integration/test_code_suggestions_e2e.py`:

```python
"""Integration tests for SPEC-13: Context-Aware Code Suggestions.

Prerequisites:
  - Qdrant running with 'codebase' collection indexed (SPEC-04/09)
  - Real Azure OpenAI credentials in .env

Run: cd backend && pytest tests/integration/test_code_suggestions_e2e.py -v -m integration
"""
import re

import pytest


@pytest.mark.integration
async def test_ocr_query_returns_chunks_with_python_file_paths() -> None:
    """RAG retrieval for an OCR query returns chunks citing .py source files."""
    from app.rag.retriever import retrieve

    chunks = await retrieve(
        "how does OCR processing work in paperless-ngx",
        scopes=["codebase:read"],
    )
    assert len(chunks) >= 1, "Expected at least one chunk for OCR query"
    file_paths = [c.file_path for c in chunks]
    assert any(re.search(r"\.py$", fp) for fp in file_paths), (
        f"No .py file paths found in retrieved chunks: {file_paths}"
    )


@pytest.mark.integration
async def test_codebase_chunks_reference_paperless_source_paths() -> None:
    """File paths in retrieved chunks follow the paperless-ngx source structure."""
    from app.rag.retriever import retrieve

    chunks = await retrieve(
        "document consumer pipeline",
        scopes=["codebase:read"],
    )
    assert len(chunks) >= 1, "Expected at least one chunk for consumer query"
    file_paths = [c.file_path for c in chunks]
    assert any("paperless" in fp or "consumer" in fp for fp in file_paths), (
        f"No paperless source paths found in chunks: {file_paths}"
    )
```

- [ ] **Step 2: Verify integration tests are skipped in a normal unit run**

```bash
pytest tests/unit/ -v --co -q 2>&1 | grep "test_code_suggestions_e2e" || echo "Not collected — correct"
```

Expected: `Not collected — correct` (integration tests live in `tests/integration/`, not `tests/unit/`)

- [ ] **Step 3: Commit**

```bash
git add backend/tests/integration/test_code_suggestions_e2e.py
git commit -m "[SPEC-13] add integration tests for code suggestion RAG retrieval

- test_ocr_query_returns_chunks_with_python_file_paths: verifies .py paths in results
- test_codebase_chunks_reference_paperless_source_paths: verifies paperless/ paths
- Both marked @pytest.mark.integration; skipped in unit runs"
```

---

## Task 7: Full test suite + pre-merge check + merge + README

**Files:**
- Modify: `README.md` (specs table + changelog)

- [ ] **Step 1: Run the full backend unit test suite**

```bash
cd backend
pytest tests/unit/ -v --cov=app --cov-report=term-missing
```

Expected:
- All tests pass (0 failures)
- Coverage > 70% for new code in `models/chat.py`, `agent/prompts.py`, `agent/core.py`, `api/routes/chat.py`

- [ ] **Step 2: Run the pre-merge check**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
bash scripts/pre-merge-check.sh
```

Expected: exit 0. If any check fails, fix the underlying issue before continuing.

- [ ] **Step 3: Merge spec branch to main**

```bash
git checkout main
git merge spec/13-code-suggestions
```

- [ ] **Step 4: Update README.md specs table — mark SPEC-13 complete**

In `README.md`, change the SPEC-13 row:

```markdown
| SPEC-13 | Context-Aware Code Suggestions | spec/13-code-suggestions | ✅ Complete |
```

- [ ] **Step 5: Append changelog entry to README.md**

Add to the bottom of the Changelog section:

```markdown
### SPEC-13 — Context-Aware Code Suggestions (merged: 2026-05-14)
- Added FileContext model (current_file_path, current_file_content truncated at 2000 chars, cursor_line)
- Extended ChatRequest with mode (default/code/docs/query) and optional FileContext
- Renamed SYSTEM_PROMPT → DEFAULT_PROMPT; added CODE_SUGGESTION_PROMPT (instructs search_codebase first, cite file paths)
- Added placeholder DOC_GENERATION_PROMPT and NL_QUERY_PROMPT (replaced by SPEC-14/15)
- Added SYSTEM_PROMPTS dict and mode param to build_agent; unknown modes fall back to DEFAULT_PROMPT
- Chat route: prepends file path/cursor/content header to LLM message; pre-warms RAG cache in code mode
- Tests: 16 unit tests + 2 integration tests
```

- [ ] **Step 6: Commit README and push**

```bash
git add README.md
git commit -m "[SPEC-13] update README: mark complete, add changelog entry"
git push origin main
```

- [ ] **Step 7: Smoke test — verify the acceptance criteria manually**

```bash
# Generate a dev token if not already set
python scripts/generate_dev_token.py
# Copy the token from output into TOKEN variable below

TOKEN="<your-dev-token>"
curl -s -N -X POST http://localhost:8000/api/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message": "how does the document consumer work?", "session_id": "smoke-test-1", "mode": "code"}' \
  | head -30
```

Expected: Streaming SSE output containing text that references file paths like `src/paperless/consumer.py` or similar. If the response is generic (no file paths), the RAG retrieval or prompt is not working — check LangSmith traces for `search_codebase` tool calls.
