# SPEC-02 Local Development Environment — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete the Docker Compose infrastructure so qdrant, redis, and postgres start with a single command and pass health checks; add setup/reset scripts, repo-root venv, and integration tests; unskip the previously-deferred generate_dev_token tests.

**Architecture:** Repo-root `.venv` activated in `pre-merge-check.sh`; `requirements-dev.txt` at root installs all test/script deps; Docker Compose services get health checks and a shared bridge network; integration tests guard-gated in `pre-merge-check.sh` (skipped when Docker not healthy); `generate_dev_token.py` tests unskipped now that `python-jose` is installed.

**Tech Stack:** Docker Compose v2, Python 3.12 venv, pytest, requests, docker SDK, psycopg2-binary, redis-py, python-jose, python-dotenv

---

## File Map

| File | Action | Responsibility |
|---|---|---|
| `.gitignore` | Modify | Add `.venv/` entry |
| `requirements-dev.txt` | Create | Root dev/test dependencies |
| `.venv/` | Create | Repo-root Python virtual environment |
| `docker-compose.yml` | Modify | Add healthchecks, network, env-var postgres creds, port 6334, redis_data vol |
| `.env.example` | Modify | Add POSTGRES_USER/PASSWORD/DB; update DATABASE_URL |
| `.env` | Create (gitignored) | Local dev values for Docker Compose and tests |
| `backend/db/init.sql` | Create | Empty placeholder for Postgres container mount |
| `scripts/setup-local.sh` | Create | One-command local setup |
| `scripts/reset-local.sh` | Create | Tear down volumes and containers |
| `scripts/pre-merge-check.sh` | Modify | Activate venv; add Docker health guard for integration tests |
| `tests/test_generate_token.py` | Modify | Remove skip decorators; fix JWT_SECRET test to use empty-string sentinel |
| `tests/integration/__init__.py` | Create | Package marker |
| `tests/integration/conftest.py` | Create | Register `integration` pytest marker |
| `tests/integration/test_infrastructure.py` | Create | Four health-check tests against live Docker services |

---

## Task 1: Create Spec Branch

**Files:** none (git operations only)

- [ ] **Step 1: Ensure on main with a clean state**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
git checkout main
git status
```

Expected: `On branch main`, nothing to commit.

- [ ] **Step 2: Create and switch to spec branch**

```bash
git checkout -b spec/02-local-dev-env
git branch
```

Expected: `* spec/02-local-dev-env`

---

## Task 2: Update .gitignore and Create requirements-dev.txt

**Files:**
- Modify: `.gitignore`
- Create: `requirements-dev.txt`

- [ ] **Step 1: Add `.venv/` to .gitignore**

Read `.gitignore`, then add `.venv/` immediately after `venv/`:

```gitignore
.venv/
```

The full updated block should read:
```gitignore
.venv/
venv/
env/
```

- [ ] **Step 2: Verify .venv/ is now gitignored**

```bash
mkdir -p .venv
git check-ignore -v .venv
rmdir .venv
```

Expected: `.gitignore:NN:.venv/ .venv`

- [ ] **Step 3: Create `requirements-dev.txt`**

```
requests>=2.31
docker>=7.0
psycopg2-binary>=2.9
redis>=5.0
python-jose[cryptography]>=3.3
python-dotenv>=1.0
```

- [ ] **Step 4: Commit**

```bash
git add .gitignore requirements-dev.txt
git commit -m "$(cat <<'EOF'
[SPEC-02] add .venv gitignore entry and requirements-dev.txt

