# SPEC-07 FastAPI Application Scaffold — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the FastAPI application skeleton with health/ready endpoints, structlog middleware, global error handler, three 501 route stubs, SQLAlchemy async DB session, Dockerfile, and docker-compose backend service.

**Architecture:** `create_app()` factory in `main.py` wires middleware and routers; `db/session.py` creates the async SQLAlchemy engine at import time; health route calls three isolated async check functions (mockable in tests); all middleware and routes are in focused single-responsibility modules.

**Tech Stack:** FastAPI, uvicorn, structlog, SQLAlchemy 2.0 async, asyncpg, redis, httpx (test client), pytest-asyncio

---

## File Map

| File | Action | Responsibility |
|---|---|---|
| `backend/requirements.txt` | Modify | Add structlog, sqlalchemy, asyncpg, redis, httpx |
| `backend/db/init.sql` | Create | Empty — already mounted in docker-compose |
| `backend/app/config.py` | Modify | Add `cors_origins: list[str]` field |
| `backend/app/db/__init__.py` | Create | Package marker |
| `backend/app/db/session.py` | Create | `engine`, `AsyncSessionLocal`, `_async_url()` |
| `backend/app/api/__init__.py` | Create | Package marker |
| `backend/app/api/middleware/__init__.py` | Create | Package marker |
| `backend/app/api/middleware/logging.py` | Create | `LoggingMiddleware` |
| `backend/app/api/middleware/errors.py` | Create | `register_error_handlers()` |
| `backend/app/api/routes/__init__.py` | Create | Package marker |
| `backend/app/api/routes/health.py` | Create | `GET /health`, `GET /ready`, three check helpers |
| `backend/app/api/routes/chat.py` | Create | `POST /api/chat` stub |
| `backend/app/api/routes/docs_gen.py` | Create | `POST /api/docs/generate` stub |
| `backend/app/api/routes/nl_query.py` | Create | `POST /api/query` stub |
| `backend/app/main.py` | Create | `create_app()` factory + `app` module-level instance |
| `backend/Dockerfile` | Create | Container image |
| `docker-compose.yml` | Modify | Uncomment and configure backend service |
| `backend/tests/unit/test_db_session.py` | Create | Tests for `_async_url()` |
| `backend/tests/unit/test_app.py` | Create | Tests for all HTTP endpoints |
| `backend/tests/unit/test_logging_middleware.py` | Create | Tests for structured log output |

---

## Task 1: Spec Branch and Requirements

**Files:**
- Modify: `backend/requirements.txt`
- Create: `backend/db/init.sql`

- [ ] **Step 1: Create spec branch**

```bash
git checkout main
git checkout -b spec/07-fastapi-scaffold
```

- [ ] **Step 2: Update `backend/requirements.txt`**

Read the file. Append these packages:
```
structlog>=23.0
sqlalchemy>=2.0
asyncpg>=0.29
redis>=5.0
httpx>=0.24
```

- [ ] **Step 3: Create empty `backend/db/init.sql`**

Create `backend/db/init.sql` as an empty file (0 bytes). It is already mounted by docker-compose from SPEC-02.

- [ ] **Step 4: Install into venv**

```bash
cd backend
pip install -r requirements.txt --quiet
```

- [ ] **Step 5: Verify installs**

```bash
python -c "import structlog; import sqlalchemy; import asyncpg; import redis; import httpx; print('ok')"
```

Expected: `ok`

- [ ] **Step 6: Commit**

```bash
git add backend/requirements.txt backend/db/init.sql
git commit -m "[SPEC-07] add structlog, sqlalchemy, asyncpg, redis, httpx to requirements"
```

---

## Task 2: Settings Update and DB Session

**Files:**
- Modify: `backend/app/config.py`
- Create: `backend/app/db/__init__.py`
- Create: `backend/app/db/session.py`
- Create: `backend/tests/unit/test_db_session.py`

- [ ] **Step 1: Write failing test for `_async_url`**

Create `backend/tests/unit/test_db_session.py`:
```python
"""Unit tests for db/session.py URL conversion helper."""
from app.db.session import _async_url


def test_async_url_replaces_postgresql_scheme() -> None:
    url = "postgresql://user:pass@localhost:5432/mydb"
    assert _async_url(url) == "postgresql+asyncpg://user:pass@localhost:5432/mydb"


def test_async_url_leaves_already_async_url_unchanged() -> None:
    url = "postgresql+asyncpg://user:pass@localhost:5432/mydb"
    assert _async_url(url) == "postgresql+asyncpg://user:pass@localhost:5432/mydb"
```

