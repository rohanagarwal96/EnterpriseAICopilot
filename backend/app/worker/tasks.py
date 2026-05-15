"""Celery tasks for scheduled background indexing."""
import json
from datetime import UTC, datetime
from pathlib import Path

import structlog
from embeddings.index_codebase import run_indexer

from app.config import get_settings
from app.rag.embed_cache import embed_batch_with_cache, get_sync_redis
from app.worker.celery_app import celery_app

logger = structlog.get_logger()


@celery_app.task(name="app.worker.tasks.index_codebase_incremental")  # type: ignore[untyped-decorator]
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
            repo_path=Path(s.codebase_path),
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
