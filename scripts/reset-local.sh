#!/usr/bin/env bash
# Tear down all containers and volumes. Run with: bash scripts/reset-local.sh
# WARNING: All local data (Qdrant vectors, Redis cache, Postgres DB) will be lost.
set -e

echo "=== Resetting local environment (all data will be lost) ==="
docker compose down -v --remove-orphans
echo "=== Reset complete ==="
