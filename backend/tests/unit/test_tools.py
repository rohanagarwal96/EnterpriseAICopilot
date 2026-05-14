"""Tests for MCPClient and get_tools() scope gating."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

ALL_SCOPES = ["codebase:read", "confluence:read", "jira:read"]


@pytest.mark.asyncio
async def test_mcp_client_invoke_returns_output_string() -> None:
    from app.agent.tools import MCPClient

    mock_resp = MagicMock()
    mock_resp.json.return_value = {"output": "result text"}
    mock_resp.raise_for_status = MagicMock()

    mock_client_instance = AsyncMock()
    mock_client_instance.post = AsyncMock(return_value=mock_resp)

    with patch("app.agent.tools.httpx.AsyncClient") as mock_cls:
        mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)
        client = MCPClient("http://mcp-codebase:8001", "tok")
        result = await client.invoke("search_codebase", {"query": "q"})

    assert result == "result text"


@pytest.mark.asyncio
async def test_search_codebase_tool_returns_error_string_on_mcp_failure() -> None:
    from app.agent.tools import ToolError, get_tools

    mock_settings = MagicMock()
    mock_settings.mcp_codebase_url = "http://mcp-codebase:8001"
    mock_settings.mcp_confluence_url = "http://mcp-confluence:8002"
    mock_settings.mcp_jira_url = "http://mcp-jira:8003"

    with patch("app.agent.tools.get_settings", return_value=mock_settings):
        tools = get_tools("test-token", user_scopes=ALL_SCOPES)

    search_tool = next(t for t in tools if t.name == "search_codebase")

    with patch("app.agent.tools.MCPClient.invoke", side_effect=ToolError("down")):
        result = await search_tool.ainvoke({"query": "x"})

    assert "[codebase error]" in result


@pytest.mark.asyncio
async def test_get_tools_with_all_scopes_returns_twelve_tools() -> None:
    from app.agent.tools import get_tools

    mock_settings = MagicMock()
    mock_settings.mcp_codebase_url = "http://mcp-codebase:8001"
    mock_settings.mcp_confluence_url = "http://mcp-confluence:8002"
    mock_settings.mcp_jira_url = "http://mcp-jira:8003"

    with patch("app.agent.tools.get_settings", return_value=mock_settings):
        tools = get_tools("tok", user_scopes=ALL_SCOPES)

    assert len(tools) == 12
    tool_names = [t.name for t in tools]
    for name in [
        "search_codebase", "get_file", "list_directory", "get_symbol",
        "search_confluence", "get_page", "get_page_by_title", "list_space_pages",
        "search_jira", "get_issue", "list_open_issues", "get_recent_issues",
    ]:
        assert name in tool_names


@pytest.mark.asyncio
async def test_get_tools_with_codebase_scope_only_returns_four_tools() -> None:
    from app.agent.tools import get_tools

    mock_settings = MagicMock()
    mock_settings.mcp_codebase_url = "http://mcp-codebase:8001"
    mock_settings.mcp_confluence_url = "http://mcp-confluence:8002"
    mock_settings.mcp_jira_url = "http://mcp-jira:8003"

    with patch("app.agent.tools.get_settings", return_value=mock_settings):
        tools = get_tools("tok", user_scopes=["codebase:read"])

    assert len(tools) == 4
    tool_names = [t.name for t in tools]
    assert "search_codebase" in tool_names
    assert "search_confluence" not in tool_names
    assert "search_jira" not in tool_names


@pytest.mark.asyncio
async def test_get_tools_with_empty_scopes_returns_zero_tools() -> None:
    from app.agent.tools import get_tools

    mock_settings = MagicMock()
    mock_settings.mcp_codebase_url = "http://mcp-codebase:8001"
    mock_settings.mcp_confluence_url = "http://mcp-confluence:8002"
    mock_settings.mcp_jira_url = "http://mcp-jira:8003"

    with patch("app.agent.tools.get_settings", return_value=mock_settings):
        tools = get_tools("tok", user_scopes=[])

    assert tools == []
