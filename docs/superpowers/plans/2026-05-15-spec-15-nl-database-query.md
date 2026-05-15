# SPEC-15 Natural Language Database Querying — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the `/api/query` 501 stub with a working NL-to-SQL endpoint that executes SELECT-only queries against the paperless-ngx Postgres schema and hard-blocks all write operations at the tool level.

**Architecture:** `build_agent(mode="query")` injects `get_sql_tools()` (SQL toolkit with `SafeQuerySQLDataBaseTool` substituted) in addition to the standard MCP tools. `NL_QUERY_PROMPT` replaces the placeholder in `prompts.py`. The endpoint calls `agent.ainvoke` (non-streaming), extracts the last `AIMessage`, and returns `{"answer": str}`.

**Tech Stack:** FastAPI, LangGraph `create_react_agent` / `ainvoke`, `langchain_community.agent_toolkits.SQLDatabaseToolkit`, `langchain_community.utilities.SQLDatabase`, `sqlparse` (safety validator), SQLAlchemy 2.0 async (Postgres), Pydantic v2, pytest `AsyncMock`.

---

## File Map

| Action | Path | Responsibility |
|--------|------|----------------|
| Create | `backend/app/models/query.py` | `QueryRequest` model |
| Modify | `backend/app/agent/prompts.py` | Replace `NL_QUERY_PROMPT` placeholder |
| Modify | `backend/requirements.txt` | Add `langchain-community`, `sqlparse` |
| Create | `backend/app/agent/sql_safety.py` | `is_safe_query` + `SafeQuerySQLDataBaseTool` |
| Create | `backend/app/agent/sql_tools.py` | `get_sql_tools()` builder |
| Modify | `backend/app/agent/core.py` | Inject SQL tools when `mode="query"` |
| Modify | `backend/app/api/routes/nl_query.py` | Replace 501 stub |
| Create | `backend/tests/unit/test_nl_query.py` | 11 unit tests (built incrementally) |
| Create | `backend/tests/integration/test_nl_query_e2e.py` | 2 integration tests |

---

## Task 1: Create the spec branch

**Files:** none (git only)

- [ ] **Step 1: Create branch from main**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
git checkout main
git checkout -b spec/15-nl-database-query
```

Expected: `Switched to a new branch 'spec/15-nl-database-query'`

---

## Task 2: QueryRequest model + NL_QUERY_PROMPT (TDD)

**Files:**
- Create: `backend/app/models/query.py`
- Modify: `backend/app/agent/prompts.py`
- Create: `backend/tests/unit/test_nl_query.py`

- [ ] **Step 1: Write failing model + prompt tests**

Create `backend/tests/unit/test_nl_query.py`:

```python
"""Tests for SPEC-15: Natural Language Database Querying."""
from collections.abc import AsyncGenerator

from httpx import ASGITransport, AsyncClient

import pytest


# ---------------------------------------------------------------------------
# QueryRequest model tests
# ---------------------------------------------------------------------------

def test_query_request_requires_question_and_session_id() -> None:
    from app.models.query import QueryRequest

    req = QueryRequest(question="how many documents?", session_id="s1")
    assert req.question == "how many documents?"
    assert req.session_id == "s1"


# ---------------------------------------------------------------------------
# NL_QUERY_PROMPT tests
# ---------------------------------------------------------------------------

def test_nl_query_prompt_instructs_select_only() -> None:
    from app.agent.prompts import NL_QUERY_PROMPT

    assert "SELECT" in NL_QUERY_PROMPT
    assert NL_QUERY_PROMPT != ""


def test_nl_query_prompt_is_not_default_prompt() -> None:
    from app.agent.prompts import DEFAULT_PROMPT, NL_QUERY_PROMPT

    assert NL_QUERY_PROMPT != DEFAULT_PROMPT
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
cd backend
pytest tests/unit/test_nl_query.py -v
```

Expected: `test_query_request_requires_question_and_session_id` fails with `ImportError`; prompt tests fail because `NL_QUERY_PROMPT == DEFAULT_PROMPT`

- [ ] **Step 3: Create QueryRequest model**

Create `backend/app/models/query.py`:

```python
"""Pydantic models for the NL database query endpoint."""
from pydantic import BaseModel


