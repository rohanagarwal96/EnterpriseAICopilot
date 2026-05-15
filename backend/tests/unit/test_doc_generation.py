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