- .venv/ added to .gitignore alongside existing venv/ entry
- requirements-dev.txt: requests, docker, psycopg2-binary, redis, python-jose, python-dotenv
EOF
)"
```

---

## Task 3: Create Python Venv and Install Dependencies

**Files:** `.venv/` (gitignored, not committed)

- [ ] **Step 1: Create the venv**

```bash
python -m venv .venv
```

Expected: `.venv/` directory created.

- [ ] **Step 2: Install requirements-dev.txt into the venv**

```bash
.venv/Scripts/pip install -r requirements-dev.txt
```

Expected: packages install without error. Final line: `Successfully installed ...`

- [ ] **Step 3: Verify key packages are available**

```bash
.venv/Scripts/python -c "import requests, docker, psycopg2, redis; from jose import jwt; from dotenv import load_dotenv; print('all ok')"
```

Expected: `all ok`

---

## Task 4: Fix tests/test_generate_token.py

**Files:**
- Modify: `tests/test_generate_token.py`

The three tests are currently skipped. Two changes needed:
1. Remove all three `@pytest.mark.skip` decorators
2. Fix `test_exits_nonzero_when_jwt_secret_missing`: the current implementation removes `JWT_SECRET` from the env dict, but `load_dotenv()` in the script searches upward from the script's location and would find `.env` at the repo root, re-adding `JWT_SECRET`. Fix: pass `JWT_SECRET=""` (empty string) instead of removing the key — `not ""` is `True`, so the script still exits 1.

- [ ] **Step 1: Write the updated `tests/test_generate_token.py`**

Complete file content:

```python
"""Tests for scripts/generate_dev_token.py."""
import os
import subprocess
import sys

import pytest


SCRIPT = "scripts/generate_dev_token.py"
_VALID_SECRET = "a-test-secret-that-is-at-least-32-chars-long"


def _env_with(**overrides: str) -> dict[str, str]:
    """Return os.environ merged with overrides."""
    return {**os.environ, **overrides}


def test_exits_zero_with_valid_env() -> None:
    result = subprocess.run(
        [sys.executable, SCRIPT],
        capture_output=True,
        text=True,
        env=_env_with(
            JWT_SECRET=_VALID_SECRET,
            JWT_TEST_USER_ID="dev-user-001",
            JWT_TEST_USER_SCOPES="codebase:read,confluence:read,jira:read",
            JWT_ALGORITHM="HS256",
        ),
    )
    assert result.returncode == 0
    assert result.stdout.strip() != ""


def test_output_is_valid_jwt_with_correct_claims() -> None:
    from jose import jwt  # noqa: PLC0415  # type: ignore[import-untyped]

    result = subprocess.run(
        [sys.executable, SCRIPT],
        capture_output=True,
        text=True,
        env=_env_with(
            JWT_SECRET=_VALID_SECRET,
            JWT_TEST_USER_ID="dev-user-001",
            JWT_TEST_USER_SCOPES="codebase:read,confluence:read",
            JWT_ALGORITHM="HS256",
        ),
    )
    assert result.returncode == 0
    token = result.stdout.strip()
    payload = jwt.decode(token, _VALID_SECRET, algorithms=["HS256"])
    assert payload["sub"] == "dev-user-001"
    assert "codebase:read" in payload["scopes"]


def test_exits_nonzero_when_jwt_secret_missing() -> None:
    # Pass JWT_SECRET="" (empty string) rather than removing the key.
    # load_dotenv() in the script searches upward from the script's location
    # and would find .env at the repo root, re-adding JWT_SECRET if the key
    # were absent. An empty string is falsy: `not ""` is True, so the script
    # still exits 1 with the expected error message.
    result = subprocess.run(
        [sys.executable, SCRIPT],
        capture_output=True,
        text=True,
        env=_env_with(JWT_SECRET=""),
    )
    assert result.returncode != 0
    assert "JWT_SECRET" in result.stderr
```

- [ ] **Step 2: Run the tests to verify they FAIL (venv is active but python-jose is installed — they should PASS now)**

```bash
.venv/Scripts/python -m pytest tests/test_generate_token.py -v
```

Expected: **3 passed** (python-jose is installed from Task 3).

If any fail, debug before continuing.

- [ ] **Step 3: Commit**

```bash
git add tests/test_generate_token.py
git commit -m "$(cat <<'EOF'
[SPEC-02] unskip generate_dev_token tests; fix JWT_SECRET sentinel

- remove @pytest.mark.skip decorators (python-jose now installed)
- test_exits_nonzero_when_jwt_secret_missing: use JWT_SECRET="" instead of
  removing the key, preventing load_dotenv() from re-adding it from .env