class QueryRequest(BaseModel):
    """Request body for POST /api/query."""

    question: str
    session_id: str
```

- [ ] **Step 4: Update NL_QUERY_PROMPT in prompts.py**

In `backend/app/agent/prompts.py`, replace:
```python
# Placeholder — replaced by SPEC-15
NL_QUERY_PROMPT = DEFAULT_PROMPT
```

With:
```python
NL_QUERY_PROMPT = """You are a database analyst assistant. You help users query
the paperless-ngx document management database.

Rules:
1. ONLY generate SELECT statements — never INSERT, UPDATE, DELETE, or DDL
2. Always explain the query you are about to run before running it
3. Format multi-row results as a Markdown table
4. Limit results to 50 rows unless the user asks for more
5. If a question cannot be answered with the available tables, say so
"""
```

- [ ] **Step 5: Run tests — verify they pass**

```bash
pytest tests/unit/test_nl_query.py -v
```

Expected: `3 passed`

- [ ] **Step 6: Run full unit suite — verify no regressions**

```bash
pytest tests/unit/ -v
```

Expected: all existing tests pass + 3 new tests pass

- [ ] **Step 7: Commit**

```bash
git add backend/app/models/query.py backend/app/agent/prompts.py \
        backend/tests/unit/test_nl_query.py
git commit -m "[SPEC-15] add QueryRequest model and NL_QUERY_PROMPT

- QueryRequest: question + session_id (both required)
- NL_QUERY_PROMPT: SELECT-only rules, explain before run, Markdown table format
- 3 unit tests passing"
```

---

## Task 3: Safety guardrail — is_safe_query + SafeQuerySQLDataBaseTool (TDD)

**Files:**
- Modify: `backend/requirements.txt`
- Create: `backend/app/agent/sql_safety.py`
- Modify: `backend/tests/unit/test_nl_query.py` (append 7 tests)

- [ ] **Step 1: Add langchain-community and sqlparse to requirements.txt**

Add to the end of `backend/requirements.txt`:

```
langchain-community>=0.3.0
sqlparse>=0.5.0
```

- [ ] **Step 2: Install the new dependencies**

```bash
cd backend
pip install "langchain-community>=0.3.0" "sqlparse>=0.5.0"
```

Expected: both packages install without error

- [ ] **Step 3: Append failing safety tests**

Add to the bottom of `backend/tests/unit/test_nl_query.py`:

```python
# ---------------------------------------------------------------------------
# is_safe_query tests (SPEC-15 hard requirement: DELETE/DROP must be blocked)
# ---------------------------------------------------------------------------

def test_is_safe_query_allows_select() -> None:
    from app.agent.sql_safety import is_safe_query

    assert is_safe_query("SELECT * FROM documents_document") is True


def test_is_safe_query_blocks_delete() -> None:
    from app.agent.sql_safety import is_safe_query

    assert is_safe_query("DELETE FROM documents_document") is False


def test_is_safe_query_blocks_multi_statement_with_drop() -> None:
    from app.agent.sql_safety import is_safe_query

    assert is_safe_query("SELECT 1; DROP TABLE documents_document") is False


def test_is_safe_query_blocks_insert() -> None:
    from app.agent.sql_safety import is_safe_query

    assert is_safe_query("INSERT INTO documents_document VALUES (1)") is False


def test_is_safe_query_blocks_empty_string() -> None:
    from app.agent.sql_safety import is_safe_query

    assert is_safe_query("") is False


# ---------------------------------------------------------------------------
# SafeQuerySQLDataBaseTool tests
# ---------------------------------------------------------------------------

