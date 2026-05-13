# SPEC-18: Token Forwarding to MCP Tools

## Goal
Ensure the user's JWT is forwarded from the FastAPI backend to every outbound
MCP server call, so MCP servers can validate the token and (in production) use
it for delegated API access. After this spec, no MCP call is made without a
valid token attached.

## Dependencies
- SPEC-10, 11, 12 (MCP servers with JWT validation)
- SPEC-16 (UserContext available on every request)

## Scope
- `backend/app/agent/mcp_client.py` — HTTP client that injects the user token
- Update all three MCP tool implementations to use `mcp_client` instead of bare `httpx`
- Integration test confirming token is present on MCP server calls
- Ensure a missing or invalid token causes the MCP call to fail with a clear error

## Out of Scope
- Changing how MCP servers validate tokens (done in SPEC-10–12)
- Azure AD delegated auth (future upgrade)

## Acceptance Criteria
1. All MCP tool calls include `Authorization: Bearer <user_token>` header
2. Removing the token from `UserContext` causes MCP calls to return 401 and the agent reports the error
3. `mcp_client.post("/invoke", ...)` raises `MCPAuthError` on 401 from the MCP server
4. Unit tests confirm token injection without real HTTP calls
5. `mypy app/` passes with no new errors

## Technical Design

### MCP Client (app/agent/mcp_client.py)
```python
import httpx
from app.config import get_settings

class MCPAuthError(Exception):
    pass

class MCPClient:
    def __init__(self, base_url: str, user_token: str):
        self.base_url = base_url
        self.user_token = user_token

    async def invoke(self, tool_name: str, tool_input: dict) -> str:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/invoke",
                json={"tool": tool_name, "input": tool_input},
                headers={"Authorization": f"Bearer {self.user_token}"},
                timeout=30.0,
            )
        if response.status_code == 401:
            raise MCPAuthError(f"MCP server rejected token: {response.text}")
        response.raise_for_status()
        return response.json()["output"]

def get_mcp_codebase(user_token: str) -> MCPClient:
    return MCPClient(get_settings().mcp_codebase_url, user_token)

def get_mcp_confluence(user_token: str) -> MCPClient:
    return MCPClient(get_settings().mcp_confluence_url, user_token)

def get_mcp_jira(user_token: str) -> MCPClient:
    return MCPClient(get_settings().mcp_jira_url, user_token)
```

### Updated Tool Implementations
Each tool in `backend/app/agent/tools.py` is updated to use `MCPClient`:

```python
def get_tools(user_token: str, user_scopes: list[str]) -> list:

    codebase = get_mcp_codebase(user_token)
    confluence = get_mcp_confluence(user_token)
    jira = get_mcp_jira(user_token)

    @tool
    async def search_codebase(query: str) -> str:
        """Search the paperless-ngx codebase for relevant code."""
        try:
            return await codebase.invoke("search_codebase", {"query": query})
        except MCPAuthError as e:
            return f"Authentication error: {e}"

    @tool
    async def search_confluence(query: str) -> str:
        """Search Confluence documentation."""
        try:
            return await confluence.invoke("search_confluence", {"query": query})
        except MCPAuthError as e:
            return f"Authentication error: {e}"

    @tool
    async def search_jira(query: str) -> str:
        """Search Jira for relevant tickets."""
        try:
            return await jira.invoke("search_jira", {"query": query})
        except MCPAuthError as e:
            return f"Authentication error: {e}"

    return [search_codebase, search_confluence, search_jira]
```

### Error Handling
`MCPAuthError` is caught within each tool and returned as a user-facing string.
The agent continues and can still answer from other tools or its own knowledge.
This prevents one failing MCP server from crashing the entire agent turn.

## Test Plan

`tests/unit/test_mcp_client.py`:
- Assert `MCPClient.invoke()` sends correct `Authorization` header (mocked httpx)
- Assert 401 response raises `MCPAuthError`
- Assert non-200 non-401 raises `httpx.HTTPStatusError`
- Assert tool wraps `MCPAuthError` into a user-facing string

## Files Created / Modified
```
backend/
├── app/
│   └── agent/
│       ├── mcp_client.py   (new)
│       └── tools.py        (updated — all tools use MCPClient)
└── tests/
    └── unit/
        └── test_mcp_client.py  (new)
```
