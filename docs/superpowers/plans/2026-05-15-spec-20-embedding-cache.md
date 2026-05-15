# SPEC-20 Embedding Cache & Incremental Indexing — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a Redis-backed embedding cache that skips Azure OpenAI calls for unchanged chunks, wire it into the existing incremental indexer via a scheduled Celery task, and expose run status via `GET /api/admin/index-status`.

**Architecture:** `embed_batch_with_cache` in `backend/app/rag/embed_cache.py` wraps `get_embeddings().embed_documents` with Redis caching keyed by content hash. A Celery task in `backend/app/worker/tasks.py` injects this function into the existing `run_indexer` via the `embed_fn` parameter — `embeddings/index_codebase.py` is untouched. The Celery worker Docker service mounts `./embeddings` as a volume so the worker can import `run_indexer`.

**Tech Stack:** Python 3.11, Celery 5.3+, Redis (sync `redis.Redis` in worker, async in FastAPI), LangChain `AzureOpenAIEmbeddings`, Pydantic v2, pytest AsyncMock.

---

## File Map

| Action | Path | Responsibility |
|--------|------|----------------|
| Modify | `backend/pyproject.toml` | Add `pythonpath = [".", ".."]` so `embeddings.*` is importable in tests |
| Modify | `backend/requirements.txt` | Add `celery[redis]>=5.3` |
| Modify | `backend/app/config.py` | Add `codebase_path: str` setting |
| Modify | `.env.example` | Add `CODEBASE_PATH` entry |
| Create | `backend/app/worker/__init__.py` | Package marker (empty) |
| Create | `backend/app/worker/celery_app.py` | Celery singleton + beat schedule |
| Create | `backend/app/rag/embed_cache.py` | `embed_batch_with_cache`, `get_sync_redis` |
| Create | `backend/app/worker/tasks.py` | `index_codebase_incremental` Celery task |
| Modify | `backend/app/api/routes/admin.py` | Add `GET /api/admin/index-status` |
| Modify | `docker-compose.yml` | Add `celery-worker` and `celery-beat` services |
| Create | `backend/tests/unit/test_embed_cache.py` | 4 tests for embed_batch_with_cache |
| Create | `backend/tests/unit/test_celery_tasks.py` | 3 tests for index_codebase_incremental |
| Create | `backend/tests/unit/test_index_status.py` | 2 tests for index-status endpoint |

---

## Task 1: Create the spec branch

**Files:** none

- [ ] **Step 1: Create branch**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
git checkout main
git checkout -b spec/20-embedding-cache
```

Expected: `Switched to a new branch 'spec/20-embedding-cache'`

---

## Task 2: Dependencies, Python path, and config

**Files:**
- Modify: `backend/pyproject.toml`
- Modify: `backend/requirements.txt`
- Modify: `backend/app/config.py`
- Modify: `.env.example`

- [ ] **Step 1: Add celery[redis] to requirements.txt**

In `backend/requirements.txt`, add after the existing redis line:

```
celery[redis]>=5.3
```

- [ ] **Step 2: Add embeddings/ to pytest Python path**

In `backend/pyproject.toml`, update `[tool.pytest.ini_options]`:

```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
pythonpath = [".", ".."]
```

The `".."` entry adds the repo root to `sys.path` when running pytest from `backend/`,
making `from embeddings.utils import content_hash` importable in tests.

- [ ] **Step 3: Add codebase_path to config.py**

Read `backend/app/config.py`. Find the `Settings` class and add one field:

```python
codebase_path: str = "data/paperless-ngx"
```

Also add `celery.*` to the mypy overrides in `backend/pyproject.toml` to suppress missing stubs:

```toml
[[tool.mypy.overrides]]
module = ["celery.*", "redis.*"]
ignore_missing_imports = true
```

- [ ] **Step 4: Update .env.example**

Add to `.env.example`:

```bash
# Celery / Incremental indexing
CODEBASE_PATH=data/paperless-ngx   # local path to cloned paperless-ngx repo
```

- [ ] **Step 5: Install new dependency**

```bash
cd "C:\Rohan\Enterprise AI Copilot\backend"
pip install "celery[redis]>=5.3"
```

Expected: celery installed successfully.

- [ ] **Step 6: Commit**

```bash
git add backend/requirements.txt backend/pyproject.toml backend/app/config.py .env.example
git commit -m "[SPEC-20] add celery[redis] dep, codebase_path config, embeddings pythonpath

