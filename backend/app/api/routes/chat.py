"""Chat endpoint stub — implemented in SPEC-13."""
from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(tags=["chat"])


@router.post("/chat")
async def chat() -> JSONResponse:
    """Stub returning 501 until SPEC-13."""
    return JSONResponse(
        {"error": "not_implemented", "implemented_in": "SPEC-13"},
        status_code=501,
    )