def test_safe_tool_calls_parent_for_select_query() -> None:
    from unittest.mock import MagicMock, patch

    from langchain_community.tools.sql_database.tool import QuerySQLDataBaseTool

    from app.agent.sql_safety import SafeQuerySQLDataBaseTool

    tool = SafeQuerySQLDataBaseTool(db=MagicMock())
    with patch.object(
        QuerySQLDataBaseTool, "_run", return_value="id,title\n1,Doc"
    ) as mock_parent:
        result = tool._run("SELECT id, title FROM documents_document")

    mock_parent.assert_called_once()
    assert result == "id,title\n1,Doc"


def test_safe_tool_blocks_delete_without_calling_parent() -> None:
    from unittest.mock import MagicMock, patch

    from langchain_community.tools.sql_database.tool import QuerySQLDataBaseTool

    from app.agent.sql_safety import SafeQuerySQLDataBaseTool

    tool = SafeQuerySQLDataBaseTool(db=MagicMock())
    with patch.object(QuerySQLDataBaseTool, "_run") as mock_parent:
        result = tool._run("DELETE FROM documents_document")

    mock_parent.assert_not_called()
    assert "ERROR" in result
```

- [ ] **Step 4: Run the new tests — verify they fail**

```bash
pytest tests/unit/test_nl_query.py -k "is_safe_query or safe_tool" -v
```

Expected: `ImportError: cannot import name 'is_safe_query' from 'app.agent.sql_safety'`

- [ ] **Step 5: Create sql_safety.py**

Create `backend/app/agent/sql_safety.py`:

```python
"""SQL safety guardrail: validator and safe query tool."""
from typing import Optional

import sqlparse
from langchain_community.tools.sql_database.tool import QuerySQLDataBaseTool
from langchain_core.callbacks import CallbackManagerForToolRun

BLOCKED_KEYWORDS = frozenset([
    "INSERT", "UPDATE", "DELETE", "DROP",
    "CREATE", "ALTER", "TRUNCATE",
])


def is_safe_query(sql: str) -> bool:
    """Return True only if sql is a pure SELECT statement.

    Uses keyword scan AND sqlparse type detection. The double-check handles
    multi-statement SQL (SELECT 1; DROP TABLE foo) and UNKNOWN-type statements.

    Args:
        sql: Raw SQL string to validate.

    Returns:
        True if the query is safe to execute (SELECT only), False otherwise.
    """
    if not sql.strip():
        return False
    sql_upper = sql.upper()
    for keyword in BLOCKED_KEYWORDS:
        if keyword in sql_upper:
            return False
    for stmt in sqlparse.parse(sql.strip()):
        if stmt.get_type() not in ("SELECT", None, "UNKNOWN"):
            return False
    return True


class SafeQuerySQLDataBaseTool(QuerySQLDataBaseTool):
    """QuerySQLDataBaseTool that rejects non-SELECT statements before execution."""

    def _run(
        self,
        query: str,
        run_manager: Optional[CallbackManagerForToolRun] = None,
    ) -> str:
        """Run query only if it passes the safety validator.

        Args:
            query: SQL query string to execute.
            run_manager: Optional callback manager.

        Returns:
            Query results string, or an error message if query is unsafe.
        """
        if not is_safe_query(query):
            return "ERROR: Only SELECT queries are allowed."
        return super()._run(query, run_manager=run_manager)
```

- [ ] **Step 6: Run all unit tests — verify new tests pass**

```bash
pytest tests/unit/ -v
```

Expected: all existing tests pass + 7 new safety tests pass

- [ ] **Step 7: Commit**

```bash
git add backend/requirements.txt backend/app/agent/sql_safety.py \
        backend/tests/unit/test_nl_query.py
git commit -m "[SPEC-15] add SQL safety guardrail