- requirements.txt: celery[redis]>=5.3
- pyproject.toml: pythonpath=['.',  '..'] for embeddings.* in tests; celery+redis mypy overrides
- config.py: codebase_path setting (default: data/paperless-ngx)
- .env.example: CODEBASE_PATH entry"
```

---

## Task 3: embed_cache.py — embedding-level Redis cache (TDD)

**Files:**
- Create: `backend/app/rag/embed_cache.py`
- Create: `backend/tests/unit/test_embed_cache.py`

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/unit/test_embed_cache.py`:

```python
"""Tests for SPEC-20: Redis-backed embedding cache."""
import json
from unittest.mock import MagicMock, patch


def test_cache_hit_returns_vector_without_calling_api() -> None:
    """When Redis has the vector, embed_documents must NOT be called."""
    from app.rag.embed_cache import embed_batch_with_cache

    cached_vector = [0.1, 0.2, 0.3]
    text = "hello world"

    mock_redis = MagicMock()
    mock_redis.get.return_value = json.dumps(cached_vector).encode()

    with (
        patch("app.rag.embed_cache.get_sync_redis", return_value=mock_redis),
        patch("app.rag.embed_cache.get_embeddings") as mock_emb,
    ):
        result = embed_batch_with_cache([text])

    assert result == [cached_vector]
    mock_emb.return_value.embed_documents.assert_not_called()


def test_cache_miss_calls_api_and_stores_result_in_redis() -> None:
    """On cache miss: embed_documents called; result stored in Redis with TTL."""
    from app.rag.embed_cache import embed_batch_with_cache

    vector = [0.4, 0.5, 0.6]
    text = "new text"

    mock_redis = MagicMock()
    mock_redis.get.return_value = None

    with (
        patch("app.rag.embed_cache.get_sync_redis", return_value=mock_redis),
        patch("app.rag.embed_cache.get_embeddings") as mock_emb,
        patch("app.rag.embed_cache.get_settings") as mock_settings,
    ):
        mock_emb.return_value.embed_documents.return_value = [vector]
        mock_settings.return_value.embedding_cache_ttl_seconds = 86400

        result = embed_batch_with_cache([text])

    assert result == [vector]
    mock_redis.setex.assert_called_once()
    _, ttl, _ = mock_redis.setex.call_args[0]
    assert ttl == 86400


def test_partial_hit_only_embeds_uncached_texts() -> None:
    """Only cache-miss texts are sent to the embedding API."""
    from app.rag.embed_cache import embed_batch_with_cache
    from embeddings.utils import content_hash

    cached_vector = [0.1, 0.2, 0.3]
    new_vector = [0.7, 0.8, 0.9]
    cached_text = "cached text"
    new_text = "uncached text"

    cached_key = f"emb:{content_hash(cached_text)}"
    cache_store = {cached_key: json.dumps(cached_vector).encode()}

    mock_redis = MagicMock()
    mock_redis.get.side_effect = lambda key: cache_store.get(key)

    with (
        patch("app.rag.embed_cache.get_sync_redis", return_value=mock_redis),
        patch("app.rag.embed_cache.get_embeddings") as mock_emb,
        patch("app.rag.embed_cache.get_settings") as mock_settings,
    ):
        mock_emb.return_value.embed_documents.return_value = [new_vector]
        mock_settings.return_value.embedding_cache_ttl_seconds = 86400

        result = embed_batch_with_cache([cached_text, new_text])

    mock_emb.return_value.embed_documents.assert_called_once_with([new_text])
    assert result == [cached_vector, new_vector]


def test_cache_key_uses_emb_prefix_and_same_key_for_get_and_set() -> None:
    """Cache key starts with 'emb:' and the same key is used for get and setex."""
    from app.rag.embed_cache import embed_batch_with_cache

    text = "test content"
    vector = [0.1, 0.2]

    mock_redis = MagicMock()
    mock_redis.get.return_value = None

    with (
        patch("app.rag.embed_cache.get_sync_redis", return_value=mock_redis),
        patch("app.rag.embed_cache.get_embeddings") as mock_emb,
        patch("app.rag.embed_cache.get_settings") as mock_settings,
    ):
        mock_emb.return_value.embed_documents.return_value = [vector]
        mock_settings.return_value.embedding_cache_ttl_seconds = 86400

        embed_batch_with_cache([text])

    get_key = mock_redis.get.call_args[0][0]
    set_key = mock_redis.setex.call_args[0][0]
    assert get_key.startswith("emb:")
    assert set_key == get_key
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
cd "C:\Rohan\Enterprise AI Copilot\backend"
pytest tests/unit/test_embed_cache.py -v
```

