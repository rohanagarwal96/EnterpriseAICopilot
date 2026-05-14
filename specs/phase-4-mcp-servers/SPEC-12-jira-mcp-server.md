# SPEC-12: Jira MCP Server

## Goal
Build the Jira MCP server — a microservice that wraps the Atlassian Jira REST
API and exposes issue search and retrieval tools to the LangChain agent. Enables
the copilot to answer questions about tickets imported from paperless-ngx's
GitHub issues.

## Dependencies
- SPEC-05 (Jira populated with paperless-ngx issues)
- SPEC-07 (MCP server contract)

## Scope
- `mcp-servers/jira/` — standalone FastAPI service
- Tool: `search_jira(query)` — full-text JQL search across the SCRUM project
- Tool: `get_issue(issue_key)` — returns full issue details by key (e.g. `SCRUM-42`)
- Tool: `list_open_issues(label)` — lists open issues, optionally filtered by label
- Tool: `get_recent_issues(days)` — issues created or updated in the last N days
- JWT validation on all `/invoke` requests
- Dockerfile and docker-compose entry

## Out of Scope
- Creating or updating Jira issues
- Sprint management
- Confluence tools

## Acceptance Criteria
1. `GET http://localhost:8003/health` returns `{"status": "ok", "service": "mcp-jira"}`
2. `GET http://localhost:8003/tools` returns 4 tool definitions
3. `POST /invoke` with `{"tool": "search_jira", "input": {"query": "OCR"}}` returns matching issues
4. `POST /invoke` without JWT returns 401
5. `get_issue` returns issue summary, description, status, and labels
6. Agent stub in SPEC-08 is updated to call this real server
7. `pytest mcp-servers/jira/tests/ -v` passes

## Technical Design

### JQL Queries

`search_jira(query)`:
```
GET /rest/api/3/search?jql=project=SCRUM AND text~"{query}" ORDER BY updated DESC&maxResults=10
```

`get_issue(issue_key)`:
```
GET /rest/api/3/issue/{issue_key}?fields=summary,description,status,labels,created,updated
```

`list_open_issues(label=None)`:
```
GET /rest/api/3/search?jql=project=SCRUM AND status=Open{label_clause} ORDER BY created DESC&maxResults=25
```
Where `label_clause = f' AND labels="{label}"'` if label provided.

`get_recent_issues(days=7)`:
```
GET /rest/api/3/search?jql=project=SCRUM AND updated >= -{days}d ORDER BY updated DESC&maxResults=20
```

### Result Format
`search_jira` and `list_open_issues` return:
```
[SCRUM-42] Fix OCR language detection for non-Latin scripts
Status: Open | Labels: backend, bug
Created: 2024-03-15
Description: When documents contain primarily...
```

`get_issue` returns full detail including all fields.

### Description Parsing
Jira API v3 returns descriptions in ADF (Atlassian Document Format) JSON.
Parse ADF to plain text by recursively extracting `text` nodes:

```python
def adf_to_text(node: dict) -> str:
    if node.get("type") == "text":
        return node.get("text", "")
    return " ".join(adf_to_text(child) for child in node.get("content", []))
```

### HTTP Client
Same Basic Auth pattern as SPEC-11 Confluence client.

### Auth
Same JWT validation pattern as SPEC-10 and SPEC-11. Share the `auth.py` module
by copying — do not create a shared library at this stage (YAGNI).

## Test Plan

`tests/unit/test_jira_tools.py`:
- Assert `search_jira` formats API response correctly (mocked httpx)
- Assert ADF-to-text converter handles paragraphs, code blocks, lists
- Assert `get_recent_issues` builds correct JQL for given `days` value
- Assert label filtering adds correct JQL clause

`tests/unit/test_jira_auth.py`:
- Assert valid JWT passes, invalid returns 401

`tests/integration/test_jira_real.py` (requires real Atlassian creds):
- Assert search returns results after SPEC-05 import has run
- Mark with `@pytest.mark.integration`

## Files Created / Modified
```
mcp-servers/jira/
├── main.py              (new)
├── tools.py             (new)
├── auth.py              (new)
├── adf_parser.py        (new — ADF to plain text)
├── requirements.txt     (new)
├── Dockerfile           (new)
└── tests/
    ├── test_tools.py    (new)
    ├── test_auth.py     (new)
    └── test_integration.py (new)
docker-compose.yml       (updated — mcp-jira service)
backend/app/agent/tools.py  (updated — search_jira stub replaced)
```
