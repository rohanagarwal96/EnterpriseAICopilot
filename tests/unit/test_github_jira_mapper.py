"""Unit tests for github_to_jira field mapping and ADF conversion."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "data-import"))

from adf_converter import markdown_to_adf


def test_adf_wraps_single_paragraph() -> None:
    result = markdown_to_adf("Hello world")
    assert result["type"] == "doc"
    assert result["version"] == 1
    assert len(result["content"]) == 1
    assert result["content"][0]["type"] == "paragraph"
    assert result["content"][0]["content"][0]["text"] == "Hello world"


def test_adf_splits_on_double_newline() -> None:
    result = markdown_to_adf("First paragraph\n\nSecond paragraph")
    assert len(result["content"]) == 2
    assert result["content"][0]["content"][0]["text"] == "First paragraph"
    assert result["content"][1]["content"][0]["text"] == "Second paragraph"


def test_adf_empty_string_returns_empty_doc() -> None:
    result = markdown_to_adf("")
    assert result == {"type": "doc", "version": 1, "content": []}


def test_adf_none_returns_empty_doc() -> None:
    result = markdown_to_adf(None)  # type: ignore[arg-type]
    assert result == {"type": "doc", "version": 1, "content": []}


def test_adf_ignores_blank_only_paragraphs() -> None:
    result = markdown_to_adf("First\n\n   \n\nSecond")
    texts = [p["content"][0]["text"] for p in result["content"]]
    assert texts == ["First", "Second"]


from github_to_jira import build_jira_payload, filter_new_issues


_SAMPLE_ISSUE = {
    "id": 99001,
    "number": 1234,
    "title": "Fix unicode import failure",
    "body": "When files contain emoji the importer crashes.\n\nSee logs for details.",
    "html_url": "https://github.com/paperless-ngx/paperless-ngx/issues/1234",
    "labels": [{"name": "bug"}, {"name": "help wanted"}],
}


def test_build_payload_summary_equals_title() -> None:
    payload = build_jira_payload(_SAMPLE_ISSUE, project_key="SCRUM")
    assert payload["fields"]["summary"] == "Fix unicode import failure"


def test_build_payload_issuetype_is_task() -> None:
    payload = build_jira_payload(_SAMPLE_ISSUE, project_key="SCRUM")
    assert payload["fields"]["issuetype"] == {"name": "Task"}


def test_build_payload_labels_copied() -> None:
    payload = build_jira_payload(_SAMPLE_ISSUE, project_key="SCRUM")
    assert payload["fields"]["labels"] == ["bug", "help wanted"]


def test_build_payload_description_contains_footer() -> None:
    payload = build_jira_payload(_SAMPLE_ISSUE, project_key="SCRUM")
    content = payload["fields"]["description"]["content"]
    texts = [p["content"][0]["text"] for p in content]
    assert any("GitHub #1234" in t for t in texts)
    assert any("https://github.com/paperless-ngx/paperless-ngx/issues/1234" in t for t in texts)


def test_build_payload_description_includes_body() -> None:
    payload = build_jira_payload(_SAMPLE_ISSUE, project_key="SCRUM")
    content = payload["fields"]["description"]["content"]
    texts = [p["content"][0]["text"] for p in content]
    assert any("When files contain emoji" in t for t in texts)


def test_filter_new_issues_skips_known_ids() -> None:
    issues = [{"id": 99001}, {"id": 99002}, {"id": 99003}]
    known = {99001, 99002}
    result = filter_new_issues(issues, known)
    assert len(result) == 1
    assert result[0]["id"] == 99003


def test_filter_new_issues_returns_all_when_none_known() -> None:
    issues = [{"id": 1}, {"id": 2}]
    result = filter_new_issues(issues, set())
    assert len(result) == 2