Expected: `ImportError: cannot import name 'embed_batch_with_cache'`

- [ ] **Step 3: Create embed_cache.py**

Create `backend/app/rag/embed_cache.py`:

```python
"""Redis-backed embedding cache — skips Azure OpenAI for unchanged content."""
import json
from typing import Any

import redis

from app.config import get_settings
from app.embeddings import get_embeddings
from embeddings.utils import content_hash

_sync_redis: redis.Redis[Any] | None = None


def get_sync_redis() -> redis.Redis[Any]:
    """Return module-level sync Redis client (lazy init).

    Uses a sync client because the Celery worker is synchronous.
    The FastAPI app uses the async client in app.rag.cache instead.
    """
    global _sync_redis
    if _sync_redis is None:
        _sync_redis = redis.Redis.from_url(get_settings().redis_url)
    return _sync_redis


def embed_batch_with_cache(texts: list[str]) -> list[list[float]]:
    """Return embedding vectors, serving cached results from Redis where available.

    Drop-in replacement for get_embeddings().embed_documents(texts). Checks Redis
    for each text's content hash before calling Azure OpenAI. Caches misses with
    embedding_cache_ttl_seconds TTL.

    Args:
        texts: List of text strings to embed.

    Returns:
        List of embedding vectors in the same order as texts.
    """
    r = get_sync_redis()
    ttl = get_settings().embedding_cache_ttl_seconds
    results: list[list[float] | None] = [None] * len(texts)
    miss_indices: list[int] = []
    miss_texts: list[str] = []

    for i, text in enumerate(texts):
        cached = r.get(f"emb:{content_hash(text)}")
        if cached:
            results[i] = json.loads(cached)
        else:
            miss_indices.append(i)
            miss_texts.append(text)

    if miss_texts:
        vectors: list[list[float]] = get_embeddings().embed_documents(miss_texts)
        for j, idx in enumerate(miss_indices):
            results[idx] = vectors[j]
            r.setex(
                f"emb:{content_hash(miss_texts[j])}",
                ttl,
                json.dumps(vectors[j]),
            )

    return [v for v in results if v is not None]
```

- [ ] **Step 4: Run tests — verify 4 pass**

```bash
pytest tests/unit/test_embed_cache.py -v
```

Expected: `4 passed`

- [ ] **Step 5: Run full unit suite — no regressions**

```bash
pytest tests/unit/ -v 2>&1 | tail -10
```

Expected: all existing tests pass + 4 new.

- [ ] **Step 6: Commit**

