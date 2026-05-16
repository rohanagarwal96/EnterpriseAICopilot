# SPEC-27: Docker Production Compose Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce production-ready Docker Compose overrides and multi-stage Dockerfiles for all services — no bind mounts, Nginx for the frontend, resource limits on every service, and health checks verified against a running prod stack.

**Architecture:** `docker-compose.prod.yml` is a pure override file always used as `-f docker-compose.yml -f docker-compose.prod.yml`. Each service gets a separate `Dockerfile.prod` with a two-stage build (builder + slim runtime). Celery worker and beat reuse `backend/Dockerfile.prod` with a command override. All integration tests run against the live prod stack.

**Tech Stack:** Docker Compose v2 (`docker compose`, not `docker-compose`), Python 3.11-slim, node:20-alpine, nginx:alpine, pytest for integration tests.

---

## File Map

| File | Action | Responsibility |
|------|--------|---------------|
| `docker-compose.prod.yml` | Modify (replace stub) | Resource limits, prod Dockerfiles, LANGSMITH_TRACING=false |
| `backend/Dockerfile.prod` | Create | Multi-stage Python build, uvicorn 2 workers |
| `frontend/Dockerfile.prod` | Create | Multi-stage node build + nginx runtime |
| `frontend/nginx.conf` | Create | SPA routing + `/api/` reverse proxy |
| `mcp-servers/codebase/Dockerfile.prod` | Create | Multi-stage Python, port 8001 |
| `mcp-servers/confluence/Dockerfile.prod` | Create | Multi-stage Python, port 8002 |
| `mcp-servers/jira/Dockerfile.prod` | Create | Multi-stage Python, port 8003 |
| `scripts/build-all.sh` | Create | Builds all 5 images with git SHA tag |
| `scripts/push-all.sh` | Create | Pushes to ACR_NAME registry |
| `tests/integration/test_production_compose.py` | Create | 4 integration tests for prod stack |

---

## Task 1: Create branch and integration test scaffold

**Files:**
- Create: `tests/integration/test_production_compose.py`

- [ ] **Step 1: Create the spec branch**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
git checkout main
git pull origin main 2>/dev/null || true
git checkout -b spec/27-docker-production
```

Expected: branch `spec/27-docker-production` checked out.

- [ ] **Step 2: Create the integration test file**

Create `tests/integration/test_production_compose.py`:

```python
"""
Integration tests for the production Docker Compose stack.

Prerequisites: production stack must be running before executing:
    docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d

Run with:
    pytest tests/integration/test_production_compose.py -v
"""
import json
import subprocess
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).parent.parent.parent
COMPOSE_FILES = ["-f", "docker-compose.yml", "-f", "docker-compose.prod.yml"]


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


def test_all_services_healthy() -> None:
    """All application services pass their Docker health checks."""
    services = ["backend", "frontend", "mcp-codebase", "mcp-confluence", "mcp-jira"]
    for service in services:
        container_id = _compose_ps_q(service)
        data = _docker_inspect(container_id)
        status = data["State"]["Health"]["Status"]
        assert status == "healthy", (
            f"{service} health status: '{status}' (expected: 'healthy')"
        )


def test_frontend_served_by_nginx() -> None:
    """Frontend Server header must be nginx, not the Vite dev server."""
    with urllib.request.urlopen("http://localhost:3000") as response:
        server_header = response.headers.get("Server", "")
    assert "nginx" in server_header.lower(), (
        f"Expected 'nginx' in Server header, got: '{server_header}'"
    )


def test_frontend_returns_react_app() -> None:
    """Frontend returns HTTP 200 with a built React HTML page."""
    with urllib.request.urlopen("http://localhost:3000") as response:
        assert response.status == 200
        body = response.read().decode("utf-8")
    assert "<!doctype html>" in body.lower(), (
        "Response does not contain <!DOCTYPE html> — Vite may still be running"
    )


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
```

- [ ] **Step 3: Run the test to confirm it fails (stack is not up yet)**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
.venv/Scripts/python -m pytest tests/integration/test_production_compose.py -v
```

Expected: all 4 tests FAIL with `CalledProcessError` or `AssertionError` — the prod stack is not running yet.

- [ ] **Step 4: Commit the test file**

```bash
git add tests/integration/test_production_compose.py
git commit -m "[SPEC-27] add failing production compose integration tests"
```

---

