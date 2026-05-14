from unittest.mock import AsyncMock, MagicMock, patch

import pytest


def _search_response() -> dict:
    return {
        "results": [
            {
                "id": "123",
                "title": "Installation Guide",
                "url": "https://test.atlassian.net/wiki/spaces/SCRUM/pages/123",
                "_excerpt": "Paperless-ngx can be installed using Docker...",
            }
        ]
    }


def _page_response() -> dict:
    return {
        "title": "Installation Guide",
        "body": {"storage": {"value": "<p>Install with <b>Docker</b>.</p>"}},
    }


def _space_content_response() -> dict:
    return {
        "page": {
            "results": [
                {"id": "1", "title": "Getting Started"},
                {"id": "2", "title": "Configuration"},
            ]
        }
    }


@pytest.fixture()
def mock_settings():
    s = MagicMock()
    s.atlassian_domain = "test.atlassian.net"
    s.atlassian_email = "user@example.com"
    s.atlassian_api_token = "tok"
    s.confluence_space_key = "SCRUM"
    return s


@pytest.mark.asyncio
async def test_search_confluence_formats_results(mock_settings: MagicMock) -> None:
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.json.return_value = _search_response()
    mock_resp.raise_for_status = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_resp)

    with (
        patch("tools.get_settings", return_value=mock_settings),
        patch("tools.get_confluence_client", return_value=mock_client),
    ):
        from tools import search_confluence
        result = await search_confluence("installation")

    assert "[1] Installation Guide" in result
    assert "id: 123" in result


@pytest.mark.asyncio
async def test_get_page_strips_html(mock_settings: MagicMock) -> None:
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.json.return_value = _page_response()
    mock_resp.raise_for_status = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_resp)

    with (
        patch("tools.get_settings", return_value=mock_settings),
        patch("tools.get_confluence_client", return_value=mock_client),
    ):
        from tools import get_page
        result = await get_page("123")

    assert "<p>" not in result
    assert "<b>" not in result
    assert "Install with" in result
    assert "Docker" in result


@pytest.mark.asyncio
async def test_list_space_pages_returns_numbered_list(mock_settings: MagicMock) -> None:
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.json.return_value = _space_content_response()
    mock_resp.raise_for_status = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_resp)

    with (
        patch("tools.get_settings", return_value=mock_settings),
        patch("tools.get_confluence_client", return_value=mock_client),
    ):
        from tools import list_space_pages
        result = await list_space_pages()

    assert "Getting Started" in result
    assert "Configuration" in result


@pytest.mark.asyncio
async def test_search_confluence_returns_error_on_http_failure(mock_settings: MagicMock) -> None:
    import httpx

    mock_client = AsyncMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(side_effect=httpx.RequestError("connection refused", request=MagicMock()))

    with (
        patch("tools.get_settings", return_value=mock_settings),
        patch("tools.get_confluence_client", return_value=mock_client),
    ):
        from tools import search_confluence
        result = await search_confluence("anything")

    assert "Error" in result


@pytest.mark.asyncio
async def test_get_page_by_title_returns_content(mock_settings: MagicMock) -> None:
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "results": [
            {
                "title": "Installation Guide",
                "body": {"storage": {"value": "<p>Install with Docker.</p>"}},
            }
        ]
    }
    mock_resp.raise_for_status = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_resp)

    with (
        patch("tools.get_settings", return_value=mock_settings),
        patch("tools.get_confluence_client", return_value=mock_client),
    ):
        from tools import get_page_by_title
        result = await get_page_by_title("Installation Guide")

    assert "# Installation Guide" in result
    assert "Install with Docker" in result


@pytest.mark.asyncio
async def test_get_page_by_title_returns_not_found(mock_settings: MagicMock) -> None:
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"results": []}
    mock_resp.raise_for_status = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_resp)

    with (
        patch("tools.get_settings", return_value=mock_settings),
        patch("tools.get_confluence_client", return_value=mock_client),
    ):
        from tools import get_page_by_title
        result = await get_page_by_title("Nonexistent Page")

    assert "not found" in result.lower()
