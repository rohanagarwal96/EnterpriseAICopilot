"""Tests for SPEC-20: index_codebase_incremental Celery task."""
import json
from pathlib import Path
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
        repo_path=Path("data/paperless-ngx"),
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

    mock_redis.setex.assert_called_once()
    _, _, payload = mock_redis.setex.call_args[0]
    data = json.loads(payload)
    assert data["error"] == "qdrant down"