## Task 2: Write docker-compose.prod.yml

**Files:**
- Modify: `docker-compose.prod.yml`

- [ ] **Step 1: Replace the stub with the full override**

Overwrite `docker-compose.prod.yml` with:

```yaml
version: '3.9'

services:
  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile.prod
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
    environment:
      LANGSMITH_TRACING: "false"
    deploy:
      resources:
        limits:
          cpus: '1.0'
          memory: 1G

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile.prod
    ports:
      - "3000:80"
    deploy:
      resources:
        limits:
          cpus: '0.5'
          memory: 256M

  mcp-codebase:
    build:
      context: ./mcp-servers/codebase
      dockerfile: Dockerfile.prod
    volumes:
      - codebase_data:/data/paperless-ngx:ro
    deploy:
      resources:
        limits:
          cpus: '0.5'
          memory: 512M

  mcp-confluence:
    build:
      context: ./mcp-servers/confluence
      dockerfile: Dockerfile.prod
    deploy:
      resources:
        limits:
          cpus: '0.5'
          memory: 256M

  mcp-jira:
    build:
      context: ./mcp-servers/jira
      dockerfile: Dockerfile.prod
    deploy:
      resources:
        limits:
          cpus: '0.5'
          memory: 256M

  celery-worker:
    build:
      context: ./backend
      dockerfile: Dockerfile.prod
    environment:
      LANGSMITH_TRACING: "false"
    deploy:
      resources:
        limits:
          cpus: '0.5'
          memory: 512M

  celery-beat:
    build:
      context: ./backend
      dockerfile: Dockerfile.prod
    environment:
      LANGSMITH_TRACING: "false"
    deploy:
      resources:
        limits:
          cpus: '0.25'
          memory: 256M

  qdrant:
    deploy:
      resources:
        limits:
          cpus: '1.0'
          memory: 2G

  redis:
    command: redis-server --maxmemory 256mb --maxmemory-policy allkeys-lru
    deploy:
      resources:
        limits:
          cpus: '0.5'
          memory: 256M

  postgres:
    deploy:
      resources:
        limits:
          cpus: '0.5'
          memory: 512M

volumes:
  codebase_data:
```

- [ ] **Step 2: Validate the merged compose config**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
docker compose -f docker-compose.yml -f docker-compose.prod.yml config --quiet
```

Expected: exits 0 with no errors. If there are YAML errors, fix them before continuing.

- [ ] **Step 3: Commit**

```bash
git add docker-compose.prod.yml
git commit -m "[SPEC-27] add docker-compose.prod.yml with resource limits and prod Dockerfiles"
```

---

## Task 3: backend/Dockerfile.prod

**Files:**
- Create: `backend/Dockerfile.prod`

- [ ] **Step 1: Create the multi-stage production Dockerfile**

Create `backend/Dockerfile.prod`:

```dockerfile
# syntax=docker/dockerfile:1

# Stage 1: install dependencies into a virtual environment
FROM python:3.11-slim AS builder
WORKDIR /app
RUN python -m venv /venv
ENV PATH="/venv/bin:$PATH"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Stage 2: lean runtime image — no build tools, no test deps
FROM python:3.11-slim AS runtime
COPY --from=builder /venv /venv
ENV PATH="/venv/bin:$PATH"
WORKDIR /app
COPY app/ ./app/
HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
```

- [ ] **Step 2: Build and verify the image**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
docker build -f backend/Dockerfile.prod -t copilot-backend:test backend/
```

Expected: build succeeds. If it fails due to missing packages, check that `requirements.txt` lists all runtime dependencies.

- [ ] **Step 3: Verify image size is under 500MB**

```bash
docker image inspect copilot-backend:test --format='{{.Size}}' | awk '{printf "%.0f MB\n", $1/1048576}'
```

Expected: output is a number under 500 (e.g. `320 MB`). If over 500MB, check that test/dev packages (pytest, mypy, ruff) are in a separate dev-requirements.txt and not in the base requirements.txt.

- [ ] **Step 4: Commit**

```bash
git add backend/Dockerfile.prod
git commit -m "[SPEC-27] add backend multi-stage Dockerfile.prod"
```

---

## Task 4: frontend/Dockerfile.prod and nginx.conf

**Files:**
- Create: `frontend/Dockerfile.prod`
- Create: `frontend/nginx.conf`

