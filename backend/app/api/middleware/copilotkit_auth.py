"""JWT auth middleware for /api/copilotkit — validates before SDK handles request."""
import structlog
from fastapi.responses import JSONResponse
from jose import JWTError, jwt
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.config import get_settings

logger = structlog.get_logger()


class CopilotKitAuthMiddleware(BaseHTTPMiddleware):
    """Reject unauthenticated requests to /api/copilotkit/* with 401."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        """Validate JWT for CopilotKit paths; pass through all other requests."""
        if not request.url.path.startswith("/api/copilotkit"):
            return await call_next(request)

        # OPTIONS and GET requests carry no credentials in the JS Core's
        # fetchRuntimeInfoAutoDetect / thread-store fetches.  GET routes
        # (/info, /threads) return only metadata; actual execution is via POST
        # and the _agents_factory still validates the JWT there.
        if request.method in ("OPTIONS", "GET"):
            return await call_next(request)

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.lower().startswith("bearer "):
            logger.warning("copilotkit_auth_missing_token", path=request.url.path)
            return JSONResponse(
                {"error": "missing_token", "message": "Authorization header required"},
                status_code=401,
            )

        token = auth_header[len("Bearer "):]
        s = get_settings()
        try:
            jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
        except JWTError:
            logger.warning("copilotkit_auth_invalid_token", path=request.url.path)
            return JSONResponse(
                {"error": "invalid_token", "message": "Token could not be decoded"},
                status_code=401,
            )

        return await call_next(request)
