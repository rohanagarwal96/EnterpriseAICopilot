"""Tests for SPEC-14: Automated Documentation Generation."""
from collections.abc import AsyncGenerator  # noqa: F401

import pytest
from pydantic import ValidationError

# ---------------------------------------------------------------------------
# DocGenerationRequest model tests
# ---------------------------------------------------------------------------

def test_doc_generation_request_raises_without_file_or_source() -> None:
    from app.models.docs import DocGenerationRequest

    with pytest.raises(ValidationError):
        DocGenerationRequest(session_id="s1")


def test_doc_generation_request_valid_with_source_code_only() -> None:
    from app.models.docs import DocGenerationRequest

    req = DocGenerationRequest(source_code="def foo(): pass", session_id="s1")
    assert req.source_code == "def foo(): pass"
    assert req.format == "docstring"


def test_doc_generation_request_valid_with_file_path_only() -> None:
    from app.models.docs import DocGenerationRequest

    req = DocGenerationRequest(file_path="src/foo.py", session_id="s1")
    assert req.file_path == "src/foo.py"
    assert req.symbol is None


# ---------------------------------------------------------------------------
# DOC_GENERATION_PROMPT + build_doc_prompt tests
# ---------------------------------------------------------------------------


def test_doc_generation_prompt_instructs_get_file() -> None:
    from app.agent.prompts import DOC_GENERATION_PROMPT

    assert "get_file" in DOC_GENERATION_PROMPT


def test_build_doc_prompt_includes_file_path_and_symbol() -> None:
    from app.agent.doc_prompt import build_doc_prompt
    from app.models.docs import DocGenerationRequest

    req = DocGenerationRequest(
        file_path="src/paperless/consumer.py",
        symbol="DocumentConsumer",
        session_id="s1",
    )
    result = build_doc_prompt(req)
    assert "src/paperless/consumer.py" in result
    assert "DocumentConsumer" in result


def test_build_doc_prompt_includes_source_code_block() -> None:
    from app.agent.doc_prompt import build_doc_prompt
    from app.models.docs import DocGenerationRequest

    req = DocGenerationRequest(
        source_code="def consume(doc): return doc.process()",
        session_id="s1",
    )
    result = build_doc_prompt(req)
    assert "def consume(doc): return doc.process()" in result
    assert "```" in result


def test_build_doc_prompt_docstring_format_instructs_triple_quotes() -> None:
    from app.agent.doc_prompt import build_doc_prompt
    from app.models.docs import DocGenerationRequest

    req = DocGenerationRequest(
        source_code="def foo(): pass",
        format="docstring",
        session_id="s1",
    )
    result = build_doc_prompt(req)
    assert "triple-quotes" in result.lower() or '"""' in result


def test_build_doc_prompt_markdown_format_instructs_sections() -> None:
    from app.agent.doc_prompt import build_doc_prompt
    from app.models.docs import DocGenerationRequest

    req = DocGenerationRequest(
        source_code="def foo(): pass",
        format="markdown",
        session_id="s1",
    )
    result = build_doc_prompt(req)
    assert "## Parameters" in result


# ---------------------------------------------------------------------------
# Confluence converter tests
# ---------------------------------------------------------------------------

def test_md_to_confluence_converts_heading() -> None:
    from app.utils.md_to_confluence import convert

    result = convert("# Hello World")
    assert "Hello World" in result
    assert "<" in result  # Confluence storage format contains XML/HTML tags


def test_md_to_confluence_returns_empty_string_for_empty_input() -> None:
    from app.utils.md_to_confluence import convert

    result = convert("")
    assert result == ""
