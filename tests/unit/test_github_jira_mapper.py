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
