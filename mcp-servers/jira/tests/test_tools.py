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
