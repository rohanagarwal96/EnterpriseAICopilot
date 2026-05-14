"""Global exception handlers."""
import structlog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

logger = structlog.get_logger()


def register_error_handlers(app: FastAPI) -> None:
    """Register global unhandled exception handler returning consistent error shape."""

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        # Broad Exception is intentional: this is the last-resort handler that must
        # catch anything FastAPI/Starlette doesn't handle, per framework convention.
        logger.error("unhandled_exception", error=str(exc), path=request.url.path)
        return JSONResponse(
            {"error": "internal_server_error", "message": "An unexpected error occurred."},
            status_code=500,
        )
