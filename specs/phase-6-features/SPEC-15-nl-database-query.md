# SPEC-15: Natural Language Database Querying

## Goal
Implement the NL database query feature — the user can ask questions in plain
English and the copilot generates and executes a safe SELECT query against the
paperless-ngx Postgres database, returning formatted results. Exposes this
through `/api/query` and `mode: "query"` on the chat endpoint.

## Dependencies
- SPEC-08 (agent core)
- SPEC-07 (Postgres connection pool)
- SPEC-16, 17, 18 (auth)

## Scope
- LangChain SQL agent configured against the paperless-ngx Postgres schema
- Safety guardrails: only SELECT statements allowed, no DDL/DML
- Schema introspection: agent can describe tables before writing queries
- `POST /api/query` dedicated endpoint
- Result formatting: returns results as a Markdown table with row count
- Query explanation: agent explains what query it ran and why

## Out of Scope
- Write operations (INSERT, UPDATE, DELETE, DDL) — hard blocked
- Multiple database support (paperless-ngx Postgres only)
- Query history persistence (future feature)

## Acceptance Criteria
1. `POST /api/query` with `{"question": "how many documents are tagged as invoices?", "session_id": "..."}` returns a correct SQL result
2. Attempting a query that would require INSERT or DELETE returns an error message, not an execution
3. Agent explains the generated SQL before returning results
4. Results are formatted as a Markdown table when multiple rows are returned
5. Schema introspection — agent correctly identifies available tables
6. `POST /api/query` without auth returns 401
7. `pytest tests/unit/test_nl_query.py -v` passes

## Technical Design

### Paperless-ngx Schema
The paperless-ngx Postgres schema (key tables):
- `documents_document` — the core document table (id, title, content, created, checksum)
- `documents_tag` — tags (id, name, colour, matching_algorithm)
- `documents_document_tags` — many-to-many join
- `documents_correspondent` — correspondents (id, name)
- `documents_documenttype` — document types

Seed the local Postgres with paperless-ngx schema by running paperless-ngx's
Django migrations: `docker-compose run paperless-ngx python manage.py migrate`
Or use a schema dump from the paperless-ngx repo.

### LangChain SQL Agent
```python
from langchain_community.agent_toolkits import SQLDatabaseToolkit
from langchain_community.utilities import SQLDatabase
from langchain.agents import create_sql_agent

def build_sql_agent(user_token: str):
    db = SQLDatabase.from_uri(
        get_settings().database_url,
        include_tables=[
            "documents_document",
            "documents_tag",
            "documents_document_tags",
            "documents_correspondent",
            "documents_documenttype",
        ],
        sample_rows_in_table_info=2,
    )

    toolkit = SQLDatabaseToolkit(db=db, llm=get_llm())

    return create_sql_agent(
        llm=get_llm(),
        toolkit=toolkit,
        verbose=True,
        agent_type="openai-tools",
        system_message=NL_QUERY_SYSTEM_PROMPT,
    )
```

### Safety Guardrails
Wrap SQL execution with a validator that rejects non-SELECT statements:

```python
import sqlparse

def is_safe_query(sql: str) -> bool:
    statements = sqlparse.parse(sql.strip())
    for stmt in statements:
        if stmt.get_type() not in ("SELECT", "UNKNOWN"):
            return False
        # Check for DML keywords even in "UNKNOWN" type
        sql_upper = sql.upper()
        for keyword in ["INSERT", "UPDATE", "DELETE", "DROP", "CREATE", "ALTER", "TRUNCATE"]:
            if keyword in sql_upper:
                return False
    return True
```

Apply this check as a pre-execution hook in the SQL toolkit's `run` method by
subclassing `QuerySQLDataBaseTool`.

### NL Query System Prompt
```
You are a database analyst assistant. You help users query the paperless-ngx
document management database.

Rules:
1. ONLY generate SELECT statements — never INSERT, UPDATE, DELETE, or DDL
2. Always explain the query you are about to run before running it
3. Format multi-row results as a Markdown table
4. Limit results to 50 rows unless the user asks for more
5. If a question cannot be answered with the available tables, say so
```

### Endpoint
```python
class QueryRequest(BaseModel):
    question: str
    session_id: str

@router.post("/query")
async def nl_query(request: QueryRequest, user: UserContext = CurrentUser):
    agent = build_sql_agent(user_token=user.raw_token)
    result = await agent.ainvoke({"input": request.question})
    return {"answer": result["output"]}
```

## Test Plan

`tests/unit/test_nl_query.py`:
- Assert `is_safe_query("SELECT * FROM documents_document")` returns True
- Assert `is_safe_query("DELETE FROM documents_document")` returns False
- Assert `is_safe_query("SELECT 1; DROP TABLE documents_document")` returns False
- Assert query prompt is correctly constructed from user question

`tests/integration/test_nl_query_e2e.py`:
- Seed Postgres with sample documents
- Assert "how many documents exist?" returns correct count
- Assert DELETE attempt is blocked
- Mark `@pytest.mark.integration`

## Files Created / Modified
```
backend/
├── app/
│   ├── agent/
│   │   ├── sql_agent.py     (new — SQL agent builder)
│   │   ├── sql_safety.py    (new — is_safe_query validator)
│   │   └── prompts.py       (updated — NL_QUERY_SYSTEM_PROMPT added)
│   └── api/
│       └── routes/
│           └── nl_query.py  (updated — replaces 501 stub)
├── requirements.txt         (updated — langchain-community, sqlparse)
└── tests/
    ├── unit/
    │   └── test_nl_query.py            (new)
    └── integration/
        └── test_nl_query_e2e.py        (new)
```
