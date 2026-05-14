# Phase 4 MCP Servers Design

**Date:** 2026-05-14
**Specs covered:** SPEC-10 (Codebase), SPEC-11 (Confluence), SPEC-12 (Jira)
**Status:** Approved

---

## Goal

Build three standalone FastAPI microservices — one each for the codebase, Confluence,
and Jira data sources — that expose tool endpoints for the LangChain agent. After this
phase the agent moves from 3 stub tools to 12 real tools backed by live data.

---

## Decisions Made During Brainstorming

| Question | Decision |
|----------|----------|
| How many agent tools after Phase 4? | All 12 (4 per MCP server) |
| Scope filter in codebase search? | No filter until SPEC-17 |
| Code sharing between MCP servers? | Copy `auth.py`, no shared library (YAGNI) |
| Backend tool invocation pattern? | `MCPClient` helper + 12 explicit `@tool` functions |
| MCP server module layout? | Flat (no `app/` sub-package) |

---

## Shared MCP Server Structure

Every server follows the same flat layout:

```
mcp-servers/<name>/
├── main.py          # FastAPI app: /health, /tools, /invoke
├── config.py        # pydantic-settings; get_settings() via lru_cache
├── auth.py          # verify_token FastAPI dependency (copied across all three)
├── tools.py         # async tool implementations returning plain strings
├── requirements.txt
├── Dockerfile       # python:3.11-slim, uvicorn entry point
└── tests/
    ├── test_tools.py
    └── test_auth.py
```

### `/invoke` dispatch pattern

`main.py` defines `TOOL_REGISTRY: dict[str, Callable]`. The `/invoke` endpoint looks
up the tool by name and returns HTTP 400 with a descriptive message for unknown names.
All tool functions are `async` and return `str`.

### JWT auth (auth.py — identical in all three servers)

```python
async def verify_token(authorization: str = Header(...)) -> dict:
    try:
        token = authorization.removeprefix("Bearer ")
        payload = jwt.decode(token, get_settings().jwt_secret,
                             algorithms=[get_settings().jwt_algorithm])
        return payload
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
```

Missing `Authorization` header → FastAPI raises 422 automatically (no extra handling
needed).

### Error handling in tools

All tool functions catch `httpx.HTTPStatusError`, `httpx.RequestError`, and
`FileNotFoundError` internally and return descriptive error strings. Exceptions are
never propagated to the LLM context.

---

## SPEC-10: Codebase MCP Server

**Port:** 8001

### Config env vars

| Var | Purpose |
|-----|---------|
| `JWT_SECRET` | Token validation |
| `JWT_ALGORITHM` | Default HS256 |
| `QDRANT_URL` | Qdrant instance (shared with backend) |
| `AZURE_OPENAI_ENDPOINT` | Embedding API |
| `AZURE_OPENAI_API_KEY` | Embedding API key |
| `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` | Embedding model name |
| `AZURE_OPENAI_API_VERSION` | API version |
| `PAPERLESS_REPO_PATH` | Default `/data/paperless-ngx` (Docker volume) |

### Tools

**`search_codebase(query: str)`**
- Embeds query with `AzureOpenAIEmbeddings`
- Queries Qdrant collection `"codebase"` with no scope filter (deferred to SPEC-17)
- Returns top-8 results as `[file_path:line_start]\n<content>` blocks

**`get_file(file_path: str)`**
- Resolves `PAPERLESS_REPO_PATH / file_path`
- Path-traversal guard: raises 400 if resolved path escapes `PAPERLESS_REPO_PATH`
- Returns file content, truncated to ~8 000 chars with a note if truncated
- Returns descriptive error string if path does not exist

**`list_directory(directory_path: str)`**
- Same traversal guard
- Returns sorted entries, each prefixed `[FILE]` or `[DIR]`
- Returns descriptive error string if path does not exist

**`get_symbol(symbol_name: str)`**
- Qdrant scroll on collection `"codebase"` with exact `chunk_name` match filter
- Falls back to semantic search on the name against the same collection if no exact match
- Returns matching chunk(s) formatted as code blocks

### Docker Compose entry

```yaml
mcp-codebase:
  build: ./mcp-servers/codebase
  container_name: copilot-mcp-codebase
  ports:
    - "8001:8001"
  volumes:
    - ./data/paperless-ngx:/data/paperless-ngx:ro
  env_file: .env
  environment:
    QDRANT_URL: "http://qdrant:6333"
  networks:
    - copilot-net
  depends_on:
    qdrant:
      condition: service_healthy
```

---

## SPEC-11: Confluence MCP Server

**Port:** 8002

### Config env vars

`JWT_SECRET`, `JWT_ALGORITHM`, `ATLASSIAN_DOMAIN`, `ATLASSIAN_EMAIL`,
`ATLASSIAN_API_TOKEN`, `CONFLUENCE_SPACE_KEY` (default `"SCRUM"`)

### HTTP client

```python
def get_confluence_client() -> httpx.AsyncClient:
    s = get_settings()
    token = base64.b64encode(
        f"{s.atlassian_email}:{s.atlassian_api_token}".encode()
    ).decode()
    return httpx.AsyncClient(
        base_url=f"https://{s.atlassian_domain}",
        headers={"Authorization": f"Basic {token}", "Accept": "application/json"},
    )
```

