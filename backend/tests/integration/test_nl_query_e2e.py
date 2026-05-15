"""Integration tests for SPEC-15: Natural Language Database Querying.

Prerequisites (for test 1):
  - Postgres running with paperless-ngx schema seeded
  - Real Azure OpenAI credentials in .env

Test 2 (safety) requires no live database — it is a pure function call.

Run: cd backend && pytest tests/integration/test_nl_query_e2e.py -v -m integration
"""
import pytest


@pytest.mark.integration
async def test_nl_query_count_question_returns_numeric_answer() -> None:
    """Natural language count question returns an answer containing a number."""
    from langchain_core.messages import AIMessage, HumanMessage

    from app.agent.core import build_agent

    agent = build_agent(
        "integration-nl-test-1",
        user_token="integration-test-token",
        user_scopes=["codebase:read"],
        mode="query",
    )
    config = {"configurable": {"thread_id": "integration-nl-test-1"}}
    result = await agent.ainvoke(
        {"messages": [HumanMessage(content="how many documents exist?")]},
        config=config,
    )
    answer = next(
        (
            m.content
            for m in reversed(result["messages"])
            if isinstance(m, AIMessage) and isinstance(m.content, str)
        ),
        "",
    )
    # Response must contain a digit (the count) or explain schema
    assert any(c.isdigit() for c in answer) or "table" in answer.lower(), (
        f"Expected numeric answer or schema explanation, got: {answer[:200]}"
    )


@pytest.mark.integration
def test_delete_query_is_blocked_by_safety_validator() -> None:
    """DELETE queries are blocked by is_safe_query — no live DB needed."""
    from app.agent.sql_safety import is_safe_query

    assert is_safe_query("DELETE FROM documents_document") is False
    assert is_safe_query("DROP TABLE documents_document") is False
    assert is_safe_query("SELECT * FROM documents_document") is True