```bash
git add backend/app/rag/embed_cache.py backend/tests/unit/test_embed_cache.py
git commit -m "[SPEC-20] add embed_batch_with_cache: Redis-backed embedding cache

- Checks Redis by content hash before calling Azure OpenAI embed_documents
- Cache key: emb:<16-char hex hash>; TTL from embedding_cache_ttl_seconds
- Sync redis.Redis client (correct for Celery worker context)
- 4 unit tests passing"
```

---

## Task 4: Celery app setup

**Files:**
- Create: `backend/app/worker/__init__.py`
- Create: `backend/app/worker/celery_app.py`

No TDD here — Celery app wiring is configuration, not logic.

- [ ] **Step 1: Create the worker package**

Create `backend/app/worker/__init__.py` (empty file):

```python
```

- [ ] **Step 2: Create celery_app.py**

Create `backend/app/worker/celery_app.py`:

```python
"""Celery application singleton with scheduled beat tasks."""
from celery import Celery
from celery.schedules import crontab

from app.config import get_settings


def _make_celery() -> Celery:
    """Create and configure the Celery application.

    Returns:
        Configured Celery app with beat schedule for incremental indexing.
    """
    s = get_settings()
    app = Celery("copilot", broker=s.redis_url, backend=s.redis_url)
    app.conf.beat_schedule = {
        "incremental-index-codebase": {
            "task": "app.worker.tasks.index_codebase_incremental",
            "schedule": crontab(minute="*/30"),
        }
    }
    app.conf.timezone = "UTC"
    return app


celery_app = _make_celery()
```

- [ ] **Step 3: Verify the module imports cleanly**

```bash
cd "C:\Rohan\Enterprise AI Copilot\backend"
python -c "from app.worker.celery_app import celery_app; print(celery_app)"
```

Expected: `<Celery copilot at 0x...>` — no ImportError.

- [ ] **Step 4: Commit**

```bash
git add backend/app/worker/__init__.py backend/app/worker/celery_app.py
git commit -m "[SPEC-20] add Celery app with 30-min beat schedule for incremental indexing

- broker and backend both use settings.redis_url
- beat schedule: app.worker.tasks.index_codebase_incremental every 30 min"
```

---

## Task 5: Celery task — index_codebase_incremental (TDD)

**Files:**
- Create: `backend/app/worker/tasks.py`
- Create: `backend/tests/unit/test_celery_tasks.py`

**Context:** `run_indexer` in `embeddings/index_codebase.py` returns
`{"new": int, "skipped": int, "deleted": int}`. The task wraps it with
`embed_batch_with_cache` as `embed_fn` and writes the result to Redis key
`"index:last_run"` with a 24-hour TTL. On failure, it still writes the error
to Redis (via `finally`) and re-raises for Celery's retry mechanism.

Calling `index_codebase_incremental()` directly in tests (not via `.delay()`)
runs it synchronously without a broker — correct for unit tests.

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/unit/test_celery_tasks.py`:

```python
"""Tests for SPEC-20: index_codebase_incremental Celery task."""
import json
from unittest.mock import MagicMock, patch

import pytest


def test_task_calls_run_indexer_with_embed_fn_and_settings() -> None:
    """Task passes embed_batch_with_cache as embed_fn and settings-derived paths."""
    from app.rag.embed_cache import embed_batch_with_cache
    from app.worker.tasks import index_codebase_incremental

    mock_result = {"new": 5, "skipped": 10, "deleted": 0}
    mock_redis = MagicMock()

    with (
        patch("app.worker.tasks.run_indexer", return_value=mock_result) as mock_run,
        patch("app.worker.tasks.get_sync_redis", return_value=mock_redis),
        patch("app.worker.tasks.get_settings") as mock_settings,
    ):
        mock_settings.return_value.codebase_path = "data/paperless-ngx"
        mock_settings.return_value.qdrant_url = "http://localhost:6333"

        index_codebase_incremental()

    mock_run.assert_called_once_with(
        repo_path="data/paperless-ngx",
        collection="codebase",
        qdrant_url="http://localhost:6333",
        full_reindex=False,
        dry_run=False,
        embed_fn=embed_batch_with_cache,
    )


