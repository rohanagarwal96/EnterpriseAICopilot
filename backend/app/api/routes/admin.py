"""Admin endpoints — audit log and index status (dev only)."""
import json

from fastapi import APIRouter

from app.api.deps import CurrentUser
from app.api.middleware.audit import _audit_log
from app.models.auth import UserContext
from app.rag.cache import get_cache_redis

router = APIRouter(tags=["admin"])


@router.get("/admin/audit-log")
async def get_audit_log(user: UserContext = CurrentUser) -> dict[str, list[dict[str, object]]]:
    """Return the last 100 audit events from the in-memory ring buffer.

    Dev only — in production, route to Azure Monitor instead.
    """
    return {"events": [e.model_dump() for e in _audit_log]}


@router.get("/admin/index-status")
async def index_status(user: UserContext = CurrentUser) -> dict[str, object]:
    """Return last incremental index run metadata from Redis.

    Returns status=never_run if no indexing run has completed yet.
    Dev only — in production, query Azure Monitor or a persistent store.
    """
    redis = get_cache_redis()
    raw = await redis.get("index:last_run")
    if not raw:
        return {"status": "never_run"}
    data: dict[str, object] = json.loads(raw)
    return {"status": "ok", **data}
