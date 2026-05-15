"""Tests for SPEC-20: GET /api/admin/index-status endpoint."""
import json
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    from app.api.middleware.auth import get_current_user
    from app.main import app
    from app.models.auth import UserContext

    async def _stub_user() -> UserContext:
        return UserContext(
            user_id="test-user",
            scopes=["codebase:read"],
            raw_token="test-token",
        )

    app.dependency_overrides[get_current_user] = _stub_user
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.pop(get_current_user, None)


async def test_index_status_returns_ok_with_run_data(client: AsyncClient) -> None:
    """Returns status=ok and run metadata when Redis key exists."""
    status_data = {
        "timestamp": "2026-05-15T00:00:00+00:00",
        "new": 5,
        "skipped": 20,
        "deleted": 0,
        "error": None,
    }

    with patch("app.api.routes.admin.get_cache_redis") as mock_factory:
        mock_redis = AsyncMock()
        mock_redis.get.return_value = json.dumps(status_data).encode()
        mock_factory.return_value = mock_redis

        response = await client.get("/api/admin/index-status")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["new"] == 5
    assert data["skipped"] == 20
    assert data["timestamp"] == "2026-05-15T00:00:00+00:00"


async def test_index_status_returns_never_run_when_no_key(client: AsyncClient) -> None:
    """Returns status=never_run when Redis key does not exist."""
    with patch("app.api.routes.admin.get_cache_redis") as mock_factory:
        mock_redis = AsyncMock()
        mock_redis.get.return_value = None
        mock_factory.return_value = mock_redis

        response = await client.get("/api/admin/index-status")

    assert response.status_code == 200
    assert response.json() == {"status": "never_run"}
