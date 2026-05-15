# SPEC-20 Design: Embedding Cache & Incremental Indexing

**Date:** 2026-05-15
**Spec:** SPEC-20
**Status:** Approved

---

## Goal

Keep the codebase Qdrant index up to date without re-embedding unchanged content.
Add a Redis-backed embedding cache (`embed_batch_with_cache`) that skips Azure
OpenAI API calls for content whose vector is already stored. Wrap the existing
incremental indexer as a Celery task that runs every 30 minutes. Expose run
metadata via `GET /api/admin/index-status`.

---

## Approach

Approach A: All new code lives in `backend/`. `embed_batch_with_cache` is injected
into `run_indexer` via the existing `embed_fn` parameter — `embeddings/index_codebase.py`
is not modified. The Celery worker Docker service mounts `./embeddings` as a
read-only volume so it can import `run_indexer` without any Dockerfile changes.

---

## Module Structure

```
backend/
├── app/
│   ├── rag/
│   │   └── embed_cache.py          new — embed_batch_with_cache, get_sync_redis
│   ├── worker/
│   │   ├── __init__.py             new
│   │   ├── celery_app.py           new — Celery singleton + beat schedule
│   │   └── tasks.py                new — index_codebase_incremental task
│   ├── api/routes/
│   │   └── admin.py                modified — add GET /api/admin/index-status
│   └── config.py                   modified — add codebase_path setting
├── requirements.txt                modified — add celery[redis]>=5.3
└── tests/unit/
    ├── test_embed_cache.py          new — 4 unit tests
    ├── test_index_status.py         new — 2 tests for index-status endpoint
    └── test_celery_tasks.py         new — 3 tests for task behaviour
docker-compose.yml                   modified — add celery-worker, celery-beat
```

`embeddings/index_codebase.py` is **not modified**. The task injects
`embed_batch_with_cache` via the existing `embed_fn=None` parameter.

---

## `embed_cache.py` — new (`backend/app/rag/embed_cache.py`)

```python
"""Sync embedding cache: checks Redis by content hash before calling Azure OpenAI."""
import json
from typing import Any

import redis

from app.config import get_settings
from app.embeddings import get_embeddings
from embeddings.utils import content_hash

_sync_redis: redis.Redis | None = None  # type: ignore[type-arg]


def get_sync_redis() -> redis.Redis:  # type: ignore[type-arg]
    """Return module-level sync Redis client (lazy init)."""
    global _sync_redis
    if _sync_redis is None:
        _sync_redis = redis.Redis.from_url(get_settings().redis_url)
    return _sync_redis


def embed_batch_with_cache(texts: list[str]) -> list[list[float]]:
    """Return embedding vectors, using Redis cache to skip unchanged chunks.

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

**Cache key:** `emb:<16-char hex hash of text content>`
**TTL:** `embedding_cache_ttl_seconds` (default 86400, already in settings)
**Client:** Sync `redis.Redis` singleton — separate from the async client in
`cache.py`. This is correct: the Celery worker is a sync process; FastAPI is async.

---

## `celery_app.py` — new (`backend/app/worker/celery_app.py`)

```python
"""Celery application singleton with beat schedule."""
from celery import Celery
from celery.schedules import crontab

from app.config import get_settings


def _make_celery() -> Celery:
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

---

## `tasks.py` — new (`backend/app/worker/tasks.py`)

```python
"""Celery tasks for background indexing."""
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
    """Run incremental codebase index, skipping unchanged chunks via embedding cache.

    Writes run metadata to Redis key 'index:last_run' regardless of outcome.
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

The `finally` block guarantees the status key is written even when the task
fails, so the admin endpoint always reflects the last attempt.

---

## `config.py` change

Add one field to `Settings`:

```python
codebase_path: str = "data/paperless-ngx"
```

Also add `CODEBASE_PATH` to `.env.example` with description.

---

## `admin.py` change — add index-status route

```python
import json

from app.rag.cache import get_cache_redis

@router.get("/admin/index-status")
async def index_status(user: UserContext = CurrentUser) -> dict[str, object]:
    """Return last incremental index run metadata (timestamp, counts, error)."""
    redis = get_cache_redis()
    raw = await redis.get("index:last_run")
    if not raw:
        return {"status": "never_run"}
    data: dict[str, object] = json.loads(raw)
    return {"status": "ok", **data}
```

Uses the existing async Redis client — same Redis instance as the task's sync
client; both read/write the same `index:last_run` key.

---

## Docker Compose additions

```yaml
celery-worker:
  build: ./backend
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
  command: celery -A app.worker.celery_app beat --loglevel=info
  env_file: .env
  networks:
    - copilot-net
  depends_on:
    - celery-worker
```

`embeddings/` is mounted read-only so `run_indexer` is importable inside the
container without any Dockerfile changes.

---

## `requirements.txt` addition

```
celery[redis]>=5.3
```

---

## Testing

### `tests/unit/test_embed_cache.py` — 4 tests

| # | Assertion |
|---|-----------|
| 1 | Cache hit: `embed_batch_with_cache` returns vector from Redis; `embed_documents` not called |
| 2 | Cache miss: `embed_batch_with_cache` calls `embed_documents`, stores result in Redis with correct TTL |
| 3 | Partial hit: only uncached texts are sent to the embedding API; cached texts are returned directly |
| 4 | Cache key format: each text produces key `emb:<content_hash(text)>` |

### `tests/unit/test_index_status.py` — 2 tests

| # | Assertion |
|---|-----------|
| 1 | `GET /api/admin/index-status` with seeded `index:last_run` key returns `{"status": "ok", "new": ..., ...}` |
| 2 | `GET /api/admin/index-status` with no Redis key returns `{"status": "never_run"}` |

### `tests/unit/test_celery_tasks.py` — 3 tests

| # | Assertion |
|---|-----------|
| 1 | `index_codebase_incremental` calls `run_indexer` with `embed_fn=embed_batch_with_cache` and correct settings |
| 2 | On success: writes `index:last_run` to Redis with `new`, `skipped`, `deleted`, `error=None` |
| 3 | On `run_indexer` exception: writes error status to Redis AND re-raises the exception |

---

## Out of Scope

- Webhook-triggered indexing
- Confluence or Jira indexing jobs
- Distributed Celery workers (single worker for dev)
- Async Celery tasks (sync is correct for a blocking indexer)
