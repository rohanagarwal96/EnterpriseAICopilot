"""JWT authentication dependency for FastAPI routes."""
from fastapi import Header, HTTPException
from jose import ExpiredSignatureError, JWTError, jwt

from app.config import get_settings
from app.models.auth import UserContext


async def get_current_user(
    authorization: str | None = Header(default=None),
) -> UserContext:
    """Extract and validate the Bearer JWT from the Authorization header.

    Raises HTTPException 401 with a typed error dict for all failure modes.
    """
    if not authorization:
        raise HTTPException(
            status_code=401,
            detail={"error": "missing_token", "message": "Authorization header required"},
        )
    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail={"error": "invalid_token", "message": "Token must be Bearer type"},
        )
    token = authorization.removeprefix("Bearer ")
    s = get_settings()
    try:
        payload = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
    except ExpiredSignatureError:
        raise HTTPException(
            status_code=401,
            detail={"error": "expired_token", "message": "Token has expired"},
        )
    except JWTError:
        raise HTTPException(
            status_code=401,
            detail={"error": "invalid_token", "message": "Token could not be decoded"},
        )
    return UserContext(
        user_id=payload.get("sub", "unknown"),
        scopes=payload.get("scopes", []),
        raw_token=token,
    )