Factory function (not module-level singleton) so tests can mock it cleanly.

### Tools

**`search_confluence(query: str)`**
- CQL: `space={SPACE_KEY} AND text~"{query}"`, limit 10
- Returns numbered list: `[N] Title (id: X)\nExcerpt: ...\nURL: ...`

**`get_page(page_id: str)`**
- Expands `body.storage`, strips HTML with `BeautifulSoup(...).get_text()`
- Returns `# Title\n\n<plain text>`

**`get_page_by_title(title: str)`**
- `spaceKey` + `title` query with `body.storage` expansion
- Returns same format as `get_page`, or `"Page not found: {title}"`

**`list_space_pages()`**
- Root-level pages of the configured space, limit 50
- Returns numbered list of `Title (id: X)` lines

### Docker Compose entry

```yaml
mcp-confluence:
  build: ./mcp-servers/confluence
  container_name: copilot-mcp-confluence
  ports:
    - "8002:8002"
  env_file: .env
  networks:
    - copilot-net
```

### Integration tests

`tests/test_integration.py` — all tests marked `@pytest.mark.integration` and skipped
if `ATLASSIAN_API_TOKEN` is absent or empty. Not run by default CI; require explicit
`pytest -m integration`.

---

## SPEC-12: Jira MCP Server

**Port:** 8003

### Config env vars

`JWT_SECRET`, `JWT_ALGORITHM`, `ATLASSIAN_DOMAIN`, `ATLASSIAN_EMAIL`,
`ATLASSIAN_API_TOKEN`, `JIRA_PROJECT_KEY` (default `"SCRUM"`)

### ADF parser (`adf_parser.py`)

Standalone recursive function — no external dependencies beyond the stdlib:

```python
def adf_to_text(node: dict) -> str:
    if node.get("type") == "text":
        return node.get("text", "")
    return " ".join(adf_to_text(child) for child in node.get("content", []))
```

Handles `paragraph`, `text`, `hardBreak`, `codeBlock`, `bulletList`, `orderedList`,
`listItem`, `heading`. Returns `""` for unknown types without raising.

### Tools

**`search_jira(query: str)`**
- JQL: `project={KEY} AND text~"{query}" ORDER BY updated DESC`, maxResults 10
- Returns formatted issue summaries

**`get_issue(issue_key: str)`**
- `GET /rest/api/3/issue/{key}?fields=summary,description,status,labels,created,updated`
- Description parsed with `adf_to_text`
- Returns full detail block

**`list_open_issues(label: str = "")`**
- JQL: `project={KEY} AND status=Open [AND labels="{label}"] ORDER BY created DESC`
- maxResults 25

**`get_recent_issues(days: int = 7)`**
- JQL: `project={KEY} AND updated >= -{days}d ORDER BY updated DESC`
- maxResults 20

### Docker Compose entry

```yaml
mcp-jira:
  build: ./mcp-servers/jira
  container_name: copilot-mcp-jira
  ports:
    - "8003:8003"
  env_file: .env
  networks:
    - copilot-net
```

### Integration tests

Same pattern as Confluence — `@pytest.mark.integration`, skipped without real creds.

---

## Backend: `tools.py` Rewrite

### `MCPClient`

```python
class MCPClient:
    def __init__(self, base_url: str, user_token: str) -> None: ...

    async def invoke(self, tool: str, input: dict) -> str:
        """POST /invoke, return output string, raise ToolError on HTTP error."""
```

- Uses `async with httpx.AsyncClient() as client:` per `invoke` call — no shared connection pool at this stage
- Raises `ToolError` (custom exception) on non-2xx; the `@tool` wrapper catches it and
  returns the error message as a string so the agent sees context, not a crash

### `get_tools(user_token: str) -> list[BaseTool]`

Returns 12 `@tool`-decorated async functions, grouped by server:

```
Codebase:   search_codebase, get_file, list_directory, get_symbol
Confluence: search_confluence, get_page, get_page_by_title, list_space_pages
Jira:       search_jira, get_issue, list_open_issues, get_recent_issues
```

Each function is a one-liner delegating to the relevant `MCPClient.invoke` call.

---

## Testing Strategy

### Unit tests (each MCP server)

- `test_tools.py` — mock Qdrant / httpx, assert output formatting, path traversal
  rejection, error string on missing resources
- `test_auth.py` — valid token passes, expired/invalid returns 401, missing header
  returns 422

### Backend unit tests

- `test_tools.py` — mock `MCPClient.invoke`, assert each `@tool` delegates correctly
  and converts `ToolError` to a string

### Integration tests (Confluence + Jira)

- Gated with `@pytest.mark.integration` — requires live Atlassian credentials
- Not part of default `pytest` run

---

## Implementation Order

Per CLAUDE.md: one spec branch at a time, merge before starting the next.

1. `spec/10-codebase-mcp-server` → implement → test → merge → verify `/health` + `/chat`
2. `spec/11-confluence-mcp-server` → implement → test → merge → verify
3. `spec/12-jira-mcp-server` → implement → test → merge → verify

Post-merge verification for each: `docker-compose up -d mcp-<name>` + `curl /health`
+ `POST /api/chat` with the spec's test question.