- [ ] **Step 2: Run — verify FAIL**

```bash
cd backend
python -m pytest tests/unit/test_db_session.py -v 2>&1 | tail -5
```

Expected: `ModuleNotFoundError: No module named 'app.db.session'`

- [ ] **Step 3: Add `cors_origins` to `backend/app/config.py`**

Read `backend/app/config.py`. Find the Settings class. Add this field after `atlassian_api_token`:
```python
cors_origins: list[str] = ["http://localhost:3000"]
```

- [ ] **Step 4: Create `backend/app/db/__init__.py`**

Empty file (0 bytes) — package marker.

- [ ] **Step 5: Create `backend/app/db/session.py`**

```python
"""Async SQLAlchemy engine and session factory."""
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings


def _async_url(db_url: str) -> str:
    """Convert postgresql:// to postgresql+asyncpg:// for the async driver."""
    return db_url.replace("postgresql://", "postgresql+asyncpg://", 1)


_settings = get_settings()
engine = create_async_engine(_async_url(_settings.database_url), pool_pre_ping=True)
AsyncSessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    engine, expire_on_commit=False
)
```

- [ ] **Step 6: Run — verify 2 tests PASS**

```bash
cd backend
python -m pytest tests/unit/test_db_session.py -v
```

Expected: `2 passed`

- [ ] **Step 7: Commit**

```bash
git add backend/app/config.py backend/app/db/ backend/tests/unit/test_db_session.py
git commit -m "[SPEC-07] add cors_origins to Settings; add async DB session — 2 tests passing"
```

---

## Task 3: Middleware — Logging and Errors

**Files:**
- Create: `backend/app/api/__init__.py`
- Create: `backend/app/api/middleware/__init__.py`
- Create: `backend/app/api/middleware/logging.py`
- Create: `backend/app/api/middleware/errors.py`
- Create: `backend/tests/unit/test_logging_middleware.py`

- [ ] **Step 1: Create package markers**

Create these as empty files (0 bytes each):
- `backend/app/api/__init__.py`
- `backend/app/api/middleware/__init__.py`

- [ ] **Step 2: Create `backend/app/api/middleware/logging.py`**

```python
"""Structured request logging middleware."""
import time

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

logger = structlog.get_logger()


class LoggingMiddleware(BaseHTTPMiddleware):
    """Log method, path, status, and duration_ms for every HTTP request."""

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.info(
            "http_request",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=duration_ms,
        )
        return response
```

- [ ] **Step 3: Create `backend/app/api/middleware/errors.py`**

```python
"""Global exception handlers."""
import structlog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

logger = structlog.get_logger()


def register_error_handlers(app: FastAPI) -> None:
    """Register global unhandled exception handler returning consistent error shape."""

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error("unhandled_exception", error=str(exc), path=request.url.path)
        return JSONResponse(
            {"error": "internal_server_error", "message": str(exc)},
            status_code=500,
        )
```

- [ ] **Step 4: Write logging middleware test**

Create `backend/tests/unit/test_logging_middleware.py`:
```python
"""Tests for the structured logging middleware."""
import structlog
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def client() -> AsyncClient:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_request_produces_structured_log_with_required_fields(client: AsyncClient) -> None:
    with structlog.testing.capture_logs() as cap_logs:
        await client.get("/health")
    http_logs = [l for l in cap_logs if l.get("event") == "http_request"]
    assert len(http_logs) >= 1
    log = http_logs[-1]
    assert log["method"] == "GET"
    assert log["path"] == "/health"
    assert "status" in log
    assert "duration_ms" in log


@pytest.mark.asyncio
async def test_log_captures_correct_status_code(client: AsyncClient) -> None:
    with structlog.testing.capture_logs() as cap_logs:
        await client.get("/nonexistent-path-xyz")
    http_logs = [l for l in cap_logs if l.get("event") == "http_request"]
    assert len(http_logs) >= 1
    assert http_logs[-1]["status"] == 404
```

Note: this test requires `app.main` to exist. It will fail until Task 6. Run it after Task 6.

