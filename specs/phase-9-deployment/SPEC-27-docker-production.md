# SPEC-27: Docker Production Compose

## Goal
Produce a production-ready Docker Compose configuration (and equivalent
Dockerfiles) for all services, suitable for deployment to Azure Container Apps
or any Docker-compatible host. Hardened versus the dev compose: no bind mounts,
no `--reload`, proper secret handling, and resource limits on all services.

## Dependencies
- All feature and enterprise layer specs complete (all services must have working Dockerfiles)

## Scope
- `docker-compose.prod.yml` — production overrides for all services
- Production Dockerfiles for backend, frontend (Nginx), and each MCP server
- Multi-stage builds to minimise image sizes
- Resource limits (CPU and memory) on all services
- Health checks on all services
- Secrets via environment variables (no `.env` file in production — secrets injected by Azure Container Apps)
- Frontend served by Nginx (not Vite dev server)
- `scripts/build-all.sh` — builds and tags all images
- `scripts/push-all.sh` — pushes images to Azure Container Registry

## Out of Scope
- Kubernetes manifests
- CI/CD pipeline (future work)
- Azure Container Apps deployment (SPEC-26)

## Acceptance Criteria
1. `docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d` starts all services without error
2. All services pass their health checks within 60 seconds
3. `docker stats` shows all services respecting CPU and memory limits
4. Frontend is served by Nginx, not Vite — `curl http://localhost:3000` returns the built React app
5. No secrets are hardcoded in any Dockerfile or docker-compose.prod.yml
6. `bash scripts/build-all.sh` builds all images and tags them with git SHA
7. All images are < 500MB (multi-stage build requirement)

## Technical Design

### docker-compose.prod.yml (override file)
Merges with base `docker-compose.yml`. Only overrides production-specific settings:

```yaml
version: "3.9"

services:
  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile.prod
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
    restart: unless-stopped
    deploy:
      resources:
        limits:
          cpus: "1.0"
          memory: 1G
    environment:
      - LANGSMITH_TRACING=false
    # No volumes — no bind mounts in production

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile.prod
    restart: unless-stopped
    deploy:
      resources:
        limits:
          cpus: "0.5"
          memory: 256M

  mcp-codebase:
    build:
      context: ./mcp-servers/codebase
      dockerfile: Dockerfile.prod
    restart: unless-stopped
    deploy:
      resources:
        limits:
          cpus: "0.5"
          memory: 512M

  qdrant:
    restart: unless-stopped
    deploy:
      resources:
        limits:
          cpus: "1.0"
          memory: 2G

  redis:
    restart: unless-stopped
    command: redis-server --maxmemory 256mb --maxmemory-policy allkeys-lru

  postgres:
    restart: unless-stopped
    deploy:
      resources:
        limits:
          cpus: "0.5"
          memory: 512M
```

### Backend Production Dockerfile (backend/Dockerfile.prod)
```dockerfile
# Build stage
FROM python:3.11-slim as builder
WORKDIR /build
COPY requirements.txt .
RUN pip install --user --no-cache-dir -r requirements.txt

# Runtime stage
FROM python:3.11-slim
WORKDIR /app
COPY --from=builder /root/.local /root/.local
COPY app/ ./app/
ENV PATH=/root/.local/bin:$PATH
ENV PYTHONUNBUFFERED=1
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
  CMD curl -f http://localhost:8000/health || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
```

### Frontend Production Dockerfile (frontend/Dockerfile.prod)
```dockerfile
# Build stage
FROM node:20-alpine as builder
WORKDIR /app
COPY package*.json .
RUN npm ci
COPY . .
RUN npm run build

# Runtime stage — Nginx
FROM nginx:alpine
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD wget -qO- http://localhost/health || exit 1
```

### frontend/nginx.conf
```nginx
server {
    listen 80;
    root /usr/share/nginx/html;
    index index.html;

    # React Router support
    location / {
        try_files $uri $uri/ /index.html;
    }

    # Proxy API requests to backend
    location /api/ {
        proxy_pass http://backend:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

### scripts/build-all.sh
```bash
#!/usr/bin/env bash
set -e
GIT_SHA=$(git rev-parse --short HEAD)
REGISTRY=${ACR_REGISTRY:-local}

services=("backend" "frontend" "mcp-codebase" "mcp-confluence" "mcp-jira")

for svc in "${services[@]}"; do
  echo "Building $svc..."
  docker build -f "${svc}/Dockerfile.prod" -t "${REGISTRY}/copilot-${svc}:${GIT_SHA}" .
  docker tag "${REGISTRY}/copilot-${svc}:${GIT_SHA}" "${REGISTRY}/copilot-${svc}:latest"
done

echo "All images built with tag: $GIT_SHA"
```

### MCP Server Dockerfile pattern (shared across all 3)
```dockerfile
FROM python:3.11-slim as builder
WORKDIR /build
COPY requirements.txt .
RUN pip install --user --no-cache-dir -r requirements.txt

FROM python:3.11-slim
WORKDIR /app
COPY --from=builder /root/.local /root/.local
COPY . .
ENV PATH=/root/.local/bin:$PATH
EXPOSE 800X  # 8001, 8002, 8003 per service
HEALTHCHECK --interval=30s --timeout=5s CMD curl -f http://localhost:800X/health || exit 1
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "800X"]
```

## Test Plan

`tests/integration/test_production_compose.py`:
- Assert all services start successfully with production compose
- Assert all health checks pass within 60 seconds
- Assert frontend returns 200 from Nginx (not Vite)
- Assert no dev-only environment variables are present in production config

Manual checks (document in `docs/deployment.md`):
- Verify `docker stats` shows resource limits being respected
- Verify image sizes are within limits with `docker images`

## Files Created / Modified
```
docker-compose.prod.yml             (new)
backend/
└── Dockerfile.prod                 (new)
frontend/
├── Dockerfile.prod                 (new)
└── nginx.conf                      (new)
mcp-servers/
├── codebase/Dockerfile.prod        (new)
├── confluence/Dockerfile.prod      (new)
└── jira/Dockerfile.prod            (new)
scripts/
├── build-all.sh                    (new)
└── push-all.sh                     (new)
tests/
└── integration/
    └── test_production_compose.py  (new)
```
