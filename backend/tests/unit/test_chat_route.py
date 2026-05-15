"""Tests for POST /api/chat SSE streaming endpoint."""
from collections.abc import AsyncGenerator
from unittest.mock import MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.middleware.auth import get_current_user
from app.main import app
from app.models.auth import UserContext


def _stub_user() -> UserContext:
    return UserContext(
        user_id="test-user",
        scopes=["codebase:read", "confluence:read", "jira:read"],
        raw_token="test-token",
    )


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:  # type: ignore[misc]
    app.dependency_overrides[get_current_user] = _stub_user
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.pop(get_current_user, None)


async def _mock_stream(*args: object, **kwargs: object) -> AsyncGenerator[dict, None]:
    """Async generator that yields one token event then stops."""
    chunk = MagicMock()
    chunk.content = "hello"
    yield {"event": "on_chat_model_stream", "data": {"chunk": chunk}}


async def _error_stream(*args: object, **kwargs: object) -> AsyncGenerator[dict, None]:
    """Async generator that raises immediately."""
    raise RuntimeError("agent crashed")
    yield  # makes this function an async generator


async def test_chat_returns_event_stream_content_type(client: AsyncClient) -> None:
    mock_agent = MagicMock()
    mock_agent.astream_events = _mock_stream

    with patch("app.api.routes.chat.build_agent", return_value=(mock_agent, MagicMock())):
        response = await client.post(
            "/api/chat",
            json={"message": "hi", "session_id": "test-123"},
        )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]


async def test_chat_response_contains_done_sentinel(client: AsyncClient) -> None:
    mock_agent = MagicMock()
    mock_agent.astream_events = _mock_stream

    with patch("app.api.routes.chat.build_agent", return_value=(mock_agent, MagicMock())):
        response = await client.post(
            "/api/chat",
            json={"message": "hi", "session_id": "test-123"},
        )
    assert "data: [DONE]" in response.text


async def test_chat_response_contains_token_content(client: AsyncClient) -> None:
    mock_agent = MagicMock()
    mock_agent.astream_events = _mock_stream

    with patch("app.api.routes.chat.build_agent", return_value=(mock_agent, MagicMock())):
        response = await client.post(
            "/api/chat",
            json={"message": "hi", "session_id": "test-123"},
        )
    assert "data: hello" in response.text


async def test_chat_missing_session_id_returns_422(client: AsyncClient) -> None:
    response = await client.post("/api/chat", json={"message": "hi"})
    assert response.status_code == 422


async def test_chat_agent_error_yields_error_then_done(client: AsyncClient) -> None:
    mock_agent = MagicMock()
    mock_agent.astream_events = _error_stream

    with patch("app.api.routes.chat.build_agent", return_value=(mock_agent, MagicMock())):
        response = await client.post(
            "/api/chat",
            json={"message": "hi", "session_id": "err-session"},
        )
    assert "data: [ERROR]" in response.text
    assert "data: [DONE]" in response.text


async def test_chat_returns_cached_response_without_calling_build_agent(
    client: AsyncClient,
) -> None:
    """On cache hit, response comes from Redis; build_agent must NOT be called."""
    from unittest.mock import AsyncMock, patch

    with (
        patch(
            "app.api.routes.chat.response_cache_get",
            new_callable=AsyncMock,
            return_value="Hello from cache",
        ),
        patch("app.api.routes.chat.build_agent") as mock_build,
    ):
        response = await client.post(
            "/api/chat",
            json={"message": "hello", "session_id": "s1"},
        )

    assert response.status_code == 200
    assert "Hello from cache" in response.text
    mock_build.assert_not_called()


async def test_chat_does_not_check_cache_when_no_cache_is_true(
    client: AsyncClient,
) -> None:
    """When no_cache=True, response_cache_get must NOT be called."""
    from unittest.mock import AsyncMock, MagicMock, patch

    async def _empty_stream(
        *_args: object, **_kwargs: object
    ) -> AsyncGenerator[object, None]:
        return
        yield  # type: ignore[misc]

    mock_agent = MagicMock()
    mock_agent.astream_events = _empty_stream

    with (
        patch(
            "app.api.routes.chat.response_cache_get",
            new_callable=AsyncMock,
        ) as mock_get,
        patch(
            "app.api.routes.chat.response_cache_set",
            new_callable=AsyncMock,
        ),
        patch(
            "app.api.routes.chat.build_agent",
            return_value=(mock_agent, MagicMock()),
        ),
    ):
        response = await client.post(
            "/api/chat",
            json={"message": "hello", "session_id": "s1", "no_cache": True},
        )

    assert response.status_code == 200
    mock_get.assert_not_called()
