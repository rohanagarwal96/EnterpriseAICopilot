"""Tests for CopilotKitAuthMiddleware."""
import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from jose import jwt

from app.api.middleware.copilotkit_auth import CopilotKitAuthMiddleware


def make_test_app() -> FastAPI:
    """Minimal FastAPI app with the middleware and a stub /api/copilotkit route."""
    app = FastAPI()
    app.add_middleware(CopilotKitAuthMiddleware)

    @app.post("/api/copilotkit/info")
    async def stub_copilotkit() -> JSONResponse:
        return JSONResponse({"ok": True})

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


def make_valid_token() -> str:
    """Generate a valid test JWT using the same secret as the app."""
    from app.config import get_settings

    s = get_settings()
    return jwt.encode(
        {"sub": "test-user", "scopes": ["codebase:read"]},
        s.jwt_secret,
        algorithm=s.jwt_algorithm,
    )


@pytest.fixture()
def client() -> TestClient:
    """TestClient wrapping a minimal app with CopilotKitAuthMiddleware."""
    return TestClient(make_test_app())


def test_missing_auth_header_returns_401(client: TestClient) -> None:
    """Requests to /api/copilotkit/* without an Authorization header get 401."""
    response = client.post("/api/copilotkit/info")
    assert response.status_code == 401
    assert response.json()["error"] == "missing_token"


def test_non_bearer_auth_returns_401(client: TestClient) -> None:
    """Requests with a non-Bearer scheme (e.g. Basic) get 401."""
    response = client.post(
        "/api/copilotkit/info",
        headers={"Authorization": "Basic abc"},
    )
    assert response.status_code == 401
    assert response.json()["error"] == "missing_token"


def test_invalid_jwt_returns_401(client: TestClient) -> None:
    """Requests with a malformed or unsigned JWT get 401."""
    response = client.post(
        "/api/copilotkit/info",
        headers={"Authorization": "Bearer not.a.valid.jwt"},
    )
    assert response.status_code == 401
    assert response.json()["error"] == "invalid_token"


def test_non_copilotkit_path_passes_through(client: TestClient) -> None:
    """Middleware must not intercept non-copilotkit paths — no auth header needed."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_valid_jwt_passes_through(client: TestClient) -> None:
    """A valid JWT on /api/copilotkit/* lets the request reach the route handler."""
    token = make_valid_token()
    response = client.post(
        "/api/copilotkit/info",
        headers={"Authorization": f"Bearer {token}"},
    )
    # Middleware allows request through; stub route returns 200 {"ok": True}
    assert response.status_code == 200
    assert response.json() == {"ok": True}