def test_task_writes_success_status_to_redis() -> None:
    """On success, writes new/skipped/deleted counts and error=None to Redis."""
    from app.worker.tasks import index_codebase_incremental

    mock_result = {"new": 3, "skipped": 7, "deleted": 1}
    mock_redis = MagicMock()

    with (
        patch("app.worker.tasks.run_indexer", return_value=mock_result),
        patch("app.worker.tasks.get_sync_redis", return_value=mock_redis),
        patch("app.worker.tasks.get_settings") as mock_settings,
    ):
        mock_settings.return_value.codebase_path = "data/paperless-ngx"
        mock_settings.return_value.qdrant_url = "http://localhost:6333"

        index_codebase_incremental()

    mock_redis.setex.assert_called_once()
    key, ttl, payload = mock_redis.setex.call_args[0]
    assert key == "index:last_run"
    assert ttl == 86400
    data = json.loads(payload)
    assert data["new"] == 3
    assert data["skipped"] == 7
    assert data["deleted"] == 1
    assert data["error"] is None
    assert "timestamp" in data


def test_task_writes_error_status_and_reraises_on_failure() -> None:
    """On exception: writes error to Redis via finally AND re-raises."""
    from app.worker.tasks import index_codebase_incremental

    mock_redis = MagicMock()

    with (
        patch("app.worker.tasks.run_indexer", side_effect=RuntimeError("qdrant down")),
        patch("app.worker.tasks.get_sync_redis", return_value=mock_redis),
        patch("app.worker.tasks.get_settings") as mock_settings,
    ):
        mock_settings.return_value.codebase_path = "data/paperless-ngx"
        mock_settings.return_value.qdrant_url = "http://localhost:6333"

        with pytest.raises(RuntimeError, match="qdrant down"):
            index_codebase_incremental()

    # Redis must still be written even though the exception was raised
    mock_redis.setex.assert_called_once()
    _, _, payload = mock_redis.setex.call_args[0]
    data = json.loads(payload)
    assert data["error"] == "qdrant down"
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
cd "C:\Rohan\Enterprise AI Copilot\backend"
pytest tests/unit/test_celery_tasks.py -v
```

Expected: `ImportError: cannot import name 'index_codebase_incremental'`

- [ ] **Step 3: Create tasks.py**

Create `backend/app/worker/tasks.py`:

```python
"""Celery tasks for scheduled background indexing."""
import json
from datetime import UTC, datetime

import structlog

from app.config import get_settings
from app.rag.embed_cache import embed_batch_with_cache, get_sync_redis
from app.worker.celery_app import celery_app
from embeddings.index_codebase import run_indexer

logger = structlog.get_logger()


@celery_app.task(name="app.worker.tasks.index_codebase_incremental")
def index_codebase_incremental() -> None:
    """Run incremental codebase index, using embedding cache for unchanged chunks.

    Writes run metadata to Redis key 'index:last_run' regardless of outcome so
    GET /api/admin/index-status always reflects the last attempt.
    Re-raises exceptions so Celery can apply retry logic.
    """
    s = get_settings()
    status: dict[str, object] = {
        "timestamp": datetime.now(UTC).isoformat(),
        "new": 0,
        "skipped": 0,
        "deleted": 0,
        "error": None,
    }
    try:
        result = run_indexer(
            repo_path=s.codebase_path,
            collection="codebase",
            qdrant_url=s.qdrant_url,
            full_reindex=False,
            dry_run=False,
            embed_fn=embed_batch_with_cache,
        )
        status.update(
            new=result["new"],
            skipped=result["skipped"],
            deleted=result["deleted"],
        )
        logger.info("index_complete", **result)
    except Exception as exc:
        status["error"] = str(exc)
        logger.error("index_failed", error=str(exc))
        raise
    finally:
        get_sync_redis().setex("index:last_run", 86400, json.dumps(status))
