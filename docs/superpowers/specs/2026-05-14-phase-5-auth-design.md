# Phase 5 Auth Design

**Date:** 2026-05-14
**Specs covered:** SPEC-16 (JWT Auth), SPEC-17 (Permission-Scoped Retrieval), SPEC-18 (Token Forwarding)
**Status:** Approved

---

## Decisions Made During Brainstorming

| Question | Decision |
|----------|----------|
| SPEC-18 tool count | Keep all 12 Phase 4 tools — the 3-tool snippet was a pattern illustration |
| SPEC-17 user_scopes in get_tools() | Gate tool exposure — only include tools the user's scopes permit |
| ChatRequest.user_token | Remove entirely — token comes exclusively from Authorization header |
| Auth implementation style | FastAPI dependency (not Starlette middleware) as the spec prescribes |
| Old MCPClient/ToolError in tools.py | Replaced by new mcp_client.py — not augmented alongside |

---

## SPEC-16: JWT Authentication

### Goal
Every `/api/*` request requires a valid Bearer token. `/health` and `/ready` remain unauthenticated.

### New Files

**`backend/app/models/auth.py`**
```python
class UserContext(BaseModel):
    user_id: str
    scopes: list[str]
    raw_token: str
```

**`backend/app/api/middleware/auth.py`** — `get_current_user()` async FastAPI dependency:
- Missing `Authorization` header → 401 `{"error": "missing_token"}`
- Non-`Bearer` token → 401 `{"error": "invalid_token"}`
- `ExpiredSignatureError` → 401 `{"error": "expired_token"}`
- Other `JWTError` → 401 `{"error": "invalid_token"}`
- Valid token → `UserContext(user_id=payload["sub"], scopes=payload.get("scopes", []), raw_token=token)`

**`backend/app/api/deps.py`**
```python
CurrentUser = Depends(get_current_user)
```
Re-export for convenient import in route files.

### Modified Files

**`backend/app/models/chat.py`** — remove `user_token` field (now comes from Authorization header)

**`backend/app/api/routes/chat.py`** — add `user: UserContext = CurrentUser` parameter. `build_agent` still takes only `user_token` at this stage (SPEC-17 adds `user_scopes`):
```python
@router.post("/chat")
async def chat(request: ChatRequest, user: UserContext = CurrentUser):
    agent = build_agent(request.session_id, user_token=user.raw_token)
```

### Tests

`tests/unit/test_auth_middleware.py` (6 cases):
- Missing header → 401 `error: missing_token`
- Non-Bearer header → 401 `error: invalid_token`
- Expired token → 401 `error: expired_token`
- Malformed JWT → 401 `error: invalid_token`
- Valid token → `UserContext` with correct `user_id` and `scopes`
- Missing `scopes` claim in payload → `scopes` defaults to `[]`

`tests/unit/test_auth_route_protection.py` (3 cases):
- `/api/chat` without token → 401
- `/health` without token → 200
- `/ready` without token → 200

### Verification After Merge
```bash
# Must return 401
curl -s -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "hi", "session_id": "s1"}' | python -m json.tool

# Must return 200
curl -s -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $DEV_JWT_TOKEN" \
  -d '{"message": "hi", "session_id": "s1"}'
```

---

## SPEC-17: Permission-Scoped Retrieval

### Goal
Users only get tools (and RAG results) for data sources their token's scopes permit.

### Scope-to-Tool Mapping

```python
SCOPE_TOOL_GROUPS = {
    "codebase:read":   [search_codebase, get_file, list_directory, get_symbol],
    "confluence:read": [search_confluence, get_page, get_page_by_title, list_space_pages],
    "jira:read":       [search_jira, get_issue, list_open_issues, get_recent_issues],
}
```

`get_tools(user_token, user_scopes)` iterates `SCOPE_TOOL_GROUPS`, includes a group's tools only if the matching scope is in `user_scopes`. Empty or unknown scopes → zero tools.

### Retriever Update

`backend/app/rag/retriever.py` adds:

```python
SCOPE_COLLECTION_MAP: dict[str, str] = {
    "codebase:read":   "codebase",
    "confluence:read": "confluence",
    "jira:read":       "jira",
}
```

