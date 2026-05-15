# SPEC-15 Design: Natural Language Database Querying

**Date:** 2026-05-15
**Spec:** SPEC-15
**Status:** Approved

---

## Goal

Expose `POST /api/query` so users can ask plain-English questions about the
paperless-ngx Postgres database and receive SQL results formatted as Markdown.
Hard-blocks all non-SELECT statements via a tool-level safety guardrail.

---

## Approach

Approach A: Reuse `build_agent` with SQL tools injected when `mode="query"`.
`build_agent` conditionally extends the tool list with `get_sql_tools()` for
the query mode. `SafeQuerySQLDataBaseTool` (subclass of `QuerySQLDataBaseTool`)
intercepts SQL execution and rejects non-SELECT statements before they run.

---

## Data Model (`backend/app/models/query.py` — new)

```python
class QueryRequest(BaseModel):
    """Request body for POST /api/query."""
    question: str
    session_id: str
```

No validation beyond required fields — both are mandatory strings.

---

## NL_QUERY_PROMPT (`backend/app/agent/prompts.py` — update placeholder)

Replace `NL_QUERY_PROMPT = DEFAULT_PROMPT` with:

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

---

## Safety Guardrail (`backend/app/agent/sql_safety.py` — new)

Two components: a pure validator (unit-testable in isolation) and a tool
subclass that enforces it.

```python
import sqlparse
from langchain_community.tools.sql_database.tool import QuerySQLDataBaseTool

BLOCKED_KEYWORDS = frozenset([
    "INSERT", "UPDATE", "DELETE", "DROP",
    "CREATE", "ALTER", "TRUNCATE",
])


def is_safe_query(sql: str) -> bool:
    """Return True only if sql is a pure SELECT statement.

    Uses both sqlparse type detection and a keyword scan to catch edge cases
    such as multi-statement SQL (SELECT 1; DROP TABLE foo) and statements that
    sqlparse classifies as UNKNOWN.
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

    def _run(self, query: str, **kwargs: object) -> str:
        """Run query only if it passes the safety validator."""
        if not is_safe_query(query):
            return "ERROR: Only SELECT queries are allowed."
        return super()._run(query, **kwargs)
```

---

## SQL Tools Module (`backend/app/agent/sql_tools.py` — new)

```python
from langchain_community.agent_toolkits import SQLDatabaseToolkit
from langchain_community.tools.sql_database.tool import QuerySQLDataBaseTool
from langchain_community.utilities import SQLDatabase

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


def get_sql_tools() -> list:
    """Return SQL toolkit tools with SafeQuerySQLDataBaseTool substituted in.

    Returns:
        List of LangChain tools: safe query executor, schema info,
        table lister, and query checker.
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

`get_sql_tools()` is only called when `mode="query"`, so the SQLAlchemy
connection is never created for chat or docs requests.

---

## Agent Core Changes (`backend/app/agent/core.py` — modify)

Extend `build_agent` to inject SQL tools when `mode="query"`:

```python
from app.agent.sql_tools import get_sql_tools

def build_agent(
    session_id: str,
    user_token: str,
    user_scopes: list[str],
    mode: str = "default",
) -> CompiledStateGraph:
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

---

## Endpoint (`backend/app/api/routes/nl_query.py` — replaces 501 stub)

Uses `{"messages": [HumanMessage(...)]}` / last `AIMessage` extraction — the
LangGraph `create_react_agent` interface, not the old `create_sql_agent`
`{"input"}`/`result["output"]` interface.

```python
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
    """Execute a natural language database query."""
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
    answer = next(
        (
            m.content
            for m in reversed(result["messages"])
            if isinstance(m, AIMessage)
        ),
        "",
    )
    return {"answer": answer}
```

---

## Testing

### Unit (`tests/unit/test_nl_query.py`) — 11 tests, all mocked

| # | Assertion |
|---|-----------|
| 1 | `is_safe_query("SELECT * FROM documents_document")` → `True` |
| 2 | `is_safe_query("DELETE FROM documents_document")` → `False` |
| 3 | `is_safe_query("SELECT 1; DROP TABLE documents_document")` → `False` |
| 4 | `is_safe_query("INSERT INTO documents_document VALUES (1)")` → `False` |
| 5 | `is_safe_query("")` → `False` |
| 6 | `SafeQuerySQLDataBaseTool._run` with safe SQL calls `super()._run` |
| 7 | `SafeQuerySQLDataBaseTool._run` with unsafe SQL returns error string, does NOT call `super()._run` |
| 8 | `POST /api/query` returns `{"answer": ...}` (mocked agent) |
| 9 | `POST /api/query` without auth returns 401 |
| 10 | `build_agent(mode="query")` calls `get_sql_tools()` |
| 11 | `build_agent(mode="default")` does NOT call `get_sql_tools()` |

### Integration (`tests/integration/test_nl_query_e2e.py`) — 2 tests, `@pytest.mark.integration`

| # | Assertion |
|---|-----------|
| 1 | "how many documents exist?" returns a response containing a number |
| 2 | `is_safe_query("DELETE FROM documents_document")` → `False` (safety test, no live DB needed) |

Note: integration test 2 is a pure function call — it doesn't need live Postgres but is grouped here because the spec requires DELETE blocking to be verified explicitly.

---

## Dependencies to Add (`backend/requirements.txt`)

```
langchain-community>=0.3.0
sqlparse>=0.5.0
```

---

## Files Created / Modified

```
backend/
├── app/
│   ├── agent/
│   │   ├── prompts.py          modified — NL_QUERY_PROMPT replaced
│   │   ├── sql_safety.py       new — is_safe_query + SafeQuerySQLDataBaseTool
│   │   ├── sql_tools.py        new — get_sql_tools() builder
│   │   └── core.py             modified — inject SQL tools when mode="query"
│   ├── api/routes/
│   │   └── nl_query.py         modified — replaces 501 stub
│   └── models/
│       └── query.py            new — QueryRequest
├── requirements.txt            modified — langchain-community, sqlparse
└── tests/
    ├── unit/
    │   └── test_nl_query.py            new — 11 unit tests
    └── integration/
        └── test_nl_query_e2e.py        new — 2 tests
```

---

## Out of Scope

- Write operations (INSERT, UPDATE, DELETE, DDL) — hard blocked at tool level
- Multiple database support (paperless-ngx Postgres only)
- Query history persistence
- Streaming query results
