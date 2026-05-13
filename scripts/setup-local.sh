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
echo "  Postgres:         localhost:5434  (mapped from container port 5432)"
echo ""
echo "Generate a dev JWT token:"
echo "  python scripts/generate_dev_token.py"
