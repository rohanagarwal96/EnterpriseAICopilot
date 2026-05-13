# SPEC-20: Embedding Cache & Incremental Indexing

## Goal
Add a scheduled background job that keeps the codebase index up to date without
requiring a full re-index on every query. Pre-computed embeddings are cached by
content hash. A Celery worker runs the incremental indexer on a schedule,
processing only files that have changed since the last run.

## Dependencies
- SPEC-04 (codebase indexer script — this spec converts it to a Celery task)
- SPEC-02 (Redis running — used as Celery broker)

## Scope
- Convert `embeddings/index_codebase.py` to a Celery task
- Celery worker setup with Redis as broker and result backend
- Scheduled task: run incremental index every 30 minutes via Celery Beat
- Embedding-level cache: store embedding vectors in Redis by content hash (avoid re-calling Azure OpenAI for unchanged chunks)
- Docker service for the Celery worker
- `GET /api/admin/index-status` endpoint returning last run time, chunks indexed, and errors

## Out of Scope
- Webhook-triggered indexing (future enhancement)
- Confluence or Jira indexing jobs (can be added as separate tasks later)
- Distributed Celery workers (single worker for dev)

## Acceptance Criteria
1. `docker-compose up -d celery-worker` starts the worker without error
2. The scheduled task runs every 30 minutes and logs completion
3. Re-indexing a repo with no changes results in 0 embedding API calls (cache hit)
4. Modifying one file and triggering a manual task results in only that file's embeddings being regenerated
5. `GET /api/admin/index-status` returns last run timestamp, files processed, chunks upserted, and any errors
6. `pytest tests/unit/test_celery_tasks.py -v` passes

## Technical Design

### Celery Setup (embeddings/celery_app.py)
```python
from celery import Celery
from celery.schedules import crontab
from app.config import get_settings

celery_app = Celery(
    "copilot",
    broker=get_settings().redis_url,
    backend=get_settings().redis_url,
)

celery_app.conf.beat_schedule = {
    "incremental-index-codebase": {
        "task": "embeddings.tasks.index_codebase_incremental",
        "schedule": crontab(minute="*/30"),
    }
}
```

### Celery Task (embeddings/tasks.py)
```python
from embeddings.celery_app import celery_app
from embeddings.index_codebase import run_incremental_index
from app.config import get_settings
import structlog

@celery_app.task(name="embeddings.tasks.index_codebase_incremental")
def index_codebase_incremental():
    log = structlog.get_logger()
    try:
        result = run_incremental_index(
            repo_path="data/paperless-ngx",
            qdrant_url=get_settings().qdrant_url,
        )
        # Store result in Redis for status endpoint
        redis_client.setex(
            "index:last_run",
            86400,
            json.dumps({
                "timestamp": datetime.utcnow().isoformat(),
                "files_processed": result.files_processed,
                "chunks_upserted": result.chunks_upserted,
                "errors": result.errors,
            })
        )
        log.info("index_complete", **result.__dict__)
    except Exception as e:
        log.error("index_failed", error=str(e))
        raise
```

### Embedding-Level Cache
Before calling Azure OpenAI to embed a chunk, check Redis:
```python
async def embed_with_cache(text: str) -> list[float]:
    cache_key = f"emb:{content_hash(text)}"
    cached = await redis_get(cache_key)
    if cached:
        return json.loads(cached)

    vector = await get_embeddings().aembed_query(text)

    await redis_set(cache_key, json.dumps(vector),
                    ttl=get_settings().embedding_cache_ttl_seconds)
    return vector
```

This is inserted into the chunker pipeline in `index_codebase.py` to replace
the direct `get_embeddings().aembed_query()` call.

### Docker Service
```yaml
celery-worker:
  build: .
  container_name: copilot-celery-worker
  command: celery -A embeddings.celery_app worker --loglevel=info
  volumes:
    - ./data/paperless-ngx:/data/paperless-ngx:ro
  environment:
    - REDIS_URL=redis://redis:6379/0
    - QDRANT_URL=http://qdrant:6333
    - AZURE_OPENAI_ENDPOINT=${AZURE_OPENAI_ENDPOINT}
    - AZURE_OPENAI_API_KEY=${AZURE_OPENAI_API_KEY}
    - AZURE_OPENAI_EMBEDDING_DEPLOYMENT=${AZURE_OPENAI_EMBEDDING_DEPLOYMENT}
    - AZURE_OPENAI_API_VERSION=${AZURE_OPENAI_API_VERSION}
  networks:
    - copilot-net
  depends_on:
    redis:
      condition: service_healthy
    qdrant:
      condition: service_healthy

celery-beat:
  build: .
  container_name: copilot-celery-beat
  command: celery -A embeddings.celery_app beat --loglevel=info
  networks:
    - copilot-net
  depends_on:
    - celery-worker
```

### Admin Status Endpoint
```python
@router.get("/admin/index-status")
async def index_status(user: UserContext = CurrentUser):
    raw = redis_client.get("index:last_run")
    if not raw:
        return {"status": "never_run"}
    return {"status": "ok", **json.loads(raw)}
```

## Test Plan

`tests/unit/test_celery_tasks.py`:
- Assert `embed_with_cache` returns cached vector on second call (mocked Redis)
- Assert `embed_with_cache` calls embedding API on cache miss
- Assert `index_codebase_incremental` writes status to Redis on success
- Assert task catches exceptions and re-raises (for Celery retry logic)

## Files Created / Modified
```
embeddings/
├── celery_app.py       (new)
├── tasks.py            (new)
└── index_codebase.py   (updated — embed_with_cache replaces direct embed call)
backend/
└── app/
    └── api/
        └── routes/
            └── admin.py    (updated — index-status endpoint added)
docker-compose.yml          (updated — celery-worker and celery-beat services)
requirements.txt            (updated — celery[redis])
```