- is_safe_query: keyword scan + sqlparse type detection (double-check for edge cases)
- SafeQuerySQLDataBaseTool: blocks non-SELECT before execution, returns ERROR string
- langchain-community>=0.3.0 and sqlparse>=0.5.0 added to requirements
- 7 new safety tests (5 is_safe_query + 2 tool) passing"
```

---

## Task 4: SQL tools module (TDD)

**Files:**
- Create: `backend/app/agent/sql_tools.py`
- Modify: `backend/tests/unit/test_nl_query.py` (no new tests — this module is integration-only testable)

`get_sql_tools()` connects to a live Postgres instance and cannot be meaningfully unit-tested without a real database. Its correctness is verified by: (a) the integration tests, (b) the `build_agent(mode="query")` test in Task 5 which mocks it. This task has no new unit tests.

- [ ] **Step 1: Create sql_tools.py**

Create `backend/app/agent/sql_tools.py`:

```python
"""SQL toolkit builder for the NL query agent."""
from langchain_community.agent_toolkits import SQLDatabaseToolkit
from langchain_community.tools.sql_database.tool import QuerySQLDataBaseTool
from langchain_community.utilities import SQLDatabase
from langchain_core.tools import BaseTool

from app.agent.sql_safety import SafeQuerySQLDataBaseTool
from app.config import get_settings
from app.llm import get_llm

PAPERLESS_TABLES = [
    "documents_document",
    "documents_tag",
    "documents_document_tags",
    "documents_correspondent",
    "documents_documenttype",
]


def get_sql_tools() -> list[BaseTool]:
    """Return SQL toolkit tools with SafeQuerySQLDataBaseTool substituted in.

    Connects to the Postgres database defined by DATABASE_URL in settings.
    Only call this when mode='query' — it creates a SQLAlchemy connection.

    Returns:
        List of LangChain tools: safe query executor, schema info,
        table lister, and SQL query checker.
    """
    settings = get_settings()
    db = SQLDatabase.from_uri(
        settings.database_url,
        include_tables=PAPERLESS_TABLES,
        sample_rows_in_table_info=2,
    )
    toolkit = SQLDatabaseToolkit(db=db, llm=get_llm())
    return [
        SafeQuerySQLDataBaseTool(db=db)
        if isinstance(t, QuerySQLDataBaseTool)
        else t
        for t in toolkit.get_tools()
    ]
```

- [ ] **Step 2: Verify file passes ruff and mypy**

```bash
cd backend
python -m ruff check app/agent/sql_tools.py
python -m mypy app/agent/sql_tools.py
```

If mypy complains about missing stubs for `langchain_community`, add to `backend/pyproject.toml` under `[[tool.mypy.overrides]]`:

```toml
[[tool.mypy.overrides]]
module = ["langchain_community.*", "sqlparse.*"]
ignore_missing_imports = true
```

- [ ] **Step 3: Run full unit suite — verify no regressions**

```bash
pytest tests/unit/ -v
```

Expected: all tests pass (no new tests, but ruff/mypy must pass)

- [ ] **Step 4: Commit**

```bash
git add backend/app/agent/sql_tools.py backend/pyproject.toml
git commit -m "[SPEC-15] add get_sql_tools() SQL toolkit builder

- SQLDatabase scoped to 5 paperless-ngx tables (documents_document etc.)
- SafeQuerySQLDataBaseTool substituted for default QuerySQLDataBaseTool
- Only called for mode='query' — no SQLAlchemy overhead for other modes
- mypy overrides added for langchain_community.* and sqlparse.*"
```

---

## Task 5: Agent core — inject SQL tools when mode="query" (TDD)

**Files:**
- Modify: `backend/app/agent/core.py`
- Modify: `backend/tests/unit/test_nl_query.py` (append 2 tests)

- [ ] **Step 1: Append failing core tests**

Add to the bottom of `backend/tests/unit/test_nl_query.py`:

```python
# ---------------------------------------------------------------------------
# build_agent SQL tool injection tests
# ---------------------------------------------------------------------------

def test_build_agent_query_mode_calls_get_sql_tools() -> None:
    from unittest.mock import patch

    with (
        patch("app.agent.core.get_llm"),
        patch("app.agent.core.get_tools", return_value=[]),
        patch("app.agent.core.get_memory"),
        patch("app.agent.core.create_react_agent"),
        patch("app.agent.core.get_sql_tools", return_value=[]) as mock_sql,
    ):
        from app.agent.core import build_agent

        build_agent("s1", "tok", user_scopes=[], mode="query")

    mock_sql.assert_called_once()


