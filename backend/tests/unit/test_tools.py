"""Tests for MCPClient and get_tools() tool wiring."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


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
        tools = get_tools("test-token")

    search_tool = next(t for t in tools if t.name == "search_codebase")

    with patch("app.agent.tools.MCPClient.invoke", side_effect=ToolError("down")):
        result = await search_tool.ainvoke({"query": "x"})

    assert "[codebase error]" in result


@pytest.mark.asyncio
async def test_get_tools_returns_twelve_tools() -> None:
    from app.agent.tools import get_tools

    mock_settings = MagicMock()
    mock_settings.mcp_codebase_url = "http://mcp-codebase:8001"
    mock_settings.mcp_confluence_url = "http://mcp-confluence:8002"
    mock_settings.mcp_jira_url = "http://mcp-jira:8003"

    with patch("app.agent.tools.get_settings", return_value=mock_settings):
        tools = get_tools("tok")

    tool_names = [t.name for t in tools]
    assert len(tools) == 12
    assert "search_codebase" in tool_names
    assert "get_file" in tool_names
    assert "list_directory" in tool_names
    assert "get_symbol" in tool_names
    assert "search_confluence" in tool_names
    assert "get_page" in tool_names
    assert "get_page_by_title" in tool_names
    assert "list_space_pages" in tool_names
    assert "search_jira" in tool_names
    assert "get_issue" in tool_names
    assert "list_open_issues" in tool_names
    assert "get_recent_issues" in tool_names