- [ ] **Step 5: Commit middleware**

```bash
git add backend/app/api/ backend/tests/unit/test_logging_middleware.py
git commit -m "[SPEC-07] add LoggingMiddleware and global error handler"
```

---

## Task 4: Health Routes

**Files:**
- Create: `backend/app/api/routes/__init__.py`
- Create: `backend/app/api/routes/health.py`

- [ ] **Step 1: Create `backend/app/api/routes/__init__.py`**

Empty file (0 bytes).

- [ ] **Step 2: Create `backend/app/api/routes/health.py`**

```python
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
async def health() -> dict:
    """Return 200 if the process is alive."""
    return {"status": "ok", "service": "enterprise-ai-copilot", "version": "0.1.0"}


async def check_qdrant() -> str:
    """Return 'ok' or 'error: <msg>' for Qdrant connectivity."""
    try:
        s = get_settings()
        await asyncio.to_thread(lambda: QdrantClient(url=s.qdrant_url).get_collections())
        return "ok"
    except Exception as exc:
        return f"error: {exc}"


async def check_redis() -> str:
    """Return 'ok' or 'error: <msg>' for Redis connectivity."""
    try:
        s = get_settings()
        await asyncio.to_thread(lambda: redis_lib.Redis.from_url(s.redis_url).ping())
        return "ok"
    except Exception as exc:
        return f"error: {exc}"


async def check_postgres() -> str:
    """Return 'ok' or 'error: <msg>' for PostgreSQL connectivity."""
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return "ok"
    except Exception as exc:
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
```

- [ ] **Step 3: Commit**

```bash
git add backend/app/api/routes/
git commit -m "[SPEC-07] add health and ready routes with three async dependency checks"
```

---

## Task 5: Route Stubs

**Files:**
- Create: `backend/app/api/routes/chat.py`
- Create: `backend/app/api/routes/docs_gen.py`
- Create: `backend/app/api/routes/nl_query.py`

- [ ] **Step 1: Create `backend/app/api/routes/chat.py`**

```python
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
```

- [ ] **Step 2: Create `backend/app/api/routes/docs_gen.py`**

```python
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
```

- [ ] **Step 3: Create `backend/app/api/routes/nl_query.py`**

```python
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
```

- [ ] **Step 4: Commit**

```bash
git add backend/app/api/routes/chat.py backend/app/api/routes/docs_gen.py backend/app/api/routes/nl_query.py
git commit -m "[SPEC-07] add 501 stub routes for chat, docs/generate, query"
```

---

## Task 6: App Factory and Full Test Suite

**Files:**
- Create: `backend/app/main.py`
- Create: `backend/tests/unit/test_app.py`

- [ ] **Step 1: Create `backend/app/main.py`**