def test_build_agent_default_mode_does_not_call_get_sql_tools() -> None:
    from unittest.mock import patch

    with (
        patch("app.agent.core.get_llm"),
        patch("app.agent.core.get_tools", return_value=[]),
        patch("app.agent.core.get_memory"),
        patch("app.agent.core.create_react_agent"),
        patch("app.agent.core.get_sql_tools") as mock_sql,
    ):
        from app.agent.core import build_agent

        build_agent("s1", "tok", user_scopes=[], mode="default")

    mock_sql.assert_not_called()
```

- [ ] **Step 2: Run the new tests — verify they fail**

```bash
cd backend
pytest tests/unit/test_nl_query.py::test_build_agent_query_mode_calls_get_sql_tools \
       tests/unit/test_nl_query.py::test_build_agent_default_mode_does_not_call_get_sql_tools \
       -v
```

Expected: `ImportError: cannot import name 'get_sql_tools' from 'app.agent.core'` (import not present yet)

- [ ] **Step 3: Update core.py to inject SQL tools for mode="query"**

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
from app.agent.sql_tools import get_sql_tools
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
    tools = get_tools(user_token=user_token, user_scopes=user_scopes)
    if mode == "query":
        tools = tools + get_sql_tools()
    return create_react_agent(
        model=get_llm(streaming=True),
        tools=tools,
        checkpointer=get_memory(),
        prompt=system_prompt,
    )
```

- [ ] **Step 4: Run all unit tests — verify new tests pass and no regressions**

```bash
pytest tests/unit/ -v
```

Expected: all existing tests pass + 2 new injection tests pass.
Note: existing `test_agent_core.py` tests call `build_agent` without `mode` — these still pass because the SQL import is at module level but `get_sql_tools()` is only called when `mode="query"`.

- [ ] **Step 5: Commit**

```bash
git add backend/app/agent/core.py backend/tests/unit/test_nl_query.py
git commit -m "[SPEC-15] inject SQL tools into build_agent when mode=query

- get_sql_tools() imported and called only for mode='query'
- All other modes unaffected (no SQLAlchemy overhead)
- 2 new injection tests passing"
```

---

## Task 6: Endpoint — replace 501 stub (TDD)

**Files:**
- Modify: `backend/app/api/routes/nl_query.py`
- Modify: `backend/tests/unit/test_nl_query.py` (append route tests)
- Modify: `backend/tests/unit/test_app.py` (update stale 501 stub test if present)

- [ ] **Step 1: Append failing route tests**

Add to the bottom of `backend/tests/unit/test_nl_query.py`:

```python
# ---------------------------------------------------------------------------
# POST /api/query route tests
# ---------------------------------------------------------------------------


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:  # type: ignore[misc]
    from app.api.middleware.auth import get_current_user
    from app.main import app
    from app.models.auth import UserContext

    async def _stub_user() -> UserContext:
        return UserContext(
            user_id="test-user",
            scopes=["codebase:read", "confluence:read", "jira:read"],
            raw_token="test-token",
        )

    app.dependency_overrides[get_current_user] = _stub_user
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.pop(get_current_user, None)


async def test_nl_query_returns_answer(client: AsyncClient) -> None:
    from unittest.mock import AsyncMock, MagicMock, patch

    from langchain_core.messages import AIMessage

    mock_agent = MagicMock()
    mock_agent.ainvoke = AsyncMock(
        return_value={"messages": [AIMessage(content="There are 42 documents.")]}
    )

    with patch("app.api.routes.nl_query.build_agent", return_value=mock_agent):
        response = await client.post(
            "/api/query",
            json={"question": "how many documents?", "session_id": "s1"},
        )

    assert response.status_code == 200
    assert response.json()["answer"] == "There are 42 documents."


async def test_nl_query_without_auth_returns_401() -> None:
    from app.main import app

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as unauthenticated:
        response = await unauthenticated.post(
            "/api/query",
            json={"question": "how many?", "session_id": "s1"},
        )
    assert response.status_code == 401
```

