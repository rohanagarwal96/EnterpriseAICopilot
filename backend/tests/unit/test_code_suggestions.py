"""Tests for SPEC-13: Context-Aware Code Suggestions."""

from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient  # noqa: F401

# ---------------------------------------------------------------------------
# FileContext + ChatRequest model tests
# ---------------------------------------------------------------------------

def test_file_context_truncates_content_at_2000_chars() -> None:
    from app.models.chat import FileContext

    ctx = FileContext(current_file_content="x" * 3000)
    assert len(ctx.current_file_content) == 2000


def test_file_context_preserves_content_under_limit() -> None:
    from app.models.chat import FileContext

    ctx = FileContext(current_file_content="short content")
    assert ctx.current_file_content == "short content"


def test_chat_request_accepts_mode_code() -> None:
    from app.models.chat import ChatRequest

    req = ChatRequest(message="hi", session_id="s1", mode="code")
    assert req.mode == "code"


def test_chat_request_mode_defaults_to_default() -> None:
    from app.models.chat import ChatRequest

    req = ChatRequest(message="hi", session_id="s1")
    assert req.mode == "default"


def test_chat_request_accepts_file_context() -> None:
    from app.models.chat import ChatRequest, FileContext

    ctx = FileContext(current_file_path="src/paperless/consumer.py", cursor_line=42)
    req = ChatRequest(message="hi", session_id="s1", context=ctx)
    assert req.context is not None
    assert req.context.current_file_path == "src/paperless/consumer.py"
    assert req.context.cursor_line == 42


# ---------------------------------------------------------------------------
# Prompt constants tests
# ---------------------------------------------------------------------------

def test_default_prompt_exists_and_is_non_empty() -> None:
    from app.agent.prompts import DEFAULT_PROMPT

    assert isinstance(DEFAULT_PROMPT, str)
    assert len(DEFAULT_PROMPT) > 20


def test_code_suggestion_prompt_instructs_search_codebase() -> None:
    from app.agent.prompts import CODE_SUGGESTION_PROMPT

    assert "search_codebase" in CODE_SUGGESTION_PROMPT


def test_code_suggestion_prompt_instructs_citing_file_paths() -> None:
    from app.agent.prompts import CODE_SUGGESTION_PROMPT

    assert "file_path" in CODE_SUGGESTION_PROMPT or "file path" in CODE_SUGGESTION_PROMPT.lower()


# ---------------------------------------------------------------------------
# build_agent mode routing tests
# ---------------------------------------------------------------------------


def test_build_agent_code_mode_uses_code_suggestion_prompt() -> None:
    from unittest.mock import patch

    with (
        patch("app.agent.core.get_llm"),
        patch("app.agent.core.get_tools"),
        patch("app.agent.core.get_memory"),
        patch("app.agent.core.create_react_agent") as mock_create,
    ):
        from app.agent.core import build_agent
        from app.agent.prompts import CODE_SUGGESTION_PROMPT

        build_agent("s1", "tok", user_scopes=[], mode="code")

    _, kwargs = mock_create.call_args
    assert kwargs["prompt"] == CODE_SUGGESTION_PROMPT


def test_build_agent_default_mode_uses_default_prompt() -> None:
    from unittest.mock import patch

    with (
        patch("app.agent.core.get_llm"),
        patch("app.agent.core.get_tools"),
        patch("app.agent.core.get_memory"),
        patch("app.agent.core.create_react_agent") as mock_create,
    ):
        from app.agent.core import build_agent
        from app.agent.prompts import DEFAULT_PROMPT

        build_agent("s1", "tok", user_scopes=[], mode="default")

    _, kwargs = mock_create.call_args
    assert kwargs["prompt"] == DEFAULT_PROMPT


def test_build_agent_unknown_mode_falls_back_to_default_prompt() -> None:
    from unittest.mock import patch

    with (
        patch("app.agent.core.get_llm"),
        patch("app.agent.core.get_tools"),
        patch("app.agent.core.get_memory"),
        patch("app.agent.core.create_react_agent") as mock_create,
    ):
        from app.agent.core import build_agent
        from app.agent.prompts import DEFAULT_PROMPT

        build_agent("s1", "tok", user_scopes=[], mode="not_a_real_mode")

    _, kwargs = mock_create.call_args
    assert kwargs["prompt"] == DEFAULT_PROMPT


# ---------------------------------------------------------------------------
# Chat route: context injection + retrieval steering tests
# ---------------------------------------------------------------------------


def _stub_user() -> object:
    from app.models.auth import UserContext

    return UserContext(
        user_id="test-user",
        scopes=["codebase:read", "confluence:read", "jira:read"],
        raw_token="test-token",
    )


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:  # type: ignore[misc]
    from app.api.middleware.auth import get_current_user
    from app.main import app

    app.dependency_overrides[get_current_user] = _stub_user
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.pop(get_current_user, None)


async def _token_stream(*args: object, **kwargs: object) -> AsyncGenerator[dict, None]:
    """Async generator that yields one token event."""
    from unittest.mock import MagicMock

    chunk = MagicMock()
    chunk.content = "hello"
    yield {"event": "on_chat_model_stream", "data": {"chunk": chunk}}


