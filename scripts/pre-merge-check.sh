#!/usr/bin/env bash
# Pre-merge safety check. Run with: bash scripts/pre-merge-check.sh
# Requires: Git Bash on Windows, or any bash-compatible shell.
set -e

echo "=== Pre-merge check ==="

echo "--- Backend: lint ---"
(cd backend && python -m ruff check .)

echo "--- Backend: typecheck ---"
(cd backend && python -m mypy app/)

echo "--- Backend: tests ---"
(cd backend && python -m pytest tests/ -v)

# SPEC-02: npm install required before frontend checks can run.
# Uncomment these lines after running: cd frontend && npm install
# echo "--- Frontend: lint ---"
# (cd frontend && npm run lint)
# echo "--- Frontend: typecheck ---"
# (cd frontend && npm run typecheck)
# echo "--- Frontend: tests ---"
# (cd frontend && npm run test -- --run)

echo "=== All checks passed ==="
