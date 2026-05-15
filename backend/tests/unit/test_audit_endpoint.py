"""Tests for SPEC-19: GET /api/admin/audit-log endpoint."""
from collections.abc import AsyncGenerator, Generator

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture(autouse=True)
def clear_audit_log() -> Generator[None, None, None]:
    """Reset in-memory audit log before and after each test."""
    from app.api.middleware.audit import _audit_log

    _audit_log.clear()
    yield
    _audit_log.clear()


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


async def test_get_audit_log_returns_events_list(client: AsyncClient) -> None:
    from app.api.middleware.audit import AuditEvent, _audit_log

    _audit_log.append(
        AuditEvent(
            timestamp="2026-01-01T00:00:00+00:00",
            session_id="test-session",
            user_id="test-user",
            event_type="llm_call",
        )
    )

    response = await client.get("/api/admin/audit-log")

    assert response.status_code == 200
    data = response.json()
    assert "events" in data
    assert len(data["events"]) == 1
    assert data["events"][0]["event_type"] == "llm_call"
    assert data["events"][0]["session_id"] == "test-session"


async def test_get_audit_log_without_auth_returns_401() -> None:
    from app.main import app

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as unauthenticated:
        response = await unauthenticated.get("/api/admin/audit-log")
    assert response.status_code == 401
