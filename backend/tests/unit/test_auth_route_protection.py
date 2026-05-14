"""Tests confirming which routes require auth and which are public."""
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from jose import jwt

from app.main import app

JWT_SECRET = "test-secret-minimum-32-chars-long!!"
JWT_ALGORITHM = "HS256"


def _make_valid_token() -> str:
    payload = {
        "sub": "test-user",
        "scopes": ["codebase:read"],
        "exp": int((datetime.now(UTC) + timedelta(hours=1)).timestamp()),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


@pytest.fixture()
def mock_auth_settings() -> MagicMock:
    s = MagicMock()
    s.jwt_secret = JWT_SECRET
    s.jwt_algorithm = JWT_ALGORITHM
    with patch("app.api.middleware.auth.get_settings", return_value=s):
        yield  # type: ignore[misc]


@pytest.mark.asyncio
async def test_chat_without_token_returns_401(mock_auth_settings: None) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/chat",
            json={"message": "hi", "session_id": "s1"},
        )
    assert response.status_code == 401
    assert response.json()["detail"]["error"] == "missing_token"


@pytest.mark.asyncio
async def test_health_without_token_returns_200() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/health")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_ready_without_token_returns_200_or_503() -> None:
    with (
        patch("app.api.routes.health.check_qdrant", return_value="ok"),
        patch("app.api.routes.health.check_redis", return_value="ok"),
        patch("app.api.routes.health.check_postgres", return_value="ok"),
    ):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/ready")
    assert response.status_code == 200  # all checks mocked to ok
