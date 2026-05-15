"""Tests for SPEC-15: Natural Language Database Querying."""
from collections.abc import AsyncGenerator  # noqa: F401

import pytest  # noqa: F401
from httpx import ASGITransport, AsyncClient  # noqa: F401

# ---------------------------------------------------------------------------
# QueryRequest model tests
# ---------------------------------------------------------------------------

def test_query_request_requires_question_and_session_id() -> None:
    from app.models.query import QueryRequest

    req = QueryRequest(question="how many documents?", session_id="s1")
    assert req.question == "how many documents?"
    assert req.session_id == "s1"


# ---------------------------------------------------------------------------
# NL_QUERY_PROMPT tests
# ---------------------------------------------------------------------------

def test_nl_query_prompt_instructs_select_only() -> None:
    from app.agent.prompts import NL_QUERY_PROMPT

    assert "SELECT" in NL_QUERY_PROMPT
    assert NL_QUERY_PROMPT != ""


def test_nl_query_prompt_is_not_default_prompt() -> None:
    from app.agent.prompts import DEFAULT_PROMPT, NL_QUERY_PROMPT

    assert NL_QUERY_PROMPT != DEFAULT_PROMPT