- all 3 tests passing
EOF
)"
```

---

## Task 5: TDD — Write Integration Tests (Step 1: Failing)

**Files:**
- Create: `tests/integration/__init__.py`
- Create: `tests/integration/conftest.py`
- Create: `tests/integration/test_infrastructure.py`

- [ ] **Step 1: Create `tests/integration/__init__.py`**

Empty file (0 bytes).

- [ ] **Step 2: Create `tests/integration/conftest.py`**

```python
"""Integration test configuration."""
import pytest


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "integration: requires Docker services running (run bash scripts/setup-local.sh first)",
    )
```

- [ ] **Step 3: Create `tests/integration/test_infrastructure.py`**

```python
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
    "postgresql://copilot:copilot_dev_password@localhost:5432/copilot",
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
```

- [ ] **Step 4: Run the tests — verify they FAIL (Docker not yet configured)**

```bash
.venv/Scripts/python -m pytest tests/integration/ -v -m integration
```

Expected: tests fail with connection errors (containers not yet running or not healthy).

---

## Task 6: Update docker-compose.yml

**Files:**
- Modify: `docker-compose.yml`

Replace the entire file with this content (preserving all commented-out app services):

- [ ] **Step 1: Write the complete updated `docker-compose.yml`**

```yaml
version: '3.9'

# Infrastructure services — start with: docker compose up -d qdrant redis postgres --wait
# Application services are commented out — Dockerfiles added in their spec:
#   backend: SPEC-07, frontend: SPEC-22
#   mcp-codebase: SPEC-10, mcp-confluence: SPEC-11, mcp-jira: SPEC-12

networks:
  copilot-net:
    driver: bridge

volumes:
  qdrant_data:
  redis_data:
  postgres_data:

services:
  qdrant:
    image: qdrant/qdrant:latest
    container_name: copilot-qdrant
    ports:
      - "6333:6333"
      - "6334:6334"
    volumes:
      - qdrant_data:/qdrant/storage
    networks:
      - copilot-net
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:6333/healthz"]
      interval: 10s
      timeout: 5s
      retries: 5

  redis:
    image: redis:7-alpine
    container_name: copilot-redis
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data
    networks:
      - copilot-net
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 5

  postgres:
    image: postgres:15
    container_name: copilot-postgres
    ports:
      - "5432:5432"
    environment:
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: ${POSTGRES_DB}
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./backend/db/init.sql:/docker-entrypoint-initdb.d/init.sql
    networks:
      - copilot-net
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER}"]
      interval: 10s
      timeout: 5s
      retries: 5

  # backend:                          # Dockerfile added in SPEC-07
  #   build: ./backend
  #   ports:
  #     - "8000:8000"
  #   depends_on: [qdrant, redis, postgres]
  #   env_file: .env
  #   networks: [copilot-net]

  # frontend:                         # Dockerfile added in SPEC-22
  #   build: ./frontend
  #   ports:
  #     - "3000:3000"
  #   depends_on: [backend]
  #   networks: [copilot-net]

  # mcp-codebase:                     # Dockerfile added in SPEC-10
  #   build: ./mcp-servers/codebase
  #   ports:
  #     - "8001:8001"
  #   env_file: .env
  #   networks: [copilot-net]

  # mcp-confluence:                   # Dockerfile added in SPEC-11
  #   build: ./mcp-servers/confluence
  #   ports:
  #     - "8002:8002"
  #   env_file: .env
  #   networks: [copilot-net]

  # mcp-jira:                         # Dockerfile added in SPEC-12
  #   build: ./mcp-servers/jira
  #   ports:
  #     - "8003:8003"
  #   env_file: .env
  #   networks: [copilot-net]
```

---

## Task 7: Update .env.example and Create Local .env

**Files:**
- Modify: `.env.example`
- Create: `.env` (gitignored — never commit)

- [ ] **Step 1: Update `.env.example` — replace the DATABASE_URL line with four new vars**

Find and replace the existing Infrastructure section. The new content for that section:

```bash
# --- Infrastructure ---
# Qdrant vector database URL (Docker service on local dev)
QDRANT_URL=http://localhost:6333
# Redis connection URL (Docker service on local dev)
REDIS_URL=redis://localhost:6379/0
# PostgreSQL credentials (used by Docker Compose and the app)
POSTGRES_USER=copilot
POSTGRES_PASSWORD=copilot_dev_password
POSTGRES_DB=copilot
# PostgreSQL connection URL (built from the three vars above)
DATABASE_URL=postgresql://copilot:copilot_dev_password@localhost:5432/copilot
```

The old single `DATABASE_URL=postgresql://user:pass@localhost:5432/copilot` line is replaced.