```

- [ ] **Step 4: Run tests — verify 3 pass**

```bash
pytest tests/unit/test_celery_tasks.py -v
```

Expected: `3 passed`

- [ ] **Step 5: Run full unit suite — no regressions**

```bash
pytest tests/unit/ -v 2>&1 | tail -10
```

- [ ] **Step 6: Commit**

```bash
git add backend/app/worker/tasks.py backend/tests/unit/test_celery_tasks.py
git commit -m "[SPEC-20] add index_codebase_incremental Celery task

- Injects embed_batch_with_cache as embed_fn into run_indexer
- Writes index:last_run status to Redis in finally block (always runs)
- Re-raises exceptions for Celery retry support
- 3 unit tests passing"
```

---

## Task 6: `GET /api/admin/index-status` endpoint (TDD)

**Files:**
- Modify: `backend/app/api/routes/admin.py`
- Create: `backend/tests/unit/test_index_status.py`

**Context:** `admin.py` already has the audit-log route from SPEC-19.
The new endpoint reads `"index:last_run"` from Redis using the existing async
`get_cache_redis()` from `app.rag.cache`. Tests mock `get_cache_redis` at the
route module level: `patch("app.api.routes.admin.get_cache_redis")`.

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/unit/test_index_status.py`:

```python
"""Tests for SPEC-20: GET /api/admin/index-status endpoint."""
import json
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    from app.api.middleware.auth import get_current_user
    from app.main import app
    from app.models.auth import UserContext

    async def _stub_user() -> UserContext:
        return UserContext(
            user_id="test-user",
            scopes=["codebase:read"],
            raw_token="test-token",
        )

    app.dependency_overrides[get_current_user] = _stub_user
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.pop(get_current_user, None)


async def test_index_status_returns_ok_with_run_data(client: AsyncClient) -> None:
    """Returns status=ok and run metadata when Redis key exists."""
    status_data = {
        "timestamp": "2026-05-15T00:00:00+00:00",
        "new": 5,
        "skipped": 20,
        "deleted": 0,
        "error": None,
    }

    with patch("app.api.routes.admin.get_cache_redis") as mock_factory:
        mock_redis = AsyncMock()
        mock_redis.get.return_value = json.dumps(status_data).encode()
        mock_factory.return_value = mock_redis

        response = await client.get("/api/admin/index-status")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["new"] == 5
    assert data["skipped"] == 20
    assert data["timestamp"] == "2026-05-15T00:00:00+00:00"


async def test_index_status_returns_never_run_when_no_key(client: AsyncClient) -> None:
    """Returns status=never_run when Redis key does not exist."""
    with patch("app.api.routes.admin.get_cache_redis") as mock_factory:
        mock_redis = AsyncMock()
        mock_redis.get.return_value = None
        mock_factory.return_value = mock_redis

        response = await client.get("/api/admin/index-status")

    assert response.status_code == 200
    assert response.json() == {"status": "never_run"}
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
cd "C:\Rohan\Enterprise AI Copilot\backend"
pytest tests/unit/test_index_status.py -v
```

Expected: 404 — route not registered yet.

- [ ] **Step 3: Update admin.py**

Read `backend/app/api/routes/admin.py` to see its current content (has the audit-log route from SPEC-19), then replace it entirely with:

```python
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
```

- [ ] **Step 4: Run tests — verify 2 pass**

```bash
pytest tests/unit/test_index_status.py -v
```

Expected: `2 passed`

- [ ] **Step 5: Run full unit suite**

```bash
pytest tests/unit/ -v 2>&1 | tail -10
```

Expected: all tests pass (should now be ~145 total).

- [ ] **Step 6: Commit**