```python
"""FastAPI application factory."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.middleware.errors import register_error_handlers
from app.api.middleware.logging import LoggingMiddleware
from app.api.routes import chat, docs_gen, health, nl_query
from app.config import get_settings


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    s = get_settings()
    app = FastAPI(title="Enterprise AI Copilot", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.cors_origins,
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

- [ ] **Step 2: Create `backend/tests/unit/test_app.py`**

```python
"""Integration-style unit tests for the FastAPI app."""
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def client() -> AsyncClient:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_health_returns_200_with_correct_body(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "enterprise-ai-copilot"
    assert "version" in body


@pytest.mark.asyncio
async def test_ready_returns_200_when_all_checks_pass(client: AsyncClient) -> None:
    with (
        patch("app.api.routes.health.check_qdrant", new_callable=AsyncMock, return_value="ok"),
        patch("app.api.routes.health.check_redis", new_callable=AsyncMock, return_value="ok"),
        patch("app.api.routes.health.check_postgres", new_callable=AsyncMock, return_value="ok"),
    ):
        response = await client.get("/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["checks"]["qdrant"] == "ok"
    assert body["checks"]["redis"] == "ok"
    assert body["checks"]["postgres"] == "ok"


@pytest.mark.asyncio
async def test_ready_returns_503_when_dep_is_down(client: AsyncClient) -> None:
    with (
        patch("app.api.routes.health.check_qdrant", new_callable=AsyncMock, return_value="error: connection refused"),
        patch("app.api.routes.health.check_redis", new_callable=AsyncMock, return_value="ok"),
        patch("app.api.routes.health.check_postgres", new_callable=AsyncMock, return_value="ok"),
    ):
        response = await client.get("/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert "error" in body["checks"]["qdrant"]


@pytest.mark.asyncio
async def test_unknown_route_returns_404(client: AsyncClient) -> None:
    response = await client.get("/this-does-not-exist")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_unhandled_exception_returns_500_with_correct_shape(client: AsyncClient) -> None:
    with patch("app.api.routes.health.health", side_effect=RuntimeError("boom")):
        response = await client.get("/health")
    assert response.status_code == 500
    body = response.json()
    assert body["error"] == "internal_server_error"
    assert "boom" in body["message"]


@pytest.mark.asyncio
async def test_chat_stub_returns_501(client: AsyncClient) -> None:
    response = await client.post("/api/chat", json={})
    assert response.status_code == 501
    assert response.json()["error"] == "not_implemented"


@pytest.mark.asyncio
async def test_docs_generate_stub_returns_501(client: AsyncClient) -> None:
    response = await client.post("/api/docs/generate", json={})
    assert response.status_code == 501
    assert response.json()["error"] == "not_implemented"


@pytest.mark.asyncio
async def test_query_stub_returns_501(client: AsyncClient) -> None:
    response = await client.post("/api/query", json={})
    assert response.status_code == 501
    assert response.json()["error"] == "not_implemented"
```

- [ ] **Step 3: Run all backend unit tests**

```bash
cd backend
python -m pytest tests/unit/ -v
```

Expected: all tests pass (existing + 2 db_session + 8 app + 2 logging middleware).

If any test fails:
- `ModuleNotFoundError`: check that all `__init__.py` files are created
- `RuntimeError` on AsyncMock: verify `from unittest.mock import AsyncMock` is imported
- Import error for `qdrant_client`: already in backend requirements from SPEC-03; if missing, run `pip install qdrant-client>=1.7`

- [ ] **Step 4: Run mypy**

```bash
cd backend
python -m mypy app/ --ignore-missing-imports
```

Expected: no errors. If type errors appear in middleware `dispatch` signature, the `# type: ignore[override]` comment on that line handles it.

- [ ] **Step 5: Commit**

```bash
git add backend/app/main.py backend/tests/unit/test_app.py
git commit -m "[SPEC-07] add create_app() factory and full test suite — all unit tests passing"
```

---

## Task 7: Dockerfile and docker-compose

**Files:**
- Create: `backend/Dockerfile`
- Modify: `docker-compose.yml`

- [ ] **Step 1: Create `backend/Dockerfile`**

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

- [ ] **Step 2: Update `docker-compose.yml` — replace commented backend block**

Read `docker-compose.yml`. Find the commented backend block:
```yaml
  # backend:                          # Dockerfile added in SPEC-07
  #   build: ./backend
  #   ports:
  #     - "8000:8000"
  #   depends_on: [qdrant, redis, postgres]
  #   env_file: .env
  #   networks: [copilot-net]
```

Replace it with:
```yaml
  backend:
    build: ./backend
    container_name: copilot-backend
    ports:
      - "8000:8000"
    depends_on:
      qdrant:
        condition: service_healthy
      redis:
        condition: service_healthy
      postgres:
        condition: service_healthy
    env_file: .env
    environment:
      DATABASE_URL: "postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@postgres:5432/${POSTGRES_DB}"
      QDRANT_URL: "http://qdrant:6333"
      REDIS_URL: "redis://redis:6379/0"
    networks:
      - copilot-net
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 20s
```

- [ ] **Step 3: Build the Docker image to verify Dockerfile is correct**

```bash
docker compose build backend
```

Expected: build completes successfully. If pip install fails, check that all packages in `requirements.txt` are valid package names.

- [ ] **Step 4: Commit**

```bash
git add backend/Dockerfile docker-compose.yml
git commit -m "[SPEC-07] add backend Dockerfile and docker-compose service with health check"
```

---

## Task 8: Docker Verification (Acceptance Criteria)

- [ ] **Step 1: Start all services including backend**

```bash
docker compose up -d --wait
```

Expected: all services start and reach healthy state. Wait up to 60s.

- [ ] **Step 2: Verify AC#1 — backend service passes health check**

```bash
docker compose ps backend
```

Expected: status shows `(healthy)`.

- [ ] **Step 3: Verify AC#2 — GET /health returns correct JSON**

```bash
curl -s http://localhost:8000/health | python -m json.tool
```

Expected:
```json
{
    "status": "ok",
    "service": "enterprise-ai-copilot",
    "version": "0.1.0"
}
```

- [ ] **Step 4: Verify AC#3 — GET /ready returns dependency status**

```bash
curl -s http://localhost:8000/ready | python -m json.tool
```

Expected: JSON with `status` and `checks` fields. Each check is either `"ok"` or `"error: ..."`.

- [ ] **Step 5: Verify AC#4 — POST /api/chat returns 501**

```bash
curl -s -X POST http://localhost:8000/api/chat -H "Content-Type: application/json" -d '{}' | python -m json.tool
```

Expected:
```json
{
    "error": "not_implemented",
    "implemented_in": "SPEC-13"
}
```
HTTP status 501 (verify with `curl -s -o /dev/null -w "%{http_code}" -X POST http://localhost:8000/api/chat -d '{}'`).

---

## Task 9: pre-merge-check, Merge, and README

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Run pre-merge-check.sh**

```bash
bash scripts/pre-merge-check.sh
echo "Exit: $?"
```

Expected: exit 0. Backend tests must all pass.

- [ ] **Step 2: Merge to main**

```bash
git checkout main
git merge spec/07-fastapi-scaffold
```

- [ ] **Step 3: Update README SPEC-07 row**

Read `README.md`. Find the SPEC-07 row. Change:
```
| SPEC-07 | FastAPI Application Scaffold | spec/07-fastapi-scaffold | ⏳ Not Started |
```
To:
```
| SPEC-07 | FastAPI Application Scaffold | spec/07-fastapi-scaffold | ✅ Complete |
```

- [ ] **Step 4: Append Changelog entry**

Find `## Changelog`. Append at end:
```markdown
### SPEC-07 — FastAPI Application Scaffold (merged: 2026-05-14)
- Added backend/app/main.py: create_app() factory with CORS, structlog middleware, global error handler
- Added GET /health (always 200) and GET /ready (async Qdrant/Redis/Postgres checks, 200/503)
- Added POST /api/chat, /api/docs/generate, /api/query stubs (501)
- Added backend/app/db/session.py: SQLAlchemy 2.0 async engine + async_sessionmaker
- Added backend/Dockerfile; docker-compose backend service with health check
- Tests: 2 db_session + 8 app + 2 logging middleware = 12 unit tests, all passing
- docker-compose up -d backend starts cleanly; curl /health returns 200
```

- [ ] **Step 5: Commit README**

```bash
git add README.md
git commit -m "[SPEC-07] mark complete in README after merge"
```

---

## Self-Review Checklist

- [x] **Spec coverage:**
  - AC1 (docker-compose up starts cleanly): Task 7 + Task 8
  - AC2 (curl /health → correct JSON): Task 8 Step 3
  - AC3 (curl /ready → dependency status): Task 8 Step 4
  - AC4 (POST /api/chat → 501): Task 5 + Task 8 Step 5
  - AC5 (unhandled exception → correct shape): Task 6 test_unhandled_exception
  - AC6 (every request logs structured JSON): Task 3 + Task 6 logging middleware tests
  - AC7 (pytest tests/unit/test_app.py passes): Task 6 Step 3
  - AC8 (mypy app/ passes): Task 6 Step 4

- [x] **Placeholder scan:** No TBDs. All code blocks complete. All expected outputs specified.

- [x] **Type consistency:**
  - `check_qdrant() -> str`, `check_redis() -> str`, `check_postgres() -> str` — defined in Task 4, mocked via `AsyncMock` in Task 6 tests ✓
  - `register_error_handlers(app: FastAPI) -> None` — defined in Task 3, called in Task 6 `create_app()` ✓
  - `LoggingMiddleware` — defined in Task 3, registered in Task 6 `create_app()` ✓
  - `health.router`, `chat.router`, `docs_gen.router`, `nl_query.router` — all `APIRouter` instances, registered in Task 6 `create_app()` ✓

- [x] **`qdrant_client` in requirements:** Already in `backend/requirements.txt` from SPEC-03 (`langchain-openai` pulls it transitively; if not, it needs to be added explicitly — confirmed present via SPEC-04 work).
