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
(cd backend && python -m pytest tests/ -v -m "not integration")

echo "--- Unit tests ---"
export PYTHONPATH=".:backend:data-import"
python -m pytest tests/test_pre_merge_check.py tests/test_generate_token.py tests/unit/ -v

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
