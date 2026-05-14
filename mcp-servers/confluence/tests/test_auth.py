from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from jose import jwt

TEST_SECRET = "test-secret-minimum-32-chars-long!!"
TEST_ALGORITHM = "HS256"


def _make_token(expired: bool = False) -> str:
    payload: dict = {"sub": "test-user"}
    if expired:
        payload["exp"] = datetime.now(timezone.utc) - timedelta(hours=1)
    return jwt.encode(payload, TEST_SECRET, algorithm=TEST_ALGORITHM)


@pytest.fixture()
def client():
    mock_settings = MagicMock()
    mock_settings.jwt_secret = TEST_SECRET
    mock_settings.jwt_algorithm = TEST_ALGORITHM
    mock_settings.atlassian_domain = "test.atlassian.net"
    mock_settings.atlassian_email = "test@example.com"
    mock_settings.atlassian_api_token = "tok"
    mock_settings.confluence_space_key = "SCRUM"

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


def test_missing_auth_header_returns_422(client: TestClient) -> None:
    resp = client.post("/invoke", json={"tool": "search_confluence", "input": {"query": "x"}})
    assert resp.status_code == 422


def test_invalid_token_returns_401(client: TestClient) -> None:
    resp = client.post(
        "/invoke",
        json={"tool": "search_confluence", "input": {"query": "x"}},
        headers={"Authorization": "Bearer bad"},
    )
    assert resp.status_code == 401


def test_expired_token_returns_401(client: TestClient) -> None:
    resp = client.post(
        "/invoke",
        json={"tool": "search_confluence", "input": {"query": "x"}},
        headers={"Authorization": f"Bearer {_make_token(expired=True)}"},
    )
    assert resp.status_code == 401


def test_unknown_tool_returns_400(client: TestClient) -> None:
    resp = client.post(
        "/invoke",
        json={"tool": "nonexistent", "input": {}},
        headers={"Authorization": f"Bearer {_make_token()}"},
    )
    assert resp.status_code == 400
    assert "Unknown tool" in resp.json()["detail"]
