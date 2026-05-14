"""Unit tests for GitHub issue pagination."""
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "data-import"))

from github_to_jira import _parse_next_link, fetch_issues


def test_parse_next_link_returns_url() -> None:
    header = '<https://api.github.com/repos/x/y/issues?page=2>; rel="next", <https://api.github.com/repos/x/y/issues?page=5>; rel="last"'
    assert _parse_next_link(header) == "https://api.github.com/repos/x/y/issues?page=2"


def test_parse_next_link_returns_none_when_no_next() -> None:
    header = '<https://api.github.com/repos/x/y/issues?page=5>; rel="last"'
    assert _parse_next_link(header) is None


def test_parse_next_link_returns_none_for_empty_header() -> None:
    assert _parse_next_link("") is None


def test_fetch_issues_single_page() -> None:
    mock_response = MagicMock()
    mock_response.json.return_value = [{"id": 1, "number": 1}, {"id": 2, "number": 2}]
    mock_response.headers = {"X-RateLimit-Remaining": "100", "Link": ""}
    mock_response.raise_for_status = MagicMock()

    with patch("github_to_jira.requests.get", return_value=mock_response):
        issues = fetch_issues(token="tok", repo="x/y")

    assert len(issues) == 2
    assert issues[0]["id"] == 1


def test_fetch_issues_respects_limit() -> None:
    mock_response = MagicMock()
    mock_response.json.return_value = [{"id": i, "number": i} for i in range(10)]
    mock_response.headers = {"X-RateLimit-Remaining": "100", "Link": ""}
    mock_response.raise_for_status = MagicMock()

    with patch("github_to_jira.requests.get", return_value=mock_response):
        issues = fetch_issues(token="tok", repo="x/y", limit=3)

    assert len(issues) == 3


def test_fetch_issues_follows_next_link() -> None:
    page1 = MagicMock()
    page1.json.return_value = [{"id": 1, "number": 1}]
    page1.headers = {
        "X-RateLimit-Remaining": "100",
        "Link": '<https://api.github.com/page2>; rel="next"',
    }
    page1.raise_for_status = MagicMock()

    page2 = MagicMock()
    page2.json.return_value = [{"id": 2, "number": 2}]
    page2.headers = {"X-RateLimit-Remaining": "100", "Link": ""}
    page2.raise_for_status = MagicMock()

    with patch("github_to_jira.requests.get", side_effect=[page1, page2]):
        issues = fetch_issues(token="tok", repo="x/y")

    assert len(issues) == 2
    assert issues[1]["id"] == 2


def test_fetch_issues_sleeps_on_rate_limit() -> None:
    import time as time_module

    mock_response = MagicMock()
    mock_response.json.return_value = [{"id": 1, "number": 1}]
    mock_response.headers = {
        "X-RateLimit-Remaining": "5",  # below threshold of 10
        "X-RateLimit-Reset": str(int(time_module.time()) + 30),  # 30 seconds from now
        "Link": "",
    }
    mock_response.raise_for_status = MagicMock()

    with patch("github_to_jira.requests.get", return_value=mock_response):
        with patch("github_to_jira.time.sleep") as mock_sleep:
            issues = fetch_issues(token="tok", repo="x/y")

    mock_sleep.assert_called_once()
    sleep_arg = mock_sleep.call_args[0][0]
    assert sleep_arg > 0, "Should sleep a positive duration when rate limited"
    assert len(issues) == 1
