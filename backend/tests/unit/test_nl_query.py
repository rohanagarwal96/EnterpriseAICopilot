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


# ---------------------------------------------------------------------------
# is_safe_query tests (SPEC-15 hard requirement: DELETE/DROP must be blocked)
# ---------------------------------------------------------------------------

def test_is_safe_query_allows_select() -> None:
    from app.agent.sql_safety import is_safe_query

    assert is_safe_query("SELECT * FROM documents_document") is True


def test_is_safe_query_blocks_delete() -> None:
    from app.agent.sql_safety import is_safe_query

    assert is_safe_query("DELETE FROM documents_document") is False


def test_is_safe_query_blocks_multi_statement_with_drop() -> None:
    from app.agent.sql_safety import is_safe_query

    assert is_safe_query("SELECT 1; DROP TABLE documents_document") is False


def test_is_safe_query_blocks_insert() -> None:
    from app.agent.sql_safety import is_safe_query

    assert is_safe_query("INSERT INTO documents_document VALUES (1)") is False


def test_is_safe_query_blocks_empty_string() -> None:
    from app.agent.sql_safety import is_safe_query

    assert is_safe_query("") is False


# ---------------------------------------------------------------------------
# SafeQuerySQLDataBaseTool tests
# ---------------------------------------------------------------------------

def test_safe_tool_calls_parent_for_select_query() -> None:
    from unittest.mock import MagicMock, patch

    from langchain_community.tools.sql_database.tool import QuerySQLDataBaseTool

    from app.agent.sql_safety import SafeQuerySQLDataBaseTool

    tool = SafeQuerySQLDataBaseTool(db=MagicMock())
    with patch.object(
        QuerySQLDataBaseTool, "_run", return_value="id,title\n1,Doc"
    ) as mock_parent:
        result = tool._run("SELECT id, title FROM documents_document")

    mock_parent.assert_called_once()
    assert result == "id,title\n1,Doc"


def test_safe_tool_blocks_delete_without_calling_parent() -> None:
    from unittest.mock import MagicMock, patch

    from langchain_community.tools.sql_database.tool import QuerySQLDataBaseTool

    from app.agent.sql_safety import SafeQuerySQLDataBaseTool

    tool = SafeQuerySQLDataBaseTool(db=MagicMock())
    with patch.object(QuerySQLDataBaseTool, "_run") as mock_parent:
        result = tool._run("DELETE FROM documents_document")

    mock_parent.assert_not_called()
    assert "ERROR" in result


# ---------------------------------------------------------------------------
# build_agent SQL tool injection tests
# ---------------------------------------------------------------------------

def test_build_agent_query_mode_calls_get_sql_tools() -> None:
    from unittest.mock import patch

    with (
        patch("app.agent.core.get_llm"),
        patch("app.agent.core.get_tools", return_value=[]),
        patch("app.agent.core.get_memory"),
        patch("app.agent.core.create_react_agent"),
        patch("app.agent.core.get_sql_tools", return_value=[]) as mock_sql,
    ):
        from app.agent.core import build_agent

        build_agent("s1", "tok", user_scopes=[], mode="query")

    mock_sql.assert_called_once()


def test_build_agent_default_mode_does_not_call_get_sql_tools() -> None:
    from unittest.mock import patch

    with (
        patch("app.agent.core.get_llm"),
        patch("app.agent.core.get_tools", return_value=[]),
        patch("app.agent.core.get_memory"),
        patch("app.agent.core.create_react_agent"),
        patch("app.agent.core.get_sql_tools") as mock_sql,
    ):
        from app.agent.core import build_agent

        build_agent("s1", "tok", user_scopes=[], mode="default")

    mock_sql.assert_not_called()
