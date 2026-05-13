# SPEC-07: FastAPI Application Scaffold

## Goal
Build the FastAPI application skeleton — the HTTP server that all frontend
requests and CopilotKit runtime calls hit. This spec produces a running,
testable server with health checks, structured logging, error handling,
and the route stubs that subsequent specs fill in. No AI logic yet.

## Dependencies
- SPEC-01 (repo structure, pyproject.toml)
- SPEC-02 (Postgres running locally)
- SPEC-03 (config module)

## Scope
- `backend/app/main.py` — FastAPI app factory with all middleware registered
- `GET /health` endpoint returning service status
- `GET /ready` endpoint checking downstream dependencies (Qdrant, Redis, Postgres)
- CORS middleware configured for frontend origin
- Structured JSON logging via `structlog` on every request
- Global exception handler returning consistent error shape
- Route stubs: `POST /api/chat`, `POST /api/docs/generate`, `POST /api/query`
- Dockerfile for the backend service
- docker-compose.yml updated with `backend` service
- Database connection pool setup (asyncpg via SQLAlchemy async)

## Out of Scope
- Authentication (SPEC-16)
- Actual route implementations (SPEC-13, 14, 15)
- LangChain agent (SPEC-08)
- Audit logging middleware (SPEC-19)

## Acceptance Criteria
1. `docker-compose up -d backend` starts the service and it passes its health check
2. `curl http://localhost:8000/health` returns `{"status": "ok", "service": "enterprise-ai-copilot"}`
3. `curl http://localhost:8000/ready` returns status of each downstream dependency
4. `POST /api/chat` with any body returns HTTP 501 Not Implemented (stub)
5. An unhandled exception returns `{"error": "internal_server_error", "message": "..."}` not a raw traceback
6. Every request logs a structured JSON line to stdout including method, path, status, duration_ms
7. `pytest tests/unit/test_app.py -v` passes
8. `mypy app/` passes with no errors

## Technical Design

### app/main.py
```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import health, chat, docs_gen, nl_query
from app.api.middleware.logging import LoggingMiddleware
from app.api.middleware.errors import register_error_handlers

def create_app() -> FastAPI:
    app = FastAPI(title="Enterprise AI Copilot", version="0.1.0")

    app.add_middleware(CORSMiddleware,
        allow_origins=["http://localhost:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(LoggingMiddleware)

    app.include_router(health.router)
    app.include_router(chat.router, prefix="/api")
    app.include_router(docs_gen.router, prefix="/api")
    app.include_router(nl_query.router, prefix="/api")

    register_error_handlers(app)
    return app

app = create_app()
```

### Health & Readiness endpoints
```python
# GET /health — always returns 200 if the process is alive
{"status": "ok", "service": "enterprise-ai-copilot", "version": "0.1.0"}

# GET /ready — checks downstream deps
{
  "status": "ok" | "degraded",
  "checks": {
    "qdrant": "ok" | "error: <message>",
    "redis": "ok" | "error: <message>",
    "postgres": "ok" | "error: <message>"
  }
}
```
Returns HTTP 200 if all checks pass, HTTP 503 if any fail.

### Route Stubs
Each stub returns HTTP 501 with a message indicating the spec that implements it:
```python
from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter()

@router.post("/chat")
async def chat():
    return JSONResponse({"error": "not_implemented", "implemented_in": "SPEC-13"}, status_code=501)
```

### Logging Middleware
```python
import time, structlog

class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        start = time.time()
        response = await call_next(request)
        structlog.get_logger().info(
            "http_request",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=round((time.time() - start) * 1000, 2),
        )
        return response
```

### Error Handler
```python
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    structlog.get_logger().error("unhandled_exception", error=str(exc))
    return JSONResponse(
        {"error": "internal_server_error", "message": str(exc)},
        status_code=500
    )
```

### Dockerfile
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
```

## Test Plan

`tests/unit/test_app.py`:
- Assert `/health` returns 200 with correct body
- Assert `/ready` returns 200 when all deps healthy (mocked)
- Assert `/ready` returns 503 when a dep is down (mocked)
- Assert unknown routes return 404
- Assert unhandled exceptions return 500 with correct shape
- Assert route stubs return 501

`tests/unit/test_logging_middleware.py`:
- Assert each request produces a structured log line with expected fields

## Files Created / Modified
```
backend/
├── app/
│   ├── main.py                        (new)
│   ├── api/
│   │   ├── routes/
│   │   │   ├── health.py              (new)
│   │   │   ├── chat.py                (new — stub)
│   │   │   ├── docs_gen.py            (new — stub)
│   │   │   └── nl_query.py            (new — stub)
│   │   └── middleware/
│   │       ├── logging.py             (new)
│   │       └── errors.py              (new)
│   └── db/
│       └── session.py                 (new — async SQLAlchemy engine)
├── requirements.txt                   (updated — fastapi, uvicorn, structlog, asyncpg, sqlalchemy)
├── Dockerfile                         (new)
└── tests/
    └── unit/
        ├── test_app.py                (new)
        └── test_logging_middleware.py (new)
docker-compose.yml                     (updated — backend service added)
```
