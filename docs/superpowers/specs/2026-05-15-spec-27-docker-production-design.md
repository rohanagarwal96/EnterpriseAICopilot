# SPEC-27: Docker Production Compose — Design

**Date:** 2026-05-15
**Status:** Approved

---

## Goal

Produce production-ready Docker Compose overrides and multi-stage Dockerfiles for all services. Hardens the dev stack: no bind mounts, no Vite dev server, proper resource limits, health checks on every service, and secrets via environment variables only.

---

## Dependencies

- All feature and enterprise layer specs complete (SPEC-01 through SPEC-25)
- All services have working dev Dockerfiles

---

## Scope

- `docker-compose.prod.yml` — pure override file, combined with `docker-compose.yml`
- `backend/Dockerfile.prod` — multi-stage Python build, uvicorn with 2 workers
- `frontend/Dockerfile.prod` — multi-stage node build + nginx:alpine runtime
- `frontend/nginx.conf` — SPA routing + `/api/` reverse proxy
- `mcp-servers/{codebase,confluence,jira}/Dockerfile.prod` — identical multi-stage pattern
- `scripts/build-all.sh` — builds all 5 images tagged with git SHA
- `scripts/push-all.sh` — pushes to Azure Container Registry (reads `ACR_NAME` env var)
- `tests/integration/test_production_compose.py` — 4 integration tests

## Out of Scope

- Kubernetes manifests
- CI/CD pipeline
- Azure Container Apps deployment (SPEC-26)
- SSL certificate provisioning

---

## Approach

**Separate `Dockerfile.prod` per service.** Dev and prod builds are completely independent files. `docker-compose.prod.yml` overrides the `build.dockerfile` key per service. Zero risk of accidentally breaking dev builds. Matches what operators expect when reading the repo.

---

## Architecture

### `docker-compose.prod.yml` — pure override

Always used as: `docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d`

Overrides per service:

| Service | Key changes from dev |
|---------|---------------------|
| `backend` | `Dockerfile.prod`, 2 uvicorn workers, CPU 1.0 / RAM 1G limits, `LANGSMITH_TRACING=false` |
| `frontend` | `Dockerfile.prod` (nginx), CPU 0.5 / RAM 256M, port 3000→80 |
| `mcp-codebase` | `Dockerfile.prod`, bind mount removed → `codebase_data` named volume, CPU 0.5 / RAM 512M |
| `mcp-confluence` | `Dockerfile.prod`, CPU 0.5 / RAM 256M |
| `mcp-jira` | `Dockerfile.prod`, CPU 0.5 / RAM 256M |
| `celery-worker` | `Dockerfile.prod` (same backend image), CPU 0.5 / RAM 512M, `LANGSMITH_TRACING=false` |
| `celery-beat` | `Dockerfile.prod` (same backend image), CPU 0.25 / RAM 256M, `LANGSMITH_TRACING=false` |
| `qdrant` | CPU 1.0 / RAM 2G limits |
| `redis` | `maxmemory 256mb` command, CPU 0.5 / RAM 256M |
| `postgres` | CPU 0.5 / RAM 512M |

Additional prod-only additions:
- Named volume `codebase_data` declared at top level
- No bind mounts on any service
- `LANGSMITH_TRACING=false` on all Python services

### Production Dockerfiles

**`backend/Dockerfile.prod`**
```
Stage 1 — builder: python:3.11-slim
  COPY requirements.txt → pip install --no-cache-dir -r requirements.txt --target /install

Stage 2 — runtime: python:3.11-slim
  COPY --from=builder /install → /usr/local/lib/python3.11/site-packages
  COPY app/ → /app/app/
  HEALTHCHECK: curl -f http://localhost:8000/health (30s interval, 20s start period)
  CMD: uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
```

Celery worker and beat reuse this image — `docker-compose.prod.yml` overrides `command` only.

**`frontend/Dockerfile.prod`**
```
Stage 1 — builder: node:20-alpine
  COPY package*.json → npm ci
  COPY src/ public/ index.html vite.config.ts tsconfig*.json tailwind.config.js postcss.config.js → /app/
  RUN npm run build → /app/dist

Stage 2 — runtime: nginx:alpine
  COPY --from=builder /app/dist → /usr/share/nginx/html
  COPY nginx.conf → /etc/nginx/conf.d/default.conf
  HEALTHCHECK: wget -qO- http://localhost:80 (30s interval, 10s start period)
  EXPOSE 80
```

**`mcp-servers/{codebase,confluence,jira}/Dockerfile.prod`** — identical pattern:
```
Stage 1 — builder: python:3.11-slim
  pip install into /install

Stage 2 — runtime: python:3.11-slim
  COPY /install + app source
  HEALTHCHECK: curl -f http://localhost:800{1,2,3}/health
  CMD: uvicorn main:app --host 0.0.0.0 --port 800{1,2,3} --workers 1
```

### `frontend/nginx.conf`

```nginx
server {
    listen 80;

    location /api/ {
        proxy_pass http://backend:8000/api/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    location / {
        root /usr/share/nginx/html;
        try_files $uri $uri/ /index.html;
    }
}
```

SPA routing: all unknown paths fall back to `index.html` for React Router.
API proxy: `/api/` forwarded to backend container on internal Docker network.

### Build & Push Scripts

**`scripts/build-all.sh`**
- `GIT_SHA=$(git rev-parse --short HEAD)`
- Builds 5 images: `copilot-{backend,frontend,mcp-codebase,mcp-confluence,mcp-jira}:$GIT_SHA`
- Also tags each as `:latest`
- Prints image size after each build for operator verification

**`scripts/push-all.sh`**
- Requires `ACR_NAME` env var (exits with descriptive error if unset)
- Reads `GIT_SHA`
- Tags and pushes both `$GIT_SHA` and `latest` for all 5 images

### Integration Test

**`tests/integration/test_production_compose.py`**

Assumes stack is already up. Four test cases:

| # | Test | Method |
|---|------|--------|
| 1 | All services healthy | `docker inspect` each container → `Health.Status == "healthy"` |
| 2 | Frontend served by Nginx | `curl -I http://localhost:3000` → `Server: nginx` header |
| 3 | Frontend returns built React app | `curl http://localhost:3000` → 200 + `<!DOCTYPE html>` |
| 4 | `LANGSMITH_TRACING=false` in backend | `docker inspect` backend container env vars |

Uses `subprocess` + `urllib.request`. No extra test dependencies.

---

## Acceptance Criteria

1. `docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d` starts all services without error
2. All services pass health checks within 60 seconds
3. `curl -I http://localhost:3000` — `Server` header is `nginx`
4. `bash scripts/build-all.sh` completes, all 5 images tagged with git SHA
5. All images < 500MB (verified via `docker images | grep copilot`)
6. `LANGSMITH_TRACING=false` in backend container environment
7. No bind mounts in prod compose (only named volumes)
8. All integration tests pass

---

## Files Created / Modified

| File | Action |
|------|--------|
| `docker-compose.prod.yml` | Modify (replace stub with full override) |
| `backend/Dockerfile.prod` | Create |
| `frontend/Dockerfile.prod` | Create |
| `frontend/nginx.conf` | Create |
| `mcp-servers/codebase/Dockerfile.prod` | Create |
| `mcp-servers/confluence/Dockerfile.prod` | Create |
| `mcp-servers/jira/Dockerfile.prod` | Create |
| `scripts/build-all.sh` | Create |
| `scripts/push-all.sh` | Create |
| `tests/integration/test_production_compose.py` | Create |