- [ ] **Step 1: Create the Nginx config**

Create `frontend/nginx.conf`:

```nginx
server {
    listen 80;

    location /api/ {
        proxy_pass http://backend:8000/api/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 120s;
    }

    location / {
        root /usr/share/nginx/html;
        try_files $uri $uri/ /index.html;
    }
}
```

- [ ] **Step 2: Create the multi-stage frontend Dockerfile**

Create `frontend/Dockerfile.prod`:

```dockerfile
# syntax=docker/dockerfile:1

# Stage 1: build the React app
FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

# Stage 2: serve with Nginx
FROM nginx:alpine AS runtime
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
  CMD wget -qO- http://localhost:80 || exit 1
EXPOSE 80
```

- [ ] **Step 3: Build and verify**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
docker build -f frontend/Dockerfile.prod -t copilot-frontend:test frontend/
```

Expected: build succeeds. `npm run build` produces `/app/dist`.

- [ ] **Step 4: Verify image size and Nginx**

```bash
docker image inspect copilot-frontend:test --format='{{.Size}}' | awk '{printf "%.0f MB\n", $1/1048576}'
docker run --rm -d -p 3001:80 --name test-frontend copilot-frontend:test
sleep 3
curl -s -I http://localhost:3001 | grep -i server
docker stop test-frontend
```

Expected: size under 100MB. `Server: nginx` in headers.

- [ ] **Step 5: Commit**

```bash
git add frontend/Dockerfile.prod frontend/nginx.conf
git commit -m "[SPEC-27] add frontend multi-stage Dockerfile.prod and nginx.conf"
```

---

## Task 5: MCP server Dockerfile.prod files

**Files:**
- Create: `mcp-servers/codebase/Dockerfile.prod`
- Create: `mcp-servers/confluence/Dockerfile.prod`
- Create: `mcp-servers/jira/Dockerfile.prod`

- [ ] **Step 1: Create mcp-servers/codebase/Dockerfile.prod**

```dockerfile
# syntax=docker/dockerfile:1

FROM python:3.11-slim AS builder
WORKDIR /app
RUN python -m venv /venv
ENV PATH="/venv/bin:$PATH"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

FROM python:3.11-slim AS runtime
COPY --from=builder /venv /venv
ENV PATH="/venv/bin:$PATH"
WORKDIR /app
COPY . .
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8001/health')" || exit 1
EXPOSE 8001
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001", "--workers", "1"]
```

- [ ] **Step 2: Create mcp-servers/confluence/Dockerfile.prod**

```dockerfile
# syntax=docker/dockerfile:1

FROM python:3.11-slim AS builder
WORKDIR /app
RUN python -m venv /venv
ENV PATH="/venv/bin:$PATH"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

FROM python:3.11-slim AS runtime
COPY --from=builder /venv /venv
ENV PATH="/venv/bin:$PATH"
WORKDIR /app
COPY . .
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8002/health')" || exit 1
EXPOSE 8002
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8002", "--workers", "1"]
```

- [ ] **Step 3: Create mcp-servers/jira/Dockerfile.prod**

```dockerfile
# syntax=docker/dockerfile:1

FROM python:3.11-slim AS builder
WORKDIR /app
RUN python -m venv /venv
ENV PATH="/venv/bin:$PATH"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

FROM python:3.11-slim AS runtime
COPY --from=builder /venv /venv
ENV PATH="/venv/bin:$PATH"
WORKDIR /app
COPY . .
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8003/health')" || exit 1
EXPOSE 8003
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8003", "--workers", "1"]
```

- [ ] **Step 4: Build all three and verify sizes**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
docker build -f mcp-servers/codebase/Dockerfile.prod -t copilot-mcp-codebase:test mcp-servers/codebase/
docker build -f mcp-servers/confluence/Dockerfile.prod -t copilot-mcp-confluence:test mcp-servers/confluence/
docker build -f mcp-servers/jira/Dockerfile.prod -t copilot-mcp-jira:test mcp-servers/jira/
docker image inspect copilot-mcp-codebase:test --format='{{.Size}}' | awk '{printf "codebase: %.0f MB\n", $1/1048576}'
docker image inspect copilot-mcp-confluence:test --format='{{.Size}}' | awk '{printf "confluence: %.0f MB\n", $1/1048576}'
docker image inspect copilot-mcp-jira:test --format='{{.Size}}' | awk '{printf "jira: %.0f MB\n", $1/1048576}'
```