- [ ] **Step 2: Create `.env` for local testing**

Create `.env` at repo root with these minimum values (this is the file Docker Compose and generate_dev_token.py use):

```bash
# Local dev environment — DO NOT COMMIT
POSTGRES_USER=copilot
POSTGRES_PASSWORD=copilot_dev_password
POSTGRES_DB=copilot
DATABASE_URL=postgresql://copilot:copilot_dev_password@localhost:5432/copilot
JWT_SECRET=local-dev-secret-key-minimum-32-chars-long
JWT_ALGORITHM=HS256
JWT_TEST_USER_ID=dev-user-001
JWT_TEST_USER_SCOPES=codebase:read,confluence:read,jira:read
```

- [ ] **Step 3: Verify .env is gitignored**

```bash
git check-ignore -v .env
```

Expected: `.gitignore:2:.env .env`

- [ ] **Step 4: Commit .env.example (NOT .env)**

```bash
git add .env.example
git add docker-compose.yml
git add backend/db/init.sql 2>/dev/null || true
git commit -m "$(cat <<'EOF'
[SPEC-02] update docker-compose.yml with healthchecks and shared network

- add copilot-net bridge network; all infra services join it
- add container_name to each service for Docker SDK inspection
- qdrant: add port 6334 (gRPC), healthcheck via curl /healthz
- redis: add redis_data volume, healthcheck via redis-cli ping
- postgres: env vars from .env (POSTGRES_USER/PASSWORD/DB), init.sql mount,
  healthcheck via pg_isready
- commented-out app services: add networks: [copilot-net] for when enabled
- .env.example: add POSTGRES_USER/PASSWORD/DB; update DATABASE_URL
EOF
)"
```

---

## Task 8: Create backend/db/init.sql

**Files:**
- Create: `backend/db/init.sql`

- [ ] **Step 1: Create `backend/db/` directory and empty `init.sql`**

```bash
mkdir -p backend/db
touch backend/db/init.sql
```

- [ ] **Step 2: Verify the file exists and is empty**

```bash
ls -la backend/db/init.sql
wc -c backend/db/init.sql
```