New top-level `retrieve(query, scopes, top_k=8)`:
1. Maps scopes → allowed collections via `SCOPE_COLLECTION_MAP`
2. Returns `[]` if no allowed collections
3. Queries each allowed collection with `top_k // len(collections)` (min 2)
4. Merges and re-ranks by score, returns top_k

Existing `retrieve(query, scopes, collection, top_k)` (single-collection with Qdrant `MatchAny` scope metadata filter) becomes `_retrieve_from_collection(query, collection, top_k)` (private, **no metadata scope filter** — collection selection is now the sole scope enforcement). The cache key for `_retrieve_from_collection` drops the `scopes` component (no longer needed since collection selection is the boundary).

**Test impact:** The existing test `test_retrieve_scope_filter_uses_match_any_with_provided_scopes` checks for a `MatchAny` metadata filter on every Qdrant call. This test is replaced in SPEC-17 with a new test that verifies collection selection. The other existing retriever tests (caching, `top_k`, cache TTL) pass unchanged because they mock Qdrant and don't test the filter specifically.

### Agent + Chat Route Update

`build_agent(session_id, user_token, user_scopes)` — passes `user_scopes` to `get_tools`.

`chat.py` passes `user_scopes=user.scopes` to `build_agent`.

### Tests

`tests/unit/test_permission_retrieval.py` (4 cases):
- `codebase:read` only → only codebase collection queried
- `[codebase:read, confluence:read]` → both collections queried, results merged by score
- Empty scopes → `[]` returned immediately
- Unknown scope → ignored, effectively same as empty

`tests/unit/test_scope_collection_map.py` (2 cases):
- All keys in `SCOPE_COLLECTION_MAP` appear in `SCOPE_TOOL_GROUPS`
- All values in `SCOPE_COLLECTION_MAP` are valid Qdrant collection names (defined in `ensure_collection`)

### Verification After Merge
Remove `confluence:read` from `JWT_TEST_USER_SCOPES` in `.env`, regenerate token, confirm agent chat uses only codebase tools.

---

## SPEC-18: Token Forwarding to MCP Tools

### Goal
Every outbound MCP call carries `Authorization: Bearer <user_token>`. A 401 from any MCP server is reported as a user-facing string, not a crash.

### New File: `backend/app/agent/mcp_client.py`

```python
class MCPAuthError(Exception):
    pass

class MCPClient:
    def __init__(self, base_url: str, user_token: str) -> None: ...

    async def invoke(self, tool_name: str, tool_input: dict[str, object]) -> str:
        # POSTs to /invoke with Authorization: Bearer <token>
        # 401 → MCPAuthError
        # other non-2xx → httpx.HTTPStatusError (propagates up)
        # 2xx → returns response.json()["output"]

def get_mcp_codebase(user_token: str) -> MCPClient: ...
def get_mcp_confluence(user_token: str) -> MCPClient: ...
def get_mcp_jira(user_token: str) -> MCPClient: ...
```

### `backend/app/agent/tools.py` Changes

- Remove `MCPClient`, `ToolError` class definitions
- Import `MCPClient`, `MCPAuthError` from `app.agent.mcp_client`
- Import factory functions `get_mcp_codebase`, `get_mcp_confluence`, `get_mcp_jira`
- All 12 tools catch `MCPAuthError` → return `"Authentication error: {e}"`
- Other HTTP/connectivity errors propagate to chat route's `except Exception` handler

### Tests: `tests/unit/test_mcp_client.py` (4 cases)

- `MCPClient.invoke` sends `Authorization: Bearer <token>` header
- 401 response → raises `MCPAuthError`
- Non-401 non-200 response → raises `httpx.HTTPStatusError`
- Tool wraps `MCPAuthError` into user-facing string (not re-raised)

### Verification After Merge
Make a request where MCP token would be invalid; confirm agent response contains `"Authentication error:"` rather than a Python traceback or server crash.

---

## Implementation Order (per CLAUDE.md)

1. `spec/16-jwt-authentication` — branch, implement, all tests pass, pre-merge check, merge
2. `spec/17-permission-scoped-retrieval` — branch from updated main, implement, test, merge
3. `spec/18-token-forwarding` — branch from updated main, implement, test, merge

Each spec updates `README.md` after merge.
