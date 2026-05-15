"""Tests for agent core build_agent factory."""
from unittest.mock import MagicMock, patch


def test_build_agent_returns_tuple_of_agent_and_audit_callback() -> None:
    with (
        patch("app.agent.core.get_llm"),
        patch("app.agent.core.get_tools"),
        patch("app.agent.core.get_memory"),
        patch("app.agent.core.create_react_agent") as mock_create,
    ):
        mock_agent = MagicMock()
        mock_create.return_value = mock_agent

        from app.agent.core import build_agent
        from app.api.middleware.audit import AuditCallbackHandler

        agent, audit_cb = build_agent(
            "session-1", "token-abc", user_scopes=["codebase:read"]
        )

    assert agent is mock_agent
    assert isinstance(audit_cb, AuditCallbackHandler)


def test_build_agent_passes_user_token_and_scopes_to_get_tools() -> None:
    with (
        patch("app.agent.core.get_llm"),
        patch("app.agent.core.get_tools") as mock_tools,
        patch("app.agent.core.get_memory"),
        patch("app.agent.core.create_react_agent"),
    ):
        from app.agent.core import build_agent

        build_agent("session-1", "my-user-token", user_scopes=["codebase:read", "jira:read"])

    mock_tools.assert_called_once_with(
        user_token="my-user-token",
        user_scopes=["codebase:read", "jira:read"],
    )


def test_build_agent_uses_streaming_llm() -> None:
    with (
        patch("app.agent.core.get_llm") as mock_llm,
        patch("app.agent.core.get_tools"),
        patch("app.agent.core.get_memory"),
        patch("app.agent.core.create_react_agent"),
    ):
        from app.agent.core import build_agent

        build_agent("session-1", "token", user_scopes=[])

    mock_llm.assert_called_once_with(streaming=True)
