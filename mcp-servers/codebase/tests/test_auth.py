from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from jose import jwt

TEST_SECRET = "test-secret-minimum-32-chars-long!!"
TEST_ALGORITHM = "HS256"


def _make_token(expired: bool = False) -> str:
    payload: dict = {"sub": "test-user", "scopes": ["codebase:read"]}
    if expired:
        payload["exp"] = datetime.now(timezone.utc) - timedelta(hours=1)
    return jwt.encode(payload, TEST_SECRET, algorithm=TEST_ALGORITHM)


@pytest.fixture()
def client():
    mock_settings = MagicMock()
    mock_settings.jwt_secret = TEST_SECRET
    mock_settings.jwt_algorithm = TEST_ALGORITHM

    with (
        patch("config.get_settings", return_value=mock_settings),
        patch("auth.get_settings", return_value=mock_settings),
        patch("tools.get_settings", return_value=mock_settings),
    ):
        import importlib
        import main as main_mod
        importlib.reload(main_mod)
        with TestClient(main_mod.app) as c:
            yield c


def test_valid_token_is_accepted(client: TestClient) -> None:
    resp = client.get("/health", headers={"Authorization": f"Bearer {_make_token()}"})
    assert resp.status_code == 200


def test_missing_auth_header_returns_422(client: TestClient) -> None:
    resp = client.post("/invoke", json={"tool": "search_codebase", "input": {"query": "x"}})
    assert resp.status_code == 422


def test_invalid_token_returns_401(client: TestClient) -> None:
    resp = client.post(
        "/invoke",
        json={"tool": "search_codebase", "input": {"query": "x"}},
        headers={"Authorization": "Bearer not-a-jwt"},
    )
    assert resp.status_code == 401


def test_expired_token_returns_401(client: TestClient) -> None:
    resp = client.post(
        "/invoke",
        json={"tool": "search_codebase", "input": {"query": "x"}},
        headers={"Authorization": f"Bearer {_make_token(expired=True)}"},
    )
    assert resp.status_code == 401


def test_invoke_unknown_tool_returns_400(client: TestClient) -> None:
    resp = client.post(
        "/invoke",
        json={"tool": "nonexistent_tool", "input": {}},
        headers={"Authorization": f"Bearer {_make_token()}"},
    )
    assert resp.status_code == 400
    assert "Unknown tool" in resp.json()["detail"]


def test_invoke_bad_input_returns_400(client: TestClient) -> None:
    # list_directory requires directory_path; passing empty input triggers TypeError → 400
    resp = client.post(
        "/invoke",
        json={"tool": "list_directory", "input": {}},
        headers={"Authorization": f"Bearer {_make_token()}"},
    )
    assert resp.status_code == 400
    assert "Invalid input" in resp.json()["detail"]
