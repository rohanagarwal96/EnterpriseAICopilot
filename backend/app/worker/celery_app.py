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
