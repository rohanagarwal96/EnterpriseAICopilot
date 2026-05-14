"""Health and readiness check endpoints."""
import asyncio

import redis as redis_lib
import structlog
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from qdrant_client import QdrantClient
from sqlalchemy import text

from app.config import get_settings
from app.db.session import engine

logger = structlog.get_logger()
router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    """Return 200 if the process is alive."""
    return {"status": "ok", "service": "enterprise-ai-copilot", "version": "0.1.0"}


async def check_qdrant() -> str:
    """Return 'ok' or 'error: <msg>' for Qdrant connectivity."""
    try:
        s = get_settings()
        await asyncio.to_thread(lambda: QdrantClient(url=s.qdrant_url).get_collections())
        return "ok"
    except Exception as exc:  # Any connectivity failure should be surfaced as a string, not propagated
        return f"error: {exc}"


async def check_redis() -> str:
    """Return 'ok' or 'error: <msg>' for Redis connectivity."""
    try:
        s = get_settings()
        await asyncio.to_thread(lambda: redis_lib.Redis.from_url(s.redis_url).ping())
        return "ok"
    except Exception as exc:  # Any connectivity failure should be surfaced as a string, not propagated
        return f"error: {exc}"


async def check_postgres() -> str:
    """Return 'ok' or 'error: <msg>' for PostgreSQL connectivity."""
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return "ok"
    except Exception as exc:  # Any connectivity failure should be surfaced as a string, not propagated
        return f"error: {exc}"


@router.get("/ready")
async def ready() -> JSONResponse:
    """Return 200 if all dependencies healthy, 503 if any fail."""
    checks = {
        "qdrant": await check_qdrant(),
        "redis": await check_redis(),
        "postgres": await check_postgres(),
    }
    overall = "ok" if all(v == "ok" for v in checks.values()) else "degraded"
    return JSONResponse(
        {"status": overall, "checks": checks},
        status_code=200 if overall == "ok" else 503,
    )