Expected: all three build successfully, all under 500MB.

- [ ] **Step 5: Commit**

```bash
git add mcp-servers/codebase/Dockerfile.prod mcp-servers/confluence/Dockerfile.prod mcp-servers/jira/Dockerfile.prod
git commit -m "[SPEC-27] add MCP server production Dockerfiles (codebase, confluence, jira)"
```

---

## Task 6: Build and push scripts

**Files:**
- Create: `scripts/build-all.sh`
- Create: `scripts/push-all.sh`

- [ ] **Step 1: Create scripts/build-all.sh**

```bash
#!/usr/bin/env bash
set -euo pipefail

GIT_SHA=$(git rev-parse --short HEAD)
echo "Building production images — tag: ${GIT_SHA}"
echo ""

build_image() {
  local name=$1
  local context=$2
  local dockerfile="${context}/Dockerfile.prod"
  echo "==> copilot-${name}:${GIT_SHA}"
  docker build -f "${dockerfile}" \
    -t "copilot-${name}:${GIT_SHA}" \
    -t "copilot-${name}:latest" \
    "${context}"
  SIZE=$(docker image inspect "copilot-${name}:${GIT_SHA}" \
    --format='{{.Size}}' | awk '{printf "%.0f MB", $1/1048576}')
  echo "    size: ${SIZE}"
  echo ""
}

build_image backend        ./backend
build_image frontend       ./frontend
build_image mcp-codebase   ./mcp-servers/codebase
build_image mcp-confluence ./mcp-servers/confluence
build_image mcp-jira       ./mcp-servers/jira

echo "=== Build complete. Image summary ==="
docker images --format "table {{.Repository}}\t{{.Tag}}\t{{.Size}}" \
  | grep -E "^copilot-.*${GIT_SHA}"
echo ""
echo "All images must be < 500MB."
```

- [ ] **Step 2: Create scripts/push-all.sh**

```bash
#!/usr/bin/env bash
set -euo pipefail

if [[ -z "${ACR_NAME:-}" ]]; then
  echo "ERROR: ACR_NAME environment variable is not set."
  echo "Usage: ACR_NAME=myregistry.azurecr.io bash scripts/push-all.sh"
  exit 1
fi

GIT_SHA=$(git rev-parse --short HEAD)
SERVICES=(backend frontend mcp-codebase mcp-confluence mcp-jira)

echo "Pushing to ${ACR_NAME} — tag: ${GIT_SHA}"
echo ""

for service in "${SERVICES[@]}"; do
  local_sha="copilot-${service}:${GIT_SHA}"
  local_latest="copilot-${service}:latest"
  remote_sha="${ACR_NAME}/copilot-${service}:${GIT_SHA}"
  remote_latest="${ACR_NAME}/copilot-${service}:latest"

  echo "==> ${service}"
  docker tag "${local_sha}"     "${remote_sha}"
  docker tag "${local_latest}"  "${remote_latest}"
  docker push "${remote_sha}"
  docker push "${remote_latest}"
  echo ""
done

echo "=== All images pushed to ${ACR_NAME} ==="
```

- [ ] **Step 3: Make scripts executable**

```bash
chmod +x scripts/build-all.sh scripts/push-all.sh
```

- [ ] **Step 4: Run build-all.sh and verify all images are under 500MB**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
bash scripts/build-all.sh
```

Expected: all 5 images build successfully. Size summary shows all images under 500MB. If any image exceeds 500MB, open its `requirements.txt` and check for heavy dev-only packages (pytest, mypy, ruff, jupyter) that should be moved to a separate dev requirements file.

- [ ] **Step 5: Commit**

```bash
git add scripts/build-all.sh scripts/push-all.sh
git commit -m "[SPEC-27] add build-all.sh and push-all.sh for image management"
```

---

## Task 7: Start production stack and verify acceptance criteria

- [ ] **Step 1: Tear down any existing dev stack**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
docker compose down --remove-orphans 2>/dev/null || true
```

- [ ] **Step 2: Start the production stack**

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

Expected: all containers start without error. If a service fails to start, check its logs:
```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml logs <service-name>
```

- [ ] **Step 3: Wait for all health checks to pass (up to 60 seconds)**

