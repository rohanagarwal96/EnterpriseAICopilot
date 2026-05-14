"""Tests for the get_current_user JWT authentication dependency."""
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
from jose import jwt

JWT_SECRET = "test-secret-minimum-32-chars-long!!"
JWT_ALGORITHM = "HS256"


def _make_token(
    sub: str = "user-1",
    scopes: list[str] | None = None,
    expired: bool = False,
) -> str:
    payload: dict = {"sub": sub}
    if scopes is not None:
        payload["scopes"] = scopes
    exp = datetime.now(UTC) + (timedelta(seconds=-1) if expired else timedelta(hours=1))
    payload["exp"] = int(exp.timestamp())
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


@pytest.fixture()
def mock_settings() -> MagicMock:
    s = MagicMock()
    s.jwt_secret = JWT_SECRET
    s.jwt_algorithm = JWT_ALGORITHM
    with patch("app.api.middleware.auth.get_settings", return_value=s):
        yield  # type: ignore[misc]


@pytest.mark.asyncio
async def test_missing_authorization_header_returns_missing_token_error(
    mock_settings: None,
) -> None:
    from fastapi import HTTPException

    from app.api.middleware.auth import get_current_user

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(authorization=None)
    assert exc_info.value.status_code == 401
    assert exc_info.value.detail["error"] == "missing_token"


@pytest.mark.asyncio
async def test_non_bearer_token_returns_invalid_token_error(mock_settings: None) -> None:
    from fastapi import HTTPException

    from app.api.middleware.auth import get_current_user

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(authorization="Basic dXNlcjpwYXNz")
    assert exc_info.value.status_code == 401
    assert exc_info.value.detail["error"] == "invalid_token"


@pytest.mark.asyncio
async def test_expired_token_returns_expired_token_error(mock_settings: None) -> None:
    from fastapi import HTTPException

    from app.api.middleware.auth import get_current_user

    token = _make_token(expired=True)
    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(authorization=f"Bearer {token}")
    assert exc_info.value.status_code == 401
    assert exc_info.value.detail["error"] == "expired_token"


@pytest.mark.asyncio
async def test_malformed_jwt_returns_invalid_token_error(mock_settings: None) -> None:
    from fastapi import HTTPException

    from app.api.middleware.auth import get_current_user

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(authorization="Bearer not.a.jwt")
    assert exc_info.value.status_code == 401
    assert exc_info.value.detail["error"] == "invalid_token"


@pytest.mark.asyncio
async def test_valid_token_returns_user_context_with_correct_fields(
    mock_settings: None,
) -> None:
    from app.api.middleware.auth import get_current_user
    from app.models.auth import UserContext

    token = _make_token(sub="user-abc", scopes=["codebase:read", "jira:read"])
    result = await get_current_user(authorization=f"Bearer {token}")
    assert isinstance(result, UserContext)
    assert result.user_id == "user-abc"
    assert result.scopes == ["codebase:read", "jira:read"]
    assert result.raw_token == token


@pytest.mark.asyncio
async def test_valid_token_without_scopes_claim_defaults_to_empty_list(
    mock_settings: None,
) -> None:
    from app.api.middleware.auth import get_current_user

    token = _make_token(sub="user-abc", scopes=None)
    result = await get_current_user(authorization=f"Bearer {token}")
    assert result.scopes == []
