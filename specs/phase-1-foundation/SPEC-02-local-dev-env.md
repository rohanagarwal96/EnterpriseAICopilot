# SPEC-02: Local Development Environment

## Goal
Produce a fully working local development environment where all services start
with a single `docker-compose up -d` and every service passes its health check.
After this spec any agent or developer can run the stack locally without manual
configuration beyond copying `.env.example` to `.env` and filling in values.

## Dependencies
- SPEC-01 (repo structure, docker-compose scaffold, `.env.example`)

## Scope
- Complete `docker-compose.yml` with working service definitions for all infrastructure
- `qdrant` vector DB: official image, persistent volume, health check
- `redis`: official image, persistent volume, health check
- `postgres`: official image, persistent volume, init script, health check
- Shared Docker network (`copilot-net`) connecting all services
- `.env.example` updated with any new variables discovered during this spec
- `scripts/setup-local.sh` — one-command local setup (copies `.env.example`, pulls images, starts services)
- `scripts/reset-local.sh` — tears down volumes and containers for a clean slate
- Verified that Qdrant UI is reachable at `http://localhost:6333/dashboard`
- Verified that Postgres accepts connections on port 5432

## Out of Scope
- Application service containers (backend, frontend, MCP servers — those belong to each service spec)
- Database schema creation (SPEC-07 and SPEC-09)
- Embedding index population (SPEC-04)
- Production Docker Compose (SPEC-27)

## Acceptance Criteria
1. `bash scripts/setup-local.sh` completes without error on a clean machine with Docker installed
2. `docker-compose ps` shows `qdrant`, `redis`, and `postgres` all in `healthy` state
3. `curl http://localhost:6333/healthz` returns HTTP 200
4. `redis-cli -u redis://localhost:6379 ping` returns `PONG`
5. `psql $DATABASE_URL -c "SELECT 1"` returns successfully
6. `bash scripts/reset-local.sh` brings all containers down and removes volumes cleanly
7. Re-running `bash scripts/setup-local.sh` after reset produces a clean working state

## Technical Design

### docker-compose.yml (complete infrastructure section)

```yaml
version: "3.9"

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
```

### scripts/setup-local.sh
```bash
#!/usr/bin/env bash
set -e

echo "=== Setting up local environment ==="

# Copy .env if not already present
if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env from .env.example — fill in your values before continuing."
  exit 1
fi

echo "--- Pulling Docker images ---"
docker-compose pull qdrant redis postgres

echo "--- Starting infrastructure services ---"
docker-compose up -d qdrant redis postgres

echo "--- Waiting for health checks ---"
docker-compose wait qdrant redis postgres

echo "=== Local environment ready ==="
echo "  Qdrant:   http://localhost:6333/dashboard"
echo "  Redis:    localhost:6379"
echo "  Postgres: localhost:5432"
```

### scripts/reset-local.sh
```bash
#!/usr/bin/env bash
set -e
echo "=== Resetting local environment (all data will be lost) ==="
docker-compose down -v --remove-orphans
echo "=== Reset complete ==="
```

### New .env variables to add
```bash
POSTGRES_USER=copilot
POSTGRES_PASSWORD=copilot_dev_password
POSTGRES_DB=copilot
DATABASE_URL=postgresql://copilot:copilot_dev_password@localhost:5432/copilot
```

### backend/db/init.sql
Empty file at this stage — schema created in SPEC-07. File must exist for the
Postgres container mount to succeed.

## Test Plan

`tests/integration/test_infrastructure.py`:
- Assert Qdrant health endpoint returns 200
- Assert Redis responds to PING
- Assert Postgres accepts a SELECT 1 query
- Assert all three containers are in healthy state via Docker SDK

These tests only run when `docker-compose up -d` has been executed first.
Document this prerequisite in the test file header.

## Files Created / Modified
```
docker-compose.yml                  (updated — infrastructure services complete)
.env.example                        (updated — Postgres vars added)
scripts/
├── setup-local.sh                  (new)
└── reset-local.sh                  (new)
backend/
└── db/
    └── init.sql                    (new — empty placeholder)
tests/
└── integration/
    └── test_infrastructure.py      (new)
```
