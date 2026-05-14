"""Unit tests for db/session.py URL conversion helper."""
from app.db.session import _async_url


def test_async_url_replaces_postgresql_scheme() -> None:
    url = "postgresql://user:pass@localhost:5432/mydb"
    assert _async_url(url) == "postgresql+asyncpg://user:pass@localhost:5432/mydb"


def test_async_url_leaves_already_async_url_unchanged() -> None:
    url = "postgresql+asyncpg://user:pass@localhost:5432/mydb"
    assert _async_url(url) == "postgresql+asyncpg://user:pass@localhost:5432/mydb"
