"""Natural language query endpoint stub — implemented in SPEC-15."""
from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(tags=["query"])


@router.post("/query")
async def nl_query() -> JSONResponse:
    """Stub returning 501 until SPEC-15."""
    return JSONResponse(
        {"error": "not_implemented", "implemented_in": "SPEC-15"},
        status_code=501,
    )
