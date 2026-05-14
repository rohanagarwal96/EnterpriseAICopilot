"""Integration-style unit tests for the FastAPI app."""
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def client() -> AsyncClient:  # type: ignore[misc]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def test_health_returns_200_with_correct_body(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "enterprise-ai-copilot"
    assert "version" in body


async def test_ready_returns_200_when_all_checks_pass(client: AsyncClient) -> None:
    with (
        patch("app.api.routes.health.check_qdrant", new_callable=AsyncMock, return_value="ok"),
        patch("app.api.routes.health.check_redis", new_callable=AsyncMock, return_value="ok"),
        patch("app.api.routes.health.check_postgres", new_callable=AsyncMock, return_value="ok"),
    ):
        response = await client.get("/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["checks"]["qdrant"] == "ok"
    assert body["checks"]["redis"] == "ok"
    assert body["checks"]["postgres"] == "ok"


async def test_ready_returns_503_when_dep_is_down(client: AsyncClient) -> None:
    with (
        patch(
            "app.api.routes.health.check_qdrant",
            new_callable=AsyncMock,
            return_value="error: connection refused",
        ),
        patch("app.api.routes.health.check_redis", new_callable=AsyncMock, return_value="ok"),
        patch("app.api.routes.health.check_postgres", new_callable=AsyncMock, return_value="ok"),
    ):
        response = await client.get("/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert "error" in body["checks"]["qdrant"]


async def test_unknown_route_returns_404(client: AsyncClient) -> None:
    response = await client.get("/this-does-not-exist")
    assert response.status_code == 404


async def test_unhandled_exception_returns_500_with_correct_shape() -> None:
    # Starlette's ServerErrorMiddleware re-raises non-HTTP exceptions by default
    # when raise_app_exceptions=True (httpx default).  Set it to False so the
    # response produced by our global exception handler is returned instead.
    from fastapi import FastAPI

    from app.api.middleware.errors import register_error_handlers

    mini = FastAPI()
    register_error_handlers(mini)

    @mini.get("/boom")
    async def raise_error() -> None:
        raise RuntimeError("boom")

    transport = ASGITransport(app=mini, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        response = await c.get("/boom")
    assert response.status_code == 500
    body = response.json()
    assert body["error"] == "internal_server_error"
    assert "unexpected" in body["message"].lower()


async def test_chat_stub_returns_501(client: AsyncClient) -> None:
    response = await client.post("/api/chat", json={})
    assert response.status_code == 501
    assert response.json()["error"] == "not_implemented"


async def test_docs_generate_stub_returns_501(client: AsyncClient) -> None:
    response = await client.post("/api/docs/generate", json={})
    assert response.status_code == 501
    assert response.json()["error"] == "not_implemented"


async def test_query_stub_returns_501(client: AsyncClient) -> None:
    response = await client.post("/api/query", json={})
    assert response.status_code == 501
    assert response.json()["error"] == "not_implemented"
