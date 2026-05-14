"""Tests for MCPClient in app.agent.mcp_client."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


@pytest.mark.asyncio
async def test_invoke_sends_authorization_bearer_header() -> None:
    from app.agent.mcp_client import MCPClient

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"output": "result"}
    mock_resp.raise_for_status = MagicMock()

    mock_http = AsyncMock()
    mock_http.post = AsyncMock(return_value=mock_resp)

    with patch("app.agent.mcp_client.httpx.AsyncClient") as mock_cls:
        mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_http)
        mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)
        client = MCPClient("http://mcp-codebase:8001", "my-token")
        await client.invoke("search_codebase", {"query": "q"})

    call_kwargs = mock_http.post.call_args.kwargs
    assert call_kwargs["headers"]["Authorization"] == "Bearer my-token"


@pytest.mark.asyncio
async def test_invoke_returns_output_string_on_200() -> None:
    from app.agent.mcp_client import MCPClient

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"output": "search result"}
    mock_resp.raise_for_status = MagicMock()

    mock_http = AsyncMock()
    mock_http.post = AsyncMock(return_value=mock_resp)

    with patch("app.agent.mcp_client.httpx.AsyncClient") as mock_cls:
        mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_http)
        mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)
        client = MCPClient("http://mcp-codebase:8001", "tok")
        result = await client.invoke("search_codebase", {"query": "q"})

    assert result == "search result"


@pytest.mark.asyncio
async def test_invoke_raises_mcp_auth_error_on_401() -> None:
    from app.agent.mcp_client import MCPAuthError, MCPClient

    mock_resp = MagicMock()
    mock_resp.status_code = 401
    mock_resp.text = "Unauthorized"

    mock_http = AsyncMock()
    mock_http.post = AsyncMock(return_value=mock_resp)

    with patch("app.agent.mcp_client.httpx.AsyncClient") as mock_cls:
        mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_http)
        mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)
        client = MCPClient("http://mcp-codebase:8001", "bad-token")
        with pytest.raises(MCPAuthError) as exc_info:
            await client.invoke("search_codebase", {"query": "q"})

    assert "401" in str(exc_info.value) or "Unauthorized" in str(exc_info.value)


@pytest.mark.asyncio
async def test_invoke_raises_http_status_error_on_non_401_failure() -> None:
    import httpx
    from app.agent.mcp_client import MCPClient

    mock_resp = MagicMock()
    mock_resp.status_code = 500
    mock_resp.raise_for_status = MagicMock(
        side_effect=httpx.HTTPStatusError("500", request=MagicMock(), response=mock_resp)
    )

    mock_http = AsyncMock()
    mock_http.post = AsyncMock(return_value=mock_resp)

    with patch("app.agent.mcp_client.httpx.AsyncClient") as mock_cls:
        mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_http)
        mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)
        client = MCPClient("http://mcp-codebase:8001", "tok")
        with pytest.raises(httpx.HTTPStatusError):
            await client.invoke("search_codebase", {"query": "q"})