async def test_chat_route_prepends_file_path_and_cursor_to_message(
    client: AsyncClient,
) -> None:
    from unittest.mock import MagicMock, patch

    captured_content: list[str] = []

    async def capturing_stream(*args: object, **kwargs: object) -> AsyncGenerator[dict, None]:
        input_dict = args[0]  # type: ignore[index]
        for msg in input_dict["messages"]:  # type: ignore[attr-defined]
            captured_content.append(msg.content)  # type: ignore[attr-defined]
        return
        yield  # pragma: no cover

    mock_agent = MagicMock()
    mock_agent.astream_events = capturing_stream

    with patch("app.api.routes.chat.build_agent", return_value=(mock_agent, MagicMock())):
        await client.post(
            "/api/chat",
            json={
                "message": "what does this do?",
                "session_id": "s1",
                "mode": "code",
                "context": {
                    "current_file_path": "src/paperless/consumer.py",
                    "cursor_line": 15,
                    "current_file_content": "",
                },
            },
        )

    assert len(captured_content) == 1
    assert "[Current file: src/paperless/consumer.py, line 15]" in captured_content[0]
    assert "what does this do?" in captured_content[0]


async def test_chat_route_includes_file_content_as_fenced_block(
    client: AsyncClient,
) -> None:
    from unittest.mock import AsyncMock, MagicMock, patch

    captured_content: list[str] = []

    async def capturing_stream(*args: object, **kwargs: object) -> AsyncGenerator[dict, None]:
        input_dict = args[0]  # type: ignore[index]
        for msg in input_dict["messages"]:  # type: ignore[attr-defined]
            captured_content.append(msg.content)  # type: ignore[attr-defined]
        return
        yield  # pragma: no cover

    mock_agent = MagicMock()
    mock_agent.astream_events = capturing_stream

    with (
        patch("app.api.routes.chat.build_agent", return_value=(mock_agent, MagicMock())),
        patch("app.api.routes.chat.retrieve", new_callable=AsyncMock) as mock_retrieve,
    ):
        mock_retrieve.return_value = []
        await client.post(
            "/api/chat",
            json={
                "message": "explain this",
                "session_id": "s2",
                "mode": "code",
                "context": {
                    "current_file_path": "src/foo.py",
                    "cursor_line": 5,
                    "current_file_content": "def consume(): pass",
                },
            },
        )

    assert len(captured_content) == 1
    assert "def consume(): pass" in captured_content[0]
    assert "```" in captured_content[0]


async def test_chat_route_leaves_message_unchanged_without_file_path(
    client: AsyncClient,
) -> None:
    from unittest.mock import MagicMock, patch

    captured_content: list[str] = []

    async def capturing_stream(*args: object, **kwargs: object) -> AsyncGenerator[dict, None]:
        input_dict = args[0]  # type: ignore[index]
        for msg in input_dict["messages"]:  # type: ignore[attr-defined]
            captured_content.append(msg.content)  # type: ignore[attr-defined]
        return
        yield  # pragma: no cover

    mock_agent = MagicMock()
    mock_agent.astream_events = capturing_stream

    with patch("app.api.routes.chat.build_agent", return_value=(mock_agent, MagicMock())):
        await client.post(
            "/api/chat",
            json={"message": "original message", "session_id": "s3"},
        )

    assert len(captured_content) == 1
    assert captured_content[0] == "original message"


async def test_chat_route_calls_retrieve_in_code_mode_with_file_content(
    client: AsyncClient,
) -> None:
    from unittest.mock import AsyncMock, MagicMock, patch

    mock_agent = MagicMock()
    mock_agent.astream_events = _token_stream

    with (
        patch("app.api.routes.chat.build_agent", return_value=(mock_agent, MagicMock())),
        patch("app.api.routes.chat.retrieve", new_callable=AsyncMock) as mock_retrieve,
    ):
        mock_retrieve.return_value = []
        await client.post(
            "/api/chat",
            json={
                "message": "how does OCR work?",
                "session_id": "s4",
                "mode": "code",
                "context": {
                    "current_file_path": "src/foo.py",
                    "cursor_line": 5,
                    "current_file_content": "def ocr_process(): pass",
                },
            },
        )

    mock_retrieve.assert_called_once()
    query_arg = mock_retrieve.call_args[0][0]
    assert "how does OCR work?" in query_arg
    assert "def ocr_process(): pass" in query_arg


async def test_chat_route_does_not_call_retrieve_without_file_content(
    client: AsyncClient,
) -> None:
    from unittest.mock import AsyncMock, MagicMock, patch

    mock_agent = MagicMock()
    mock_agent.astream_events = _token_stream

    with (
        patch("app.api.routes.chat.build_agent", return_value=(mock_agent, MagicMock())),
        patch("app.api.routes.chat.retrieve", new_callable=AsyncMock) as mock_retrieve,
    ):
        await client.post(
            "/api/chat",
            json={"message": "hi", "session_id": "s5", "mode": "code"},
        )

    mock_retrieve.assert_not_called()


async def test_chat_route_request_succeeds_when_retrieve_raises(
    client: AsyncClient,
) -> None:
    """Pre-warm failure must not crash the request."""
    from unittest.mock import AsyncMock, MagicMock, patch

    mock_agent = MagicMock()
    mock_agent.astream_events = _token_stream

    with (
        patch("app.api.routes.chat.build_agent", return_value=(mock_agent, MagicMock())),
        patch(
            "app.api.routes.chat.retrieve",
            new_callable=AsyncMock,
            side_effect=RuntimeError("qdrant down"),
        ),
    ):
        response = await client.post(
            "/api/chat",
            json={
                "message": "how does OCR work?",
                "session_id": "s6",
                "mode": "code",
                "context": {
                    "current_file_path": "src/foo.py",
                    "cursor_line": 5,
                    "current_file_content": "def ocr_process(): pass",
                },
            },
        )

    assert response.status_code == 200
    assert "data: [DONE]" in response.text
