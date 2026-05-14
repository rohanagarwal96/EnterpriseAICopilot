"""Integration tests — require real Atlassian credentials. Run with: pytest -m integration"""
import os

import pytest


@pytest.mark.integration
@pytest.mark.skipif(
    not os.environ.get("ATLASSIAN_API_TOKEN"),
    reason="ATLASSIAN_API_TOKEN not set",
)
@pytest.mark.asyncio
async def test_search_confluence_returns_results() -> None:
    from tools import search_confluence
    result = await search_confluence("installation")
    assert "Error" not in result
    assert len(result) > 10


@pytest.mark.integration
@pytest.mark.skipif(
    not os.environ.get("ATLASSIAN_API_TOKEN"),
    reason="ATLASSIAN_API_TOKEN not set",
)
@pytest.mark.asyncio
async def test_list_space_pages_returns_non_empty() -> None:
    from tools import list_space_pages
    result = await list_space_pages()
    assert "Error" not in result
    assert len(result) > 0
