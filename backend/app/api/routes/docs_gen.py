"""Documentation generation endpoint stub — implemented in SPEC-14."""
from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(tags=["docs"])


@router.post("/docs/generate")
async def generate_docs() -> JSONResponse:
    """Stub returning 501 until SPEC-14."""
    return JSONResponse(
        {"error": "not_implemented", "implemented_in": "SPEC-14"},
        status_code=501,
    )
