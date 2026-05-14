"""Integration tests — require real Atlassian credentials. Run with: pytest -m integration"""
import os

import pytest


@pytest.mark.integration
@pytest.mark.skipif(
    not os.environ.get("ATLASSIAN_API_TOKEN"),
    reason="ATLASSIAN_API_TOKEN not set",
)
@pytest.mark.asyncio
async def test_search_jira_returns_results() -> None:
    from tools import search_jira
    result = await search_jira("OCR")
    assert "Error" not in result


@pytest.mark.integration
@pytest.mark.skipif(
    not os.environ.get("ATLASSIAN_API_TOKEN"),
    reason="ATLASSIAN_API_TOKEN not set",
)
@pytest.mark.asyncio
async def test_list_open_issues_returns_results() -> None:
    from tools import list_open_issues
    result = await list_open_issues()
    assert "Error" not in result
