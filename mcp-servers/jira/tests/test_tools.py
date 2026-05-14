import pytest


def test_adf_plain_text_node() -> None:
    from adf_parser import adf_to_text
    node = {"type": "text", "text": "hello world"}
    assert adf_to_text(node) == "hello world"


def test_adf_paragraph_with_text() -> None:
    from adf_parser import adf_to_text
    node = {
        "type": "paragraph",
        "content": [
            {"type": "text", "text": "First"},
            {"type": "text", "text": " sentence."},
        ],
    }
    result = adf_to_text(node)
    assert "First" in result
    assert "sentence." in result


def test_adf_nested_list() -> None:
    from adf_parser import adf_to_text
    node = {
        "type": "bulletList",
        "content": [
            {"type": "listItem", "content": [{"type": "text", "text": "item one"}]},
            {"type": "listItem", "content": [{"type": "text", "text": "item two"}]},
        ],
    }
    result = adf_to_text(node)
    assert "item one" in result
    assert "item two" in result


def test_adf_unknown_type_returns_empty_string() -> None:
    from adf_parser import adf_to_text
    node = {"type": "someUnknownNode"}
    assert adf_to_text(node) == ""


def test_adf_empty_node() -> None:
    from adf_parser import adf_to_text
    assert adf_to_text({}) == ""


from unittest.mock import AsyncMock, MagicMock, patch


def _issue_api_response() -> dict:
    return {
        "key": "SCRUM-42",
        "fields": {
            "summary": "Fix OCR language detection",
            "status": {"name": "Open"},
            "labels": ["backend", "bug"],
            "created": "2024-03-15T10:00:00.000Z",
            "updated": "2024-03-16T10:00:00.000Z",
            "description": {
                "type": "doc",
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": "OCR fails for non-Latin."}],
                    }
                ],
            },
        },
    }


def _search_api_response() -> dict:
    return {
        "issues": [
            {
                "key": "SCRUM-42",
                "fields": {
                    "summary": "Fix OCR language detection",
                    "status": {"name": "Open"},
                    "labels": ["backend"],
                    "created": "2024-03-15T10:00:00.000Z",
                    "description": None,
                },
            }
        ]
    }


@pytest.fixture()
def mock_settings() -> MagicMock:
    s = MagicMock()
    s.atlassian_domain = "test.atlassian.net"
    s.atlassian_email = "user@example.com"
    s.atlassian_api_token = "tok"
    s.jira_project_key = "SCRUM"
    return s


@pytest.mark.asyncio
async def test_get_issue_formats_full_detail(mock_settings: MagicMock) -> None:
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.json.return_value = _issue_api_response()
    mock_resp.raise_for_status = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_resp)

    with (
        patch("tools.get_settings", return_value=mock_settings),
        patch("tools.get_jira_client", return_value=mock_client),
    ):
        from tools import get_issue
        result = await get_issue("SCRUM-42")

    assert "SCRUM-42" in result
    assert "Fix OCR language detection" in result
    assert "Open" in result
    assert "OCR fails for non-Latin" in result


@pytest.mark.asyncio
async def test_search_jira_formats_results(mock_settings: MagicMock) -> None:
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.json.return_value = _search_api_response()
    mock_resp.raise_for_status = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_resp)

    with (
        patch("tools.get_settings", return_value=mock_settings),
        patch("tools.get_jira_client", return_value=mock_client),
    ):
        from tools import search_jira
        result = await search_jira("OCR")

    assert "SCRUM-42" in result
    assert "Fix OCR" in result


@pytest.mark.asyncio
async def test_get_recent_issues_uses_correct_jql(mock_settings: MagicMock) -> None:
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"issues": []}
    mock_resp.raise_for_status = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_resp)

    with (
        patch("tools.get_settings", return_value=mock_settings),
        patch("tools.get_jira_client", return_value=mock_client),
    ):
        from tools import get_recent_issues
        await get_recent_issues(14)

    call_kwargs = mock_client.get.call_args
    jql = call_kwargs.kwargs.get("params", {}).get("jql", "")
    assert "-14d" in jql


@pytest.mark.asyncio
async def test_list_open_issues_with_label_adds_label_clause(mock_settings: MagicMock) -> None:
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"issues": []}
    mock_resp.raise_for_status = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_resp)

    with (
        patch("tools.get_settings", return_value=mock_settings),
        patch("tools.get_jira_client", return_value=mock_client),
    ):
        from tools import list_open_issues
        await list_open_issues("backend")

    call_kwargs = mock_client.get.call_args
    jql = call_kwargs.kwargs.get("params", {}).get("jql", "")
    assert 'labels="backend"' in jql
