"""
Integration tests for the production Docker Compose stack.

Prerequisites: production stack must be running before executing:
    docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d

Run with:
    pytest tests/integration/test_production_compose.py -v
"""
import json
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).parent.parent.parent
COMPOSE_FILES: list[str] = ["-f", "docker-compose.yml", "-f", "docker-compose.prod.yml"]

_PROD_STACK_RUNNING = False
try:
    # Check that copilot-frontend is healthy AND bound to the prod port (3001).
    # The dev stack maps the frontend to port 3000; the prod stack maps it to 3001.
    _result = subprocess.run(
        ["docker", "inspect",
         "--format={{.State.Health.Status}} {{range .NetworkSettings.Ports}}{{range .}}{{.HostPort}} {{end}}{{end}}",
         "copilot-frontend"],
        capture_output=True, text=True, timeout=5,
    )
    _out = _result.stdout.strip()
    _PROD_STACK_RUNNING = _out.startswith("healthy") and "3001" in _out
except Exception:
    pass

prod_stack_required = pytest.mark.skipif(
    not _PROD_STACK_RUNNING,
    reason="Production Docker Compose stack not running — start it with: "
           "docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d",
)


def _compose_ps_q(service: str) -> str:
    result = subprocess.run(
        ["docker", "compose", *COMPOSE_FILES, "ps", "-q", service],
        capture_output=True,
        text=True,
        check=True,
        cwd=str(REPO_ROOT),
    )
    container_id = result.stdout.strip()
    assert container_id, f"No running container for service: {service}"
    return container_id


def _docker_inspect(container_id: str) -> dict[str, Any]:
    result = subprocess.run(
        ["docker", "inspect", container_id],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)[0]  # type: ignore[no-any-return]


@pytest.mark.integration
@prod_stack_required
def test_all_services_healthy() -> None:
    """All application services pass their Docker health checks."""
    services = ["backend", "frontend", "mcp-codebase", "mcp-confluence", "mcp-jira"]
    for service in services:
        container_id = _compose_ps_q(service)
        data = _docker_inspect(container_id)
        health = data["State"].get("Health")
        assert health is not None, f"{service}: no HEALTHCHECK configured on this container"
        status = health["Status"]
        assert status == "healthy", (
            f"{service} health status: '{status}' (expected: 'healthy')"
        )


# Port 3001 is the host-side mapping; Nginx listens on port 80 inside the container.
# docker-compose.prod.yml sets: ports: ["3001:80"] (avoids conflict with Vite dev port 3000)

@pytest.mark.integration
@prod_stack_required
def test_frontend_served_by_nginx() -> None:
    """Frontend Server header must be nginx, not the Vite dev server."""
    with urllib.request.urlopen("http://localhost:3001", timeout=10) as response:
        server_header = response.headers.get("Server", "")
    assert "nginx" in server_header.lower(), (
        f"Expected 'nginx' in Server header, got: '{server_header}'"
    )


@pytest.mark.integration
@prod_stack_required
def test_frontend_returns_react_app() -> None:
    """Frontend returns HTTP 200 with a built React HTML page."""
    try:
        with urllib.request.urlopen("http://localhost:3001", timeout=10) as response:
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        raise AssertionError(f"Expected HTTP 200, got {exc.code}") from exc
    assert "<!doctype html>" in body.lower(), (
        "Response does not contain <!DOCTYPE html> — Vite may still be running"
    )


@pytest.mark.integration
@prod_stack_required
def test_langsmith_tracing_disabled_in_prod() -> None:
    """LANGSMITH_TRACING must equal 'false' in the backend container environment."""
    container_id = _compose_ps_q("backend")
    data = _docker_inspect(container_id)
    env_vars: list[str] = data["Config"]["Env"]
    env_map = dict(var.split("=", 1) for var in env_vars if "=" in var)
    value = env_map.get("LANGSMITH_TRACING", "NOT_SET")
    assert value.lower() == "false", (
        f"Expected LANGSMITH_TRACING=false, got: '{value}'"
    )
