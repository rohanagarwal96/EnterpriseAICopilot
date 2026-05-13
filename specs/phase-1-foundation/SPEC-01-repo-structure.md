# SPEC-01: Repository & Project Structure

## Goal
Establish the complete repository skeleton, tooling configuration, and developer
scripts that every subsequent spec depends on. After this spec is merged, any
developer (or agent) can clone the repo, run one command, and have a fully linted,
formatted, and pre-commit-hooked environment ready to work in.

## Dependencies
None — this is the first spec.

## Scope
- Initialise a local git repository named `enterprise-ai-copilot`
- Create the full directory structure as defined in `CLAUDE.md`
- Write `README.md` with initial structure (specs status table seeded with all 27 specs)
- Write `.gitignore` covering Python, Node, Docker, and secrets
- Write `.env.example` with all required variables documented
- Configure Python tooling: `ruff`, `mypy`, `pytest`
- Configure Node tooling: `eslint`, `prettier`, `typescript`
- Write `scripts/pre-merge-check.sh`
- Write `scripts/generate_dev_token.py`
- Create placeholder `docker-compose.yml` (services defined but not yet implemented)
- First commit to `main` with all of the above

## Out of Scope
- Actual implementation of any service
- Docker images or Dockerfiles (those belong to each service's spec)
- Any application code
- CI/CD pipeline (SPEC-27)

## Acceptance Criteria
1. `git log --oneline` shows at least one commit on `main`
2. `ls` at repo root shows all top-level directories from `CLAUDE.md` directory structure
3. `python scripts/generate_dev_token.py` prints a valid JWT string without error
4. `bash scripts/pre-merge-check.sh` exits 0 (even if test suites are empty)
5. `.env.example` contains every variable listed in `CLAUDE.md` with a comment describing each
6. `.gitignore` prevents `.env`, `__pycache__`, `node_modules`, `*.pyc`, and `.DS_Store` from being tracked
7. `README.md` contains the Specs Status table with all 27 specs listed as ⏳ Not Started (except SPEC-01 which should be 🔄 In Progress)

## Technical Design

### Git Initialisation
```bash
git init enterprise-ai-copilot
cd enterprise-ai-copilot
git checkout -b main
```

### .gitignore
Must cover at minimum:
```
.env
*.pyc
__pycache__/
.mypy_cache/
.ruff_cache/
.pytest_cache/
node_modules/
dist/
build/
.DS_Store
*.egg-info/
.venv/
venv/
*.log
```

### Python Tooling (backend root)
`backend/pyproject.toml`:
```toml
[tool.ruff]
line-length = 100
target-version = "py311"
select = ["E", "F", "I", "N", "UP", "ANN"]

[tool.mypy]
strict = true
python_version = "3.11"

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

### Node Tooling (frontend root)
`frontend/.eslintrc.json` with typescript-eslint rules.
`frontend/prettier.config.js` with standard settings.
`frontend/tsconfig.json` with `"strict": true`.

### scripts/generate_dev_token.py
```python
#!/usr/bin/env python3
"""Generate a dev JWT for local authentication testing."""
import os
import sys
from datetime import datetime
from jose import jwt
from dotenv import load_dotenv

load_dotenv()

secret = os.getenv("JWT_SECRET")
if not secret:
    print("ERROR: JWT_SECRET not set in .env", file=sys.stderr)
    sys.exit(1)

payload = {
    "sub": os.getenv("JWT_TEST_USER_ID", "dev-user-001"),
    "scopes": os.getenv("JWT_TEST_USER_SCOPES", "codebase:read,confluence:read,jira:read").split(","),
    "iat": int(datetime.utcnow().timestamp()),
    "exp": 9999999999,  # far future — local dev only
}

token = jwt.encode(payload, secret, algorithm=os.getenv("JWT_ALGORITHM", "HS256"))
print(token)
```

### scripts/pre-merge-check.sh
```bash
#!/usr/bin/env bash
set -e

echo "=== Pre-merge check ==="

echo "--- Backend: lint ---"
cd backend && ruff check . && cd ..

echo "--- Backend: typecheck ---"
cd backend && mypy app/ && cd ..

echo "--- Backend: tests ---"
cd backend && pytest tests/ -v && cd ..

echo "--- Frontend: lint ---"
cd frontend && npm run lint && cd ..

echo "--- Frontend: typecheck ---"
cd frontend && npm run typecheck && cd ..

echo "--- Frontend: tests ---"
cd frontend && npm run test -- --run && cd ..

echo "=== All checks passed ==="
```

### docker-compose.yml (scaffold)
Define all services as stubs with their intended ports. Each service image will be
filled in by its respective spec. At this stage, services can point to placeholder
images or be commented out — the file structure and port mapping is what matters.

Services to define:
- `backend` (port 8000)
- `frontend` (port 3000)
- `mcp-codebase` (port 8001)
- `mcp-confluence` (port 8002)
- `mcp-jira` (port 8003)
- `qdrant` (port 6333) — use official `qdrant/qdrant` image
- `redis` (port 6379) — use official `redis:7-alpine` image
- `postgres` (port 5432) — use official `postgres:15` image

## Test Plan
Tests for this spec are limited to the utility scripts:

`tests/test_generate_token.py`:
- Assert `generate_dev_token.py` exits 0 with valid env vars
- Assert the output is a decodable JWT with expected `sub` and `scopes` claims
- Assert it exits non-zero when `JWT_SECRET` is missing

`tests/test_pre_merge_check.py`:
- Assert the script is executable and exits 0 in a clean repo state

## Files Created / Modified
```
enterprise-ai-copilot/
├── CLAUDE.md
├── README.md
├── .gitignore
├── .env.example
├── docker-compose.yml
├── docker-compose.prod.yml        (empty scaffold)
├── scripts/
│   ├── generate_dev_token.py
│   └── pre-merge-check.sh
├── backend/
│   ├── pyproject.toml
│   └── requirements.txt           (empty, populated in SPEC-07)
├── frontend/
│   ├── package.json               (empty scaffold)
│   ├── tsconfig.json
│   ├── .eslintrc.json
│   └── prettier.config.js
├── mcp-servers/
│   ├── codebase/
│   ├── confluence/
│   └── jira/
├── embeddings/
├── data-import/
├── infra/
├── specs/                         (this folder)
└── docs/
```