```bash
git add backend/app/api/routes/admin.py backend/tests/unit/test_index_status.py
git commit -m "[SPEC-20] add GET /api/admin/index-status endpoint

- Reads index:last_run from Redis (async get_cache_redis)
- Returns {status: ok, new, skipped, deleted, error, timestamp} or {status: never_run}
- Auth-protected via CurrentUser (same as audit-log)
- 2 endpoint tests passing"
```

---

## Task 7: Docker Compose additions

**Files:**
- Modify: `docker-compose.yml`

No TDD — Docker config is tested by running the services.

- [ ] **Step 1: Read docker-compose.yml**

Read `docker-compose.yml` to find the `services:` section and the end of the file.

- [ ] **Step 2: Add celery-worker and celery-beat services**

Add to the `services:` section of `docker-compose.yml`:

```yaml
  celery-worker:
    build: ./backend
    container_name: copilot-celery-worker
    command: celery -A app.worker.celery_app worker --loglevel=info
    volumes:
      - ./embeddings:/app/embeddings:ro
      - ./data/paperless-ngx:/data/paperless-ngx:ro
    env_file: .env
    environment:
      - CODEBASE_PATH=/data/paperless-ngx
    networks:
      - copilot-net
    depends_on:
      redis:
        condition: service_healthy
      qdrant:
        condition: service_healthy

  celery-beat:
    build: ./backend
    container_name: copilot-celery-beat
    command: celery -A app.worker.celery_app beat --loglevel=info
    volumes:
      - ./embeddings:/app/embeddings:ro
    env_file: .env
    networks:
      - copilot-net
    depends_on:
      - celery-worker
```

The worker mounts `./embeddings` read-only so `from embeddings.index_codebase import run_indexer`
is importable. `./data/paperless-ngx` is the codebase to be indexed.

- [ ] **Step 3: Commit**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
git add docker-compose.yml
git commit -m "[SPEC-20] add celery-worker and celery-beat Docker services

- Both use ./backend image; embeddings/ mounted read-only as volume
- Worker mounts data/paperless-ngx for indexing
- CODEBASE_PATH env var set to /data/paperless-ngx in container"
```

---

## Task 8: Pre-merge check + merge + README

- [ ] **Step 1: Run full backend unit test suite with coverage**

```bash
cd "C:\Rohan\Enterprise AI Copilot\backend"
pytest tests/unit/ -v --cov=app --cov-report=term-missing 2>&1 | tail -30
```

Expected: all tests pass (9 new: 4 embed_cache + 3 celery_tasks + 2 index_status).

- [ ] **Step 2: Run pre-merge check**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
bash scripts/pre-merge-check.sh
```

Expected: exit 0. Fix any ruff/mypy failures before continuing.

- [ ] **Step 3: Merge to main**

```bash
git checkout main
git merge spec/20-embedding-cache
```

- [ ] **Step 4: Update README specs table**

In `README.md`, change the SPEC-20 row from:
```
| SPEC-20 | Embedding Cache & Incremental Indexing | spec/20-embedding-cache | ⏳ Not Started |
```
to:
```
| SPEC-20 | Embedding Cache & Incremental Indexing | spec/20-embedding-cache | ✅ Complete |
```

- [ ] **Step 5: Append changelog entry**

Add to the bottom of the Changelog section:

```markdown
### SPEC-20 — Embedding Cache & Incremental Indexing (merged: 2026-05-15)
- Added backend/app/rag/embed_cache.py: Redis-backed embedding cache (embed_batch_with_cache)
- Added backend/app/worker/: Celery app + index_codebase_incremental task (30-min schedule)
- embed_fn injection into run_indexer — embeddings/index_codebase.py unchanged
- Added GET /api/admin/index-status (returns last run timestamp, counts, error)
- Docker: celery-worker + celery-beat services with embeddings/ volume mount
- Tests: 9 new unit tests, all passing
```

- [ ] **Step 6: Commit README**

```bash
git add README.md
git commit -m "[SPEC-20] update README: mark complete, add changelog entry"
```
