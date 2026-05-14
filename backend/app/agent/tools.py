"""Tool registry for the LangChain agent — tools gated by user scopes."""
from langchain_core.tools import BaseTool, tool

from app.agent.mcp_client import MCPAuthError, MCPClient
from app.config import get_settings


def get_tools(user_token: str, user_scopes: list[str]) -> list[BaseTool]:
    """Return agent tools filtered to those the user's scopes permit.

    Scope mapping:
      codebase:read   → search_codebase, get_file, list_directory, get_symbol
      confluence:read → search_confluence, get_page, get_page_by_title, list_space_pages
      jira:read       → search_jira, get_issue, list_open_issues, get_recent_issues

    MCPAuthError (HTTP 401 from MCP server) is caught per-tool and returned as a
    user-facing string so the agent can continue with other tools. Other HTTP errors
    propagate to the chat route's exception handler.
    """
    settings = get_settings()
    codebase = MCPClient(settings.mcp_codebase_url, user_token)
    confluence = MCPClient(settings.mcp_confluence_url, user_token)
    jira = MCPClient(settings.mcp_jira_url, user_token)

    result: list[BaseTool] = []

    if "codebase:read" in user_scopes:

        @tool
        async def search_codebase(query: str) -> str:
            """Search the paperless-ngx codebase for relevant code."""
            try:
                return await codebase.invoke("search_codebase", {"query": query})
            except MCPAuthError as exc:
                return f"Authentication error: {exc}"

        @tool
        async def get_file(file_path: str) -> str:
            """Retrieve the full content of a source file by relative path."""
            try:
                return await codebase.invoke("get_file", {"file_path": file_path})
            except MCPAuthError as exc:
                return f"Authentication error: {exc}"

        @tool
        async def list_directory(directory_path: str) -> str:
            """List files and subdirectories at a relative path in the codebase."""
            try:
                return await codebase.invoke("list_directory", {"directory_path": directory_path})
            except MCPAuthError as exc:
                return f"Authentication error: {exc}"

        @tool
        async def get_symbol(symbol_name: str) -> str:
            """Look up a function or class by name in the codebase."""
            try:
                return await codebase.invoke("get_symbol", {"symbol_name": symbol_name})
            except MCPAuthError as exc:
                return f"Authentication error: {exc}"

        result.extend([search_codebase, get_file, list_directory, get_symbol])

    if "confluence:read" in user_scopes:

        @tool
        async def search_confluence(query: str) -> str:
            """Search Confluence documentation for relevant pages."""
            try:
                return await confluence.invoke("search_confluence", {"query": query})
            except MCPAuthError as exc:
                return f"Authentication error: {exc}"

        @tool
        async def get_page(page_id: str) -> str:
            """Retrieve a Confluence page by its ID."""
            try:
                return await confluence.invoke("get_page", {"page_id": page_id})
            except MCPAuthError as exc:
                return f"Authentication error: {exc}"

        @tool
        async def get_page_by_title(title: str) -> str:
            """Find and return a Confluence page by its title."""
            try:
                return await confluence.invoke("get_page_by_title", {"title": title})
            except MCPAuthError as exc:
                return f"Authentication error: {exc}"

        @tool
        async def list_space_pages() -> str:
            """List top-level pages in the Confluence SCRUM space."""
            try:
                return await confluence.invoke("list_space_pages", {})
            except MCPAuthError as exc:
                return f"Authentication error: {exc}"

        result.extend([search_confluence, get_page, get_page_by_title, list_space_pages])

    if "jira:read" in user_scopes:

        @tool
        async def search_jira(query: str) -> str:
            """Search Jira for relevant tickets."""
            try:
                return await jira.invoke("search_jira", {"query": query})
            except MCPAuthError as exc:
                return f"Authentication error: {exc}"

        @tool
        async def get_issue(issue_key: str) -> str:
            """Retrieve full Jira issue details by key (e.g. SCRUM-42)."""
            try:
                return await jira.invoke("get_issue", {"issue_key": issue_key})
            except MCPAuthError as exc:
                return f"Authentication error: {exc}"

        @tool
        async def list_open_issues(label: str = "") -> str:
            """List open Jira issues, optionally filtered by label."""
            try:
                return await jira.invoke("list_open_issues", {"label": label})
            except MCPAuthError as exc:
                return f"Authentication error: {exc}"

        @tool
        async def get_recent_issues(days: int = 7) -> str:
            """List Jira issues updated in the last N days."""
            try:
                return await jira.invoke("get_recent_issues", {"days": days})
            except MCPAuthError as exc:
                return f"Authentication error: {exc}"

        result.extend([search_jira, get_issue, list_open_issues, get_recent_issues])

    return result
