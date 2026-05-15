"""Admin endpoints — audit log access (dev only)."""
from fastapi import APIRouter

from app.api.deps import CurrentUser
from app.api.middleware.audit import _audit_log
from app.models.auth import UserContext

router = APIRouter(tags=["admin"])


@router.get("/admin/audit-log")
async def get_audit_log(user: UserContext = CurrentUser) -> dict[str, list[dict[str, object]]]:
    """Return the last 100 audit events from the in-memory ring buffer.

    Dev only — in production, route to Azure Monitor instead.
    """
    return {"events": [e.model_dump() for e in _audit_log]}