```bash
for i in $(seq 1 12); do
  STATUS=$(docker compose -f docker-compose.yml -f docker-compose.prod.yml ps --format json \
    | python -c "import sys,json; rows=json.load(sys.stdin); \
      unhealthy=[r['Service'] for r in rows if r.get('Health','') not in ('healthy','')]; \
      print(' '.join(unhealthy) if unhealthy else 'ALL_HEALTHY')")
  echo "Attempt ${i}/12: ${STATUS}"
  [[ "${STATUS}" == "ALL_HEALTHY" ]] && break
  sleep 5
done
```

Expected: `ALL_HEALTHY` within 12 attempts (60 seconds).

- [ ] **Step 4: Verify frontend is served by Nginx**

```bash
curl -s -I http://localhost:3000 | grep -i server
```

Expected output contains: `Server: nginx`

If it shows `Server: Vite` or no Server header, the frontend container is not using the prod Dockerfile. Check:
```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml ps frontend
```

- [ ] **Step 5: Run the integration tests**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
.venv/Scripts/python -m pytest tests/integration/test_production_compose.py -v
```

Expected: **4 tests PASS**. If any fail:

- `test_all_services_healthy` fails → check `docker compose logs <failing-service>`
- `test_frontend_served_by_nginx` fails → frontend is using wrong Dockerfile; verify `docker compose config` shows `dockerfile: Dockerfile.prod` for frontend
- `test_langsmith_tracing_disabled_in_prod` fails → ensure `LANGSMITH_TRACING: "false"` is in docker-compose.prod.yml backend environment section

- [ ] **Step 6: Verify image sizes with docker images**

```bash
docker images --format "table {{.Repository}}\t{{.Tag}}\t{{.Size}}" | grep copilot
```

Expected: all 5 `copilot-*` images listed, all under 500MB.

- [ ] **Step 7: Verify resource limits are applied (Docker Compose v2)**

```bash
docker stats --no-stream --format "table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}"
```

Confirm containers are running. Resource limits appear in `docker inspect`:
```bash
docker inspect $(docker compose -f docker-compose.yml -f docker-compose.prod.yml ps -q backend) \
  --format='Memory limit: {{.HostConfig.Memory}} CPU: {{.HostConfig.NanoCpus}}'
```

Expected: Memory limit is non-zero (1073741824 for 1G), CPU is non-zero.

- [ ] **Step 8: Commit (no new files — this task is verification only)**

```bash
git commit --allow-empty -m "[SPEC-27] verified prod stack: all health checks pass, nginx confirmed, images < 500MB"
```

---

## Task 8: Pre-merge check, merge to main, and README update

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Tear down the prod stack**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
docker compose -f docker-compose.yml -f docker-compose.prod.yml down
```

- [ ] **Step 2: Run the pre-merge check**

```bash
bash scripts/pre-merge-check.sh
```

Expected: all checks pass. Fix any failures before proceeding.

Common issues:
- Ruff or mypy errors in `tests/integration/test_production_compose.py` → fix type annotations
- If integration tests run as part of the check and the prod stack is down → the check script gates integration tests on running containers, so this should be skipped automatically

- [ ] **Step 3: Merge to main**

```bash
git checkout main
git merge spec/27-docker-production
```

- [ ] **Step 4: Update README.md — Specs Status table**

In `README.md`, find the SPEC-27 row and change:
- Status: `⏳ Not Started` → `✅ Complete`
- Branch: `spec/27-docker-production`

- [ ] **Step 5: Update README.md — Changelog**

Append at the bottom of the Changelog section:

```
### SPEC-27 — Docker Production Compose (merged: 2026-05-16)
- Added docker-compose.prod.yml with resource limits for all 10 services
- Multi-stage Dockerfile.prod for backend, frontend, and all 3 MCP servers
- Frontend served by nginx:alpine (not Vite dev server); nginx.conf with SPA routing and /api/ proxy
- Celery worker and beat included in production compose with LANGSMITH_TRACING=false
- codebase_data named volume replaces bind mount for mcp-codebase
- scripts/build-all.sh and scripts/push-all.sh for image management
- Integration test suite: 4 tests verifying health checks, nginx, and prod env vars
- All 5 images verified < 500MB
```

- [ ] **Step 6: Commit README and push**

```bash
git add README.md
git commit -m "[SPEC-27] update README: mark complete, add changelog entry"
git push origin main 2>/dev/null || echo "No remote configured — push skipped"
```
