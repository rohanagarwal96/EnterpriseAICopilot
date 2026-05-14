"""Unit tests for the Markdown -> Confluence storage format converter."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "data-import"))

from md_to_confluence import convert


def test_heading_produces_h1() -> None:
    result = convert("# My Title\n")
    assert "<h1>" in result
    assert "My Title" in result


def test_plain_paragraph_produces_p_tag() -> None:
    result = convert("Hello world\n")
    assert "<p>" in result
    assert "Hello world" in result


def test_fenced_code_block_produces_confluence_macro() -> None:
    result = convert("```python\nprint('hi')\n```\n")
    assert "ac:structured-macro" in result
    assert 'ac:name="code"' in result
