"""Tests for SPEC-21: GET /api/admin/cache-stats endpoint."""
from collections.abc import AsyncGenerator, Generator
from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture(autouse=True)
def reset_stats() -> Generator[None, None, None]:
    """Reset module-level counters before and after each test."""
    import app.cache.response_cache as rc

    rc._hits = 0
    rc._misses = 0
    rc._writes = 0
    yield
    rc._hits = 0
    rc._misses = 0
    rc._writes = 0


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


async def test_cache_stats_returns_hit_miss_counts(client: AsyncClient) -> None:
    """Returns hits, misses, writes, and hit_rate from the response cache module."""
    import app.cache.response_cache as rc

    rc._hits = 4
    rc._misses = 1
    rc._writes = 3

    response = await client.get("/api/admin/cache-stats")

    assert response.status_code == 200
    data = response.json()
    assert data["hits"] == 4
    assert data["misses"] == 1
    assert data["writes"] == 3
    assert abs(data["hit_rate"] - 0.8) < 0.001


async def test_cache_stats_without_auth_returns_401() -> None:
    from app.main import app

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as unauthenticated:
        response = await unauthenticated.get("/api/admin/cache-stats")
    assert response.status_code == 401