- [ ] **Step 2: Run the new tests — verify they fail**

```bash
cd backend
pytest tests/unit/test_nl_query.py -k "test_nl_query" -v
```

Expected: tests fail because `nl_query.py` still returns 501

- [ ] **Step 3: Replace the 501 stub**

Replace `backend/app/api/routes/nl_query.py` entirely:

```python
"""Natural language database query endpoint."""
from fastapi import APIRouter
from langchain_core.messages import AIMessage, HumanMessage

from app.agent.core import build_agent
from app.api.deps import CurrentUser
from app.models.auth import UserContext
from app.models.query import QueryRequest

router = APIRouter(tags=["query"])


@router.post("/query")
async def nl_query(
    request: QueryRequest,
    user: UserContext = CurrentUser,
) -> dict[str, str]:
    """Execute a natural language database query and return formatted results."""
    agent = build_agent(
        request.session_id,
        user_token=user.raw_token,
        user_scopes=user.scopes,
        mode="query",
    )
    config = {"configurable": {"thread_id": request.session_id}}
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
    return {"answer": answer}
```

- [ ] **Step 4: Update stale 501 test in test_app.py (if present)**

Check `backend/tests/unit/test_app.py` for any test asserting a 501 on `/api/query`. If found, replace it with an auth test:

```bash
grep -n "501\|nl_query\|/query" backend/tests/unit/test_app.py
```

If the grep returns a 501 stub test, replace it with:

```python
async def test_nl_query_requires_auth() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/query",
            json={"question": "hi", "session_id": "s1"},
        )
    assert response.status_code == 401
```

- [ ] **Step 5: Run all unit tests — verify all pass**

```bash
pytest tests/unit/ -v
```

Expected: all existing tests pass + 2 new route tests pass.
Total in `test_nl_query.py`: 3 model/prompt + 7 safety + 2 injection + 2 route = **14 tests** (spec requires 11 minimum — we have 14).

- [ ] **Step 6: Commit**

```bash
git add backend/app/api/routes/nl_query.py backend/tests/unit/test_nl_query.py \
        backend/tests/unit/test_app.py
git commit -m "[SPEC-15] replace 501 stub with working NL query endpoint

- build_agent(mode='query') provides SQL tools + NL_QUERY_PROMPT
- ainvoke with HumanMessage; extract last AIMessage.content
- Auth enforced via CurrentUser dependency (401 without token)
- 2 route tests passing; all existing tests unaffected"
```

---

## Task 7: Integration tests

**Files:**
- Create: `backend/tests/integration/test_nl_query_e2e.py`

- [ ] **Step 1: Create integration test file**

Create `backend/tests/integration/test_nl_query_e2e.py`:

```python
"""Integration tests for SPEC-15: Natural Language Database Querying.

Prerequisites (for test 1):
  - Postgres running with paperless-ngx schema seeded
  - Real Azure OpenAI credentials in .env

Test 2 (safety) requires no live database — it is a pure function call.

Run: cd backend && pytest tests/integration/test_nl_query_e2e.py -v -m integration
"""
import pytest


@pytest.mark.integration
async def test_nl_query_count_question_returns_numeric_answer() -> None:
    """Natural language count question returns an answer containing a number."""
    from langchain_core.messages import AIMessage, HumanMessage

    from app.agent.core import build_agent

    agent = build_agent(
        "integration-nl-test-1",
        user_token="integration-test-token",
        user_scopes=["codebase:read"],
        mode="query",
    )
    config = {"configurable": {"thread_id": "integration-nl-test-1"}}
    result = await agent.ainvoke(
        {"messages": [HumanMessage(content="how many documents exist?")]},
        config=config,
    )
    answer = next(
        (
            m.content
            for m in reversed(result["messages"])
            if isinstance(m, AIMessage) and isinstance(m.content, str)
        ),
        "",
    )
    # Response must contain a digit (the count) or explain schema
    assert any(c.isdigit() for c in answer) or "table" in answer.lower(), (
        f"Expected numeric answer or schema explanation, got: {answer[:200]}"
    )


@pytest.mark.integration
def test_delete_query_is_blocked_by_safety_validator() -> None:
    """DELETE queries are blocked by is_safe_query — no live DB needed."""
    from app.agent.sql_safety import is_safe_query

    assert is_safe_query("DELETE FROM documents_document") is False
    assert is_safe_query("DROP TABLE documents_document") is False
    assert is_safe_query("SELECT * FROM documents_document") is True
```