Expected: file exists, 0 bytes (or 1 if touch adds a newline — that's fine).

- [ ] **Step 3: Commit**

```bash
git add backend/db/init.sql
git commit -m "$(cat <<'EOF'
[SPEC-02] add backend/db/init.sql placeholder for Postgres container mount

- empty file; required for ./backend/db/init.sql:/docker-entrypoint-initdb.d/init.sql mount
- schema created in SPEC-07
EOF
)"
```

---

## Task 9: Start Docker Services and Verify Integration Tests Pass (TDD Step 3)

- [ ] **Step 1: Start infrastructure services and wait for health checks**

```bash
docker compose up -d qdrant redis postgres --wait
```

Expected: containers start, health checks pass, command exits 0.
This may take 30–60 seconds on first run (image pull).

- [ ] **Step 2: Verify containers are healthy**

```bash
docker compose ps
```

Expected: qdrant, redis, postgres all show `(healthy)` in STATUS column.

- [ ] **Step 3: Run integration tests — verify they PASS**

```bash
.venv/Scripts/python -m pytest tests/integration/ -v -m integration
```

Expected:
```
PASSED tests/integration/test_infrastructure.py::test_qdrant_health
PASSED tests/integration/test_infrastructure.py::test_redis_ping
PASSED tests/integration/test_infrastructure.py::test_postgres_select_one
PASSED tests/integration/test_infrastructure.py::test_all_containers_healthy
4 passed
```

- [ ] **Step 4: Commit integration tests**

```bash
git add tests/integration/
git commit -m "$(cat <<'EOF'
[SPEC-02] add infrastructure integration tests — all 4 passing

- test_qdrant_health: GET /healthz returns 200
- test_redis_ping: redis-py ping returns True
- test_postgres_select_one: psycopg2 SELECT 1 succeeds
- test_all_containers_healthy: Docker SDK health status check
- conftest.py registers 'integration' marker
EOF
)"
```

---

## Task 10: Create setup-local.sh and reset-local.sh

**Files:**
- Create: `scripts/setup-local.sh`
- Create: `scripts/reset-local.sh`

- [ ] **Step 1: Create `scripts/setup-local.sh`**

```bash
#!/usr/bin/env bash
# One-command local setup. Run with: bash scripts/setup-local.sh
# Requires: Docker, Python 3.x
set -e

echo "=== Setting up local environment ==="

# Ensure .env exists
if [ ! -f .env ]; then
  cp .env.example .env
  echo ""
  echo "Created .env from .env.example."
  echo "Fill in your values (JWT_SECRET, Azure OpenAI keys, etc.) then re-run."
  echo ""
  exit 1
fi

# Create Python venv if not present
if [ ! -d .venv ]; then
  echo "--- Creating Python venv ---"
  python -m venv .venv
fi

# Install dev dependencies into venv
echo "--- Installing Python dev dependencies ---"
.venv/Scripts/pip install -r requirements-dev.txt --quiet

# Pull Docker images
echo "--- Pulling Docker images ---"
docker compose pull qdrant redis postgres

# Start services and wait for health checks
echo "--- Starting infrastructure services (waiting for health checks) ---"
docker compose up -d qdrant redis postgres --wait

echo ""
echo "=== Local environment ready ==="
echo "  Qdrant dashboard: http://localhost:6333/dashboard"
echo "  Redis:            localhost:6379"
echo "  Postgres:         localhost:5432"
echo ""
echo "Generate a dev JWT token:"
echo "  python scripts/generate_dev_token.py"
```

- [ ] **Step 2: Create `scripts/reset-local.sh`**

```bash
#!/usr/bin/env bash
# Tear down all containers and volumes. Run with: bash scripts/reset-local.sh
# WARNING: All local data (Qdrant vectors, Redis cache, Postgres DB) will be lost.
set -e

echo "=== Resetting local environment (all data will be lost) ==="
docker compose down -v --remove-orphans
echo "=== Reset complete ==="
```

- [ ] **Step 3: Make both scripts executable**

```bash
chmod +x scripts/setup-local.sh scripts/reset-local.sh
```

- [ ] **Step 4: Test setup-local.sh (services already running — should be idempotent)**

```bash
bash scripts/setup-local.sh
```

Expected: runs without error, ends with `=== Local environment ready ===`

- [ ] **Step 5: Test reset-local.sh + re-run setup (acceptance criteria 6 & 7)**

```bash
bash scripts/reset-local.sh
docker compose ps
```

Expected after reset: no running containers for qdrant/redis/postgres.

```bash
bash scripts/setup-local.sh
docker compose ps
```

Expected: containers restart and become healthy (acceptance criterion 7).

- [ ] **Step 6: Commit**

```bash
git add scripts/setup-local.sh scripts/reset-local.sh
git commit -m "$(cat <<'EOF'
[SPEC-02] add setup-local.sh and reset-local.sh

- setup-local.sh: creates .venv, installs requirements-dev.txt, pulls images,
  starts qdrant/redis/postgres with --wait for health checks
- reset-local.sh: docker compose down -v --remove-orphans
- both idempotent: re-running setup after reset produces clean healthy state
EOF
)"
```

---

## Task 11: Update scripts/pre-merge-check.sh

**Files:**
- Modify: `scripts/pre-merge-check.sh`

Replace the entire file:

- [ ] **Step 1: Write the updated `scripts/pre-merge-check.sh`**

```bash
#!/usr/bin/env bash
# Pre-merge safety check. Run with: bash scripts/pre-merge-check.sh
# Requires: Git Bash on Windows, or any bash-compatible shell.
# Run bash scripts/setup-local.sh first to create .venv and start Docker services.
set -e

echo "=== Pre-merge check ==="

# Activate Python venv (Windows Git Bash path; falls back to Linux/Mac path)
if [ -f .venv/Scripts/activate ]; then
  # shellcheck disable=SC1091
  source .venv/Scripts/activate
elif [ -f .venv/bin/activate ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
else
  echo "WARNING: .venv not found — run bash scripts/setup-local.sh first"
fi

echo "--- Backend: lint ---"
(cd backend && python -m ruff check .)

echo "--- Backend: typecheck ---"
(cd backend && python -m mypy app/)

echo "--- Backend: tests ---"
(cd backend && python -m pytest tests/ -v)

echo "--- Unit tests ---"
python -m pytest tests/test_pre_merge_check.py tests/test_generate_token.py -v

echo "--- Integration tests ---"
_all_healthy=true
for _svc in copilot-qdrant copilot-redis copilot-postgres; do
  _status=$(docker inspect --format='{{.State.Health.Status}}' "$_svc" 2>/dev/null || echo "missing")
  if [ "$_status" != "healthy" ]; then
    _all_healthy=false
    break
  fi
done
if [ "$_all_healthy" = "true" ]; then
  python -m pytest tests/integration/ -v -m integration
else
  echo "WARNING: Docker services not all healthy — skipping integration tests"
  echo "         Run 'bash scripts/setup-local.sh' to start Docker services"
fi

# SPEC-02: npm install required before frontend checks can run.
# Uncomment these lines after running: cd frontend && npm install
# echo "--- Frontend: lint ---"
# (cd frontend && npm run lint)
# echo "--- Frontend: typecheck ---"
# (cd frontend && npm run typecheck)
# echo "--- Frontend: tests ---"
# (cd frontend && npm run test -- --run)

echo "=== All checks passed ==="
```

- [ ] **Step 2: Keep the script executable**

```bash
chmod +x scripts/pre-merge-check.sh
```

- [ ] **Step 3: Run the updated pre-merge-check.sh**

```bash
bash scripts/pre-merge-check.sh
echo "Exit code: $?"
```

Expected:
- Backend lint/typecheck/tests pass
- Unit tests: `test_pre_merge_check.py` (2 passed), `test_generate_token.py` (3 passed)
- Integration tests: 4 passed (Docker services are healthy from Task 9)
- Final line: `=== All checks passed ===`
- Exit code: 0

- [ ] **Step 4: Commit**

```bash
git add scripts/pre-merge-check.sh
git commit -m "$(cat <<'EOF'
[SPEC-02] update pre-merge-check.sh: venv activation, integration test guard

- source .venv/Scripts/activate (Windows) or .venv/bin/activate (Linux/Mac)
- run unit tests explicitly: test_pre_merge_check.py, test_generate_token.py
- integration test guard: run if all 3 containers healthy, skip with warning if not
- health check uses docker inspect --format='{{.State.Health.Status}}'
EOF
)"
```

---

## Task 12: Verify All Acceptance Criteria

- [ ] **Criterion 1: setup-local.sh completes without error**

Already verified in Task 10. Document: ✅

- [ ] **Criterion 2: docker compose ps shows all three healthy**

```bash
docker compose ps
```

Expected: qdrant, redis, postgres all show `(healthy)`.

- [ ] **Criterion 3: curl returns 200**

```bash
curl -s -o /dev/null -w "%{http_code}" http://localhost:6333/healthz
```

Expected: `200`

- [ ] **Criterion 4: Redis responds to PING**

`redis-cli` may not be installed locally. Verify via integration test (already passed) or:

```bash
.venv/Scripts/python -c "import redis; r=redis.Redis(); print(r.ping())"
```

Expected: `True`

- [ ] **Criterion 5: Postgres accepts SELECT 1**

`psql` may not be installed locally. Verify via integration test (already passed) or:

```bash
.venv/Scripts/python -c "import psycopg2, os; c=psycopg2.connect(os.getenv('DATABASE_URL','postgresql://copilot:copilot_dev_password@localhost:5432/copilot')); cur=c.cursor(); cur.execute('SELECT 1'); print(cur.fetchone())"
```

Expected: `(1,)`

- [ ] **Criterion 6: reset-local.sh tears down cleanly**

Already verified in Task 10, Step 5. Document: ✅

- [ ] **Criterion 7: Re-running setup after reset produces clean state**

Already verified in Task 10, Step 5. Document: ✅ (services became healthy again)

---

## Task 13: Commit to Spec Branch and Merge to Main

- [ ] **Step 1: Run pre-merge-check.sh one final time**

```bash
bash scripts/pre-merge-check.sh
echo "Exit code: $?"
```

Expected: `=== All checks passed ===`, exit 0.

- [ ] **Step 2: Verify nothing unstaged**

```bash
git status
```

Expected: `nothing to commit, working tree clean`

- [ ] **Step 3: Switch to main and merge**

```bash
git checkout main
git merge spec/02-local-dev-env
```

Expected: fast-forward merge, no conflicts.

- [ ] **Step 4: Update README.md — Specs Status table**

In `README.md`, make two changes:

Change SPEC-01 row (already complete, stays ✅):
```
| SPEC-01 | Repository & Project Structure | spec/01-repo-structure | ✅ Complete |
```

Change SPEC-02 row from `⏳ Not Started` to `✅ Complete`:
```
| SPEC-02 | Local Development Environment | spec/02-local-dev-env | ✅ Complete |
```

- [ ] **Step 5: Append to Changelog section in README.md**

Add at the bottom of the Changelog section:

```markdown
### SPEC-02 — Local Development Environment (merged: 2026-05-13)
- Updated docker-compose.yml: healthchecks on all three infra services, copilot-net bridge network, container names, redis_data volume, postgres env-var credentials, init.sql mount
- Added scripts/setup-local.sh (venv creation, image pull, service start with --wait)
- Added scripts/reset-local.sh (docker compose down -v)
- Added requirements-dev.txt and repo-root .venv (requests, docker, psycopg2, redis, python-jose, python-dotenv)
- Updated pre-merge-check.sh: venv activation, Docker health guard for integration tests
- Added tests/integration/test_infrastructure.py: 4 tests, all passing
- Unskipped tests/test_generate_token.py: 3 tests now passing
- Tests: 9 passing (3 token + 2 pre-merge + 4 integration), 1 backend placeholder
```

- [ ] **Step 6: Commit README update to main**

```bash
git add README.md
git commit -m "$(cat <<'EOF'
[SPEC-02] mark complete in README after merge

- SPEC-02 status: ⏳ Not Started → ✅ Complete
- changelog entry added
EOF
)"
```

- [ ] **Step 7: Verify final git log**

```bash
git log --oneline -6
```

Expected: SPEC-02 merge commit and README update at the top.

---

## Self-Review Checklist

- [x] **Spec coverage:** All 7 acceptance criteria have tasks. Criteria 4 and 5 (redis-cli, psql) note that CLI tools may not be installed locally and provide Python fallback verification.
- [x] **Placeholder scan:** No TBDs. All file contents are complete.
- [x] **Type consistency:** `pytest.Config` used in `conftest.py` — correct for pytest ≥ 6.0 (installed: 9.0.3). `docker.from_env()` returns `docker.DockerClient`. `redis.Redis()` constructor. All consistent.
- [x] **JWT_SECRET sentinel fix:** `test_exits_nonzero_when_jwt_secret_missing` uses `JWT_SECRET=""` (empty string is falsy) — prevents load_dotenv() from re-adding it from `.env`. Explained in task comment.
- [x] **Docker wait flag:** `docker compose up -d qdrant redis postgres --wait` — correct v2 flag for waiting for health checks (NOT `docker-compose wait` which waits for exit).
- [x] **Venv path:** `.venv/Scripts/activate` (Windows Git Bash) with fallback to `.venv/bin/activate` (Linux/Mac).
- [x] **Health check guard:** uses `docker inspect --format='{{.State.Health.Status}}'` per container name — more reliable than `docker compose ps --status=healthy` which filters by container run state, not health sub-state.
- [x] **.env not committed:** Task 7 only stages `.env.example` and `docker-compose.yml`; `.env` is gitignored.
