"""MCP server HTTP client with JWT token forwarding."""
import httpx

from app.config import get_settings


class MCPAuthError(Exception):
    """Raised when an MCP server rejects the user token with HTTP 401."""


class MCPClient:
    """Async HTTP client for any MCP server /invoke endpoint.

    Forwards the user's JWT in every request and distinguishes auth failures
    (401 → MCPAuthError) from other server errors (HTTPStatusError).
    """

    def __init__(self, base_url: str, user_token: str) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = user_token

    async def invoke(self, tool_name: str, tool_input: dict[str, object]) -> str:
        """POST to /invoke and return the output string.

        Raises:
            MCPAuthError: if the MCP server returns HTTP 401.
            httpx.HTTPStatusError: for other non-2xx responses.
        """
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self._base_url}/invoke",
                json={"tool": tool_name, "input": tool_input},
                headers={"Authorization": f"Bearer {self._token}"},
            )
        if response.status_code == 401:
            raise MCPAuthError(f"MCP server rejected token: {response.text}")
        response.raise_for_status()
        return str(response.json()["output"])


def get_mcp_codebase(user_token: str) -> MCPClient:
    """Return an MCPClient configured for the codebase MCP server."""
    return MCPClient(get_settings().mcp_codebase_url, user_token)


def get_mcp_confluence(user_token: str) -> MCPClient:
    """Return an MCPClient configured for the Confluence MCP server."""
    return MCPClient(get_settings().mcp_confluence_url, user_token)


def get_mcp_jira(user_token: str) -> MCPClient:
    """Return an MCPClient configured for the Jira MCP server."""
    return MCPClient(get_settings().mcp_jira_url, user_token)
