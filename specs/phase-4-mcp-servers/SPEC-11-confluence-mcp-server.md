# SPEC-11: Confluence MCP Server

## Goal
Build the Confluence MCP server — a microservice that wraps the Atlassian
Confluence REST API and exposes search and retrieval tools to the LangChain
agent. Enables the copilot to answer questions grounded in the imported
paperless-ngx documentation.

## Dependencies
- SPEC-06 (Confluence populated with paperless-ngx docs)
- SPEC-07 (MCP server contract)

## Scope
- `mcp-servers/confluence/` — standalone FastAPI service
- Tool: `search_confluence(query)` — full-text search across the SCRUM space
- Tool: `get_page(page_id)` — returns full page content by ID
- Tool: `get_page_by_title(title)` — finds and returns a page by exact or fuzzy title
- Tool: `list_space_pages()` — returns top-level page list for the SCRUM space
- JWT validation on all `/invoke` requests
- Atlassian API token forwarded from JWT payload (or pulled from env — see design note)
- Dockerfile and docker-compose entry

## Out of Scope
- Creating or updating Confluence pages
- Confluence spaces beyond SCRUM
- Codebase or Jira tools

## Acceptance Criteria
1. `GET http://localhost:8002/health` returns `{"status": "ok", "service": "mcp-confluence"}`
2. `GET http://localhost:8002/tools` returns 4 tool definitions
3. `POST /invoke` with `{"tool": "search_confluence", "input": {"query": "installation"}}` returns at least one result
4. `POST /invoke` without JWT returns 401
5. `get_page` returns page title and body stripped of HTML tags
6. Agent stub in SPEC-08 is updated to call this real server
7. `pytest mcp-servers/confluence/tests/ -v` passes

## Technical Design

### Auth Design Note
In a production system with Azure AD, the user's token would be forwarded to
Confluence for per-user permission enforcement. With local JWT, the MCP server
uses the `ATLASSIAN_API_TOKEN` from env for all Confluence calls (single-user
dev setup). The token forwarding infrastructure is still built — the MCP server
reads `Authorization: Bearer <jwt>` and validates it — but the downstream
Confluence call always uses the env token. This makes the transition to real
delegated auth straightforward later.

### Confluence API Calls

`search_confluence`:
```
GET /wiki/rest/api/content/search?cql=space=SCRUM AND text~"{query}"&limit=10
```
Returns: list of `{id, title, url, excerpt}`

`get_page`:
```
GET /wiki/rest/api/content/{page_id}?expand=body.storage
```
Strip HTML from `body.storage.value` using `BeautifulSoup`. Return plain text.

`get_page_by_title`:
```
GET /wiki/rest/api/content?spaceKey=SCRUM&title={title}&expand=body.storage
```

`list_space_pages`:
```
GET /wiki/rest/api/space/SCRUM/content/page?depth=root&limit=50
```

### Result Format
All tools return a plain string suitable for injection into the LLM context.
For search results:
```
[1] Installation Guide (page_id: 12345)
Excerpt: Paperless-ngx can be installed using Docker Compose...
URL: https://yoursite.atlassian.net/wiki/...

[2] Configuration Reference (page_id: 12346)
...
```

### HTTP Client
Use `httpx` with Basic Auth:
```python
import httpx, base64
from app.config import get_settings

def get_confluence_client() -> httpx.AsyncClient:
    s = get_settings()
    token = base64.b64encode(f"{s.atlassian_email}:{s.atlassian_api_token}".encode()).decode()
    return httpx.AsyncClient(
        base_url=f"https://{s.atlassian_domain}",
        headers={"Authorization": f"Basic {token}", "Accept": "application/json"},
    )
```

## Test Plan

`tests/unit/test_confluence_tools.py`:
- Assert `search_confluence` formats API response correctly (mocked httpx)
- Assert HTML stripping from page body works correctly
- Assert `list_space_pages` returns formatted page list

`tests/unit/test_confluence_auth.py`:
- Assert valid JWT passes, invalid returns 401

`tests/integration/test_confluence_real.py` (requires real Atlassian creds):
- Assert search returns at least one result for "installation"
- Assert `get_page` returns non-empty content
- Mark with `@pytest.mark.integration`

## Files Created / Modified
```
mcp-servers/confluence/
├── main.py              (new)
├── tools.py             (new)
├── auth.py              (new — same pattern as SPEC-10)
├── requirements.txt     (new)
├── Dockerfile           (new)
└── tests/
    ├── test_tools.py    (new)
    ├── test_auth.py     (new)
    └── test_integration.py (new)
docker-compose.yml       (updated — mcp-confluence service)
backend/app/agent/tools.py  (updated — search_confluence stub replaced)
```
