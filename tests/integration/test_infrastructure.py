"""Infrastructure integration tests.

Prerequisite: Docker services must be running and healthy.
Start them with: bash scripts/setup-local.sh

Run these tests with: pytest tests/integration/ -v -m integration
"""
import os

import docker
import psycopg2
import pytest
import redis
import requests


_DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://copilot:copilot_dev_password@localhost:5434/copilot",
)


@pytest.mark.integration
def test_qdrant_health() -> None:
    """Qdrant health endpoint returns HTTP 200."""
    response = requests.get("http://localhost:6333/healthz", timeout=5)
    assert response.status_code == 200


@pytest.mark.integration
def test_redis_ping() -> None:
    """Redis responds to PING."""
    client = redis.Redis(host="localhost", port=6379, socket_connect_timeout=5)
    assert client.ping() is True


@pytest.mark.integration
def test_postgres_select_one() -> None:
    """Postgres accepts a connection and returns a query result."""
    conn = psycopg2.connect(_DATABASE_URL, connect_timeout=5)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            result = cur.fetchone()
        assert result == (1,)
    finally:
        conn.close()


@pytest.mark.integration
def test_all_containers_healthy() -> None:
    """All three infrastructure containers report health status 'healthy'."""
    client = docker.from_env()
    for name in ("copilot-qdrant", "copilot-redis", "copilot-postgres"):
        container = client.containers.get(name)
        health = container.attrs["State"]["Health"]["Status"]
        assert health == "healthy", f"{name} is not healthy (status: {health!r})"
