"""Tests for the structured logging middleware."""
import pytest
import structlog
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def client() -> AsyncClient:  # type: ignore[misc]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_request_produces_structured_log_with_required_fields(client: AsyncClient) -> None:
    with structlog.testing.capture_logs() as cap_logs:
        await client.get("/health")
    http_logs = [log for log in cap_logs if log.get("event") == "http_request"]
    assert len(http_logs) >= 1
    log = http_logs[-1]
    assert log["method"] == "GET"
    assert log["path"] == "/health"
    assert "status" in log
    assert "duration_ms" in log


@pytest.mark.asyncio
async def test_log_captures_correct_status_code(client: AsyncClient) -> None:
    with structlog.testing.capture_logs() as cap_logs:
        await client.get("/nonexistent-path-xyz")
    http_logs = [log for log in cap_logs if log.get("event") == "http_request"]
    assert len(http_logs) >= 1
    assert http_logs[-1]["status"] == 404