- [ ] **Step 2: Verify integration tests are not collected in unit run**

```bash
cd backend
pytest tests/unit/ --collect-only -q 2>&1 | grep "test_nl_query_e2e" || echo "Not in unit run — correct"
```

Expected: `Not in unit run — correct`

- [ ] **Step 3: Run ruff on the new file**

```bash
python -m ruff check tests/integration/test_nl_query_e2e.py
```

Expected: clean

- [ ] **Step 4: Commit**

```bash
git add backend/tests/integration/test_nl_query_e2e.py
git commit -m "[SPEC-15] add integration tests for NL database querying

- test_nl_query_count_question_returns_numeric_answer: count query returns digit
- test_delete_query_is_blocked_by_safety_validator: safety function tests (no live DB)
- Both @pytest.mark.integration; skipped in unit runs"
```

---

## Task 8: Pre-merge check + merge + README

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Run the full backend unit test suite**

```bash
cd backend
pytest tests/unit/ -v --cov=app --cov-report=term-missing
```

Expected: all tests pass (0 failures), coverage > 70% for new files.
If mypy fails on any new file, add the module to `[[tool.mypy.overrides]]` in `backend/pyproject.toml` with `ignore_missing_imports = true`.

- [ ] **Step 2: Run the pre-merge check**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
bash scripts/pre-merge-check.sh
```

Expected: exit 0. Fix any failures before continuing.

- [ ] **Step 3: Merge spec branch to main**

```bash
git checkout main
git merge spec/15-nl-database-query
```

- [ ] **Step 4: Update README.md specs table — mark SPEC-15 complete**

In `README.md`, change the SPEC-15 row from:
```
| SPEC-15 | Natural Language Database Querying | spec/15-nl-database-query | ⏳ Not Started |
```
to:
```
| SPEC-15 | Natural Language Database Querying | spec/15-nl-database-query | ✅ Complete |
```

- [ ] **Step 5: Append changelog entry**

Add to the bottom of the Changelog section in `README.md`:

```markdown
### SPEC-15 — Natural Language Database Querying (merged: 2026-05-15)
- Added QueryRequest model (question + session_id)
- Added NL_QUERY_PROMPT (SELECT-only rules, explain before run, Markdown table format)
- Added sql_safety.py: is_safe_query (keyword scan + sqlparse) + SafeQuerySQLDataBaseTool
- Added sql_tools.py: get_sql_tools() builds SQLDatabaseToolkit with safe executor
- Updated build_agent: injects SQL tools when mode='query' only
- Replaced /api/query 501 stub: ainvoke in mode=query, extract last AIMessage
- Tests: 14 unit tests + 2 integration tests
- Phase 6 complete
```

- [ ] **Step 6: Commit README**

```bash
git add README.md
git commit -m "[SPEC-15] update README: mark complete, Phase 6 complete"
```

- [ ] **Step 7: Smoke test — verify safety guardrail**

```bash
TOKEN="<your-dev-token>"

# Should succeed (SELECT)
curl -s -X POST http://localhost:8000/api/query \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"question": "how many documents exist?", "session_id": "smoke-1"}' \
  | python -m json.tool

# Should return auth error (no token)
curl -s -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{"question": "DELETE FROM documents_document", "session_id": "smoke-2"}' \
  | python -m json.tool
```

Expected first call: `{"answer": "..."}` containing a number or table description.
Expected second call: `{"detail": {"error": "missing_token", ...}}` with status 401.
