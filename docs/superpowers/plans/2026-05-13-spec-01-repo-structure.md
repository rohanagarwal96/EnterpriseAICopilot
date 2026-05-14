# SPEC-01 Repository & Project Structure — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create the full repository skeleton, developer tooling config, and utility scripts that every subsequent spec depends on.

**Architecture:** Single-pass scaffold — one commit on `spec/01-repo-structure`, merged to `main`. Git is initialized in the existing working directory (`C:\Rohan\Enterprise AI Copilot`). No remote push yet. `generate_dev_token.py` acceptance criterion deferred to SPEC-02 (deps not installed). Pre-merge-check.sh targets Git Bash; frontend steps commented out until SPEC-02 runs `npm install`.

**Tech Stack:** Python 3.11, ruff, mypy, pytest, pytest-asyncio, Node/TypeScript (scaffold only), Docker Compose, Git Bash

---

## File Map

| File | Responsibility |
|---|---|
| `.gitignore` | Exclude secrets, caches, build artifacts, OS files |
| `.env.example` | Document every required environment variable with descriptions |
| `README.md` | Living project doc; Specs Status table; Changelog |
| `docker-compose.yml` | All 8 services; infra services active, app services commented out |
| `docker-compose.prod.yml` | Empty scaffold with comment block |
| `scripts/pre-merge-check.sh` | Run backend lint/typecheck/tests; frontend steps commented until SPEC-02 |
| `scripts/generate_dev_token.py` | Print a signed HS256 JWT for local dev auth |
| `backend/pyproject.toml` | ruff + mypy + pytest configuration |
| `backend/requirements.txt` | Empty; populated in SPEC-07 |
| `backend/app/__init__.py` | Empty; gives mypy something to check in strict mode |
| `backend/tests/__init__.py` | Empty; marks tests as a package |
| `backend/tests/test_placeholder.py` | One trivial passing test so pytest exits 0 on empty backend |
| `frontend/package.json` | npm scripts: lint, typecheck, test; devDependencies scaffold |
| `frontend/tsconfig.json` | strict TypeScript, React/Vite settings |
| `frontend/.eslintrc.json` | @typescript-eslint/recommended |
| `frontend/prettier.config.js` | 2-space, single quotes, trailing commas |
| `tests/test_pre_merge_check.py` | Assert script exists and is executable |
| `tests/test_generate_token.py` | Three JWT tests, all skipped pending SPEC-02 |
| `[dirs]/.gitkeep` | Hold empty directories in git |

---

## Task 1: Initialize Git Repository

**Files:**
- Modifies: working directory (git init in place)

- [ ] **Step 1: Initialize git in the current working directory**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
git init .
```

Expected output includes: `Initialized empty Git repository in ...`

- [ ] **Step 2: Create and switch to main branch**

```bash
git checkout -b main
```

- [ ] **Step 3: Create the spec branch — all implementation work happens here**

```bash
git checkout -b spec/01-repo-structure
```

- [ ] **Step 4: Verify branch state**

```bash
git branch
```

Expected: `* spec/01-repo-structure` and `main` listed.

---

## Task 2: Install Prerequisite Python Tools

These tools must be available for `pre-merge-check.sh` to exit 0 in SPEC-01. Full environment setup is formalized in SPEC-02.

**Files:** none (global pip installs)

- [ ] **Step 1: Install backend tooling**

```bash
pip install ruff mypy pytest pytest-asyncio
```

- [ ] **Step 2: Verify each tool is available**

```bash
ruff --version
mypy --version
pytest --version
```

Each should print a version string without error.

---

## Task 3: Create Directory Skeleton

**Files:**
- Create: all `.gitkeep` files listed below

- [ ] **Step 1: Create all directories with .gitkeep placeholders**

Run from repo root (`C:\Rohan\Enterprise AI Copilot`):

```bash
dirs=(
  "frontend/src/components/copilot"
  "frontend/src/components/code-editor"
  "frontend/src/components/doc-generator"
  "frontend/src/components/nl-query"
  "frontend/src/hooks"
  "frontend/src/lib/auth"
  "frontend/src/pages"
  "backend/app/api/routes"
  "backend/app/api/middleware"
  "backend/app/agent"
  "backend/app/rag"
  "backend/app/models"
  "backend/tests"
  "mcp-servers/codebase"
  "mcp-servers/confluence"
  "mcp-servers/jira"
  "embeddings/jobs"
  "data-import"
  "infra"
  "scripts"
  "tests"
)

for d in "${dirs[@]}"; do
  mkdir -p "$d"
  touch "$d/.gitkeep"
done
```

- [ ] **Step 2: Verify top-level structure**

```bash
ls -1
```

Expected output (in any order):
```
CLAUDE.md
backend
data-import
docs
embeddings
frontend
infra
mcp-servers
scripts
specs
tests
```

---

## Task 4: Backend Tooling Config & Stubs

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/requirements.txt`
- Create: `backend/app/__init__.py`
- Create: `backend/tests/__init__.py`
- Create: `backend/tests/test_placeholder.py`

These files make `ruff check .`, `mypy app/`, and `pytest tests/ -v` all exit 0 on an otherwise empty backend.

- [ ] **Step 1: Create `backend/pyproject.toml`**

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

- [ ] **Step 2: Create `backend/requirements.txt`**

```
# Populated in SPEC-07 (FastAPI Application Scaffold)
```

- [ ] **Step 3: Create `backend/app/__init__.py`**

Empty file — gives mypy a valid Python module to check in strict mode.

```python
```

(Create an empty file at this path.)

- [ ] **Step 4: Create `backend/tests/__init__.py`**

Empty file.

```python
```

- [ ] **Step 5: Create `backend/tests/test_placeholder.py`**

```python
"""Placeholder — ensures pytest collects at least one test in SPEC-01.

Remove when the first real backend test is added in SPEC-07.
"""


def test_placeholder() -> None:
    assert True
```

- [ ] **Step 6: Verify ruff passes on the backend**

```bash
cd backend && ruff check . && cd ..
```

Expected: no output, exit 0.

- [ ] **Step 7: Verify mypy passes on the backend**

```bash
cd backend && mypy app/ && cd ..
```

Expected: `Success: no issues found in 1 source file`

- [ ] **Step 8: Verify pytest passes on the backend**

```bash
cd backend && pytest tests/ -v && cd ..
```

Expected:
```
collected 1 item
tests/test_placeholder.py::test_placeholder PASSED
1 passed in ...
```

---

## Task 5: Write Tests for pre-merge-check.sh (TDD — Step 1)

**Files:**
- Create: `tests/test_pre_merge_check.py`

- [ ] **Step 1: Create `tests/test_pre_merge_check.py`**

```python
"""Tests for scripts/pre-merge-check.sh."""
import os
import stat
import sys


SCRIPT = "scripts/pre-merge-check.sh"


def test_script_exists() -> None:
    assert os.path.isfile(SCRIPT), f"{SCRIPT} not found"


def test_script_is_executable() -> None:
    if sys.platform == "win32":
        # Git Bash executes .sh files regardless of Unix permission bits.
        # Verify the file is non-empty instead.
        assert os.path.getsize(SCRIPT) > 0, f"{SCRIPT} is empty"
    else:
        mode = os.stat(SCRIPT).st_mode
        assert mode & stat.S_IXUSR, f"{SCRIPT} is not executable (missing S_IXUSR)"
```

- [ ] **Step 2: Run the tests — verify they FAIL (script doesn't exist yet)**

```bash
pytest tests/test_pre_merge_check.py -v
```

Expected:
```
FAILED tests/test_pre_merge_check.py::test_script_exists - AssertionError: scripts/pre-merge-check.sh not found
FAILED tests/test_pre_merge_check.py::test_script_is_executable - ...
2 failed
```

---

## Task 6: Create pre-merge-check.sh (TDD — Step 2)

**Files:**
- Create: `scripts/pre-merge-check.sh`

- [ ] **Step 1: Create `scripts/pre-merge-check.sh`**

```bash
#!/usr/bin/env bash
# Pre-merge safety check. Run with: bash scripts/pre-merge-check.sh
# Requires: Git Bash on Windows, or any bash-compatible shell.
set -e

echo "=== Pre-merge check ==="

echo "--- Backend: lint ---"
(cd backend && ruff check .)

echo "--- Backend: typecheck ---"
(cd backend && mypy app/)

echo "--- Backend: tests ---"
(cd backend && pytest tests/ -v)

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

- [ ] **Step 2: Make the script executable (sets the bit in git's index too)**

```bash
chmod +x scripts/pre-merge-check.sh
```

- [ ] **Step 3: Run the tests — verify they PASS**

```bash
pytest tests/test_pre_merge_check.py -v
```

Expected:
```
PASSED tests/test_pre_merge_check.py::test_script_exists
PASSED tests/test_pre_merge_check.py::test_script_is_executable
2 passed
```

- [ ] **Step 4: Run the script to satisfy acceptance criterion #4**

```bash
bash scripts/pre-merge-check.sh
```

Expected final line: `=== All checks passed ===`, exit code 0.

---

## Task 7: Write Tests for generate_dev_token.py (TDD — all deferred)

**Files:**
- Create: `tests/test_generate_token.py`

- [ ] **Step 1: Create `tests/test_generate_token.py`**

```python
"""Tests for scripts/generate_dev_token.py.

All tests are skipped in SPEC-01. python-jose and python-dotenv are
installed in SPEC-02. Unskip these tests at the start of SPEC-02.
"""
import os
import subprocess
import sys

import pytest


SCRIPT = "scripts/generate_dev_token.py"
_VALID_SECRET = "a-test-secret-that-is-at-least-32-chars-long"


def _env_with(**overrides: str) -> dict[str, str]:
    """Return os.environ merged with overrides."""
    return {**os.environ, **overrides}


@pytest.mark.skip(reason="requires python-jose and python-dotenv: install in SPEC-02")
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


@pytest.mark.skip(reason="requires python-jose and python-dotenv: install in SPEC-02")
def test_output_is_valid_jwt_with_correct_claims() -> None:
    from jose import jwt  # noqa: PLC0415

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


@pytest.mark.skip(reason="requires python-jose and python-dotenv: install in SPEC-02")
def test_exits_nonzero_when_jwt_secret_missing() -> None:
    env = {k: v for k, v in os.environ.items() if k != "JWT_SECRET"}
    result = subprocess.run(
        [sys.executable, SCRIPT],
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode != 0
    assert "JWT_SECRET" in result.stderr
```

- [ ] **Step 2: Run the tests — verify they are COLLECTED and SKIPPED (exit 0)**

```bash
pytest tests/test_generate_token.py -v
```

Expected:
```
SKIPPED tests/test_generate_token.py::test_exits_zero_with_valid_env
SKIPPED tests/test_generate_token.py::test_output_is_valid_jwt_with_correct_claims
SKIPPED tests/test_generate_token.py::test_exits_nonzero_when_jwt_secret_missing
3 skipped
```

---

## Task 8: Create generate_dev_token.py

**Files:**
- Create: `scripts/generate_dev_token.py`

- [ ] **Step 1: Create `scripts/generate_dev_token.py`**

```python
#!/usr/bin/env python3
# Requires: pip install python-jose python-dotenv  (installed in SPEC-02)
"""Generate a dev JWT for local authentication testing."""
import os
import sys
from datetime import datetime, timezone

from dotenv import load_dotenv
from jose import jwt

load_dotenv()

secret = os.getenv("JWT_SECRET")
if not secret:
    print("ERROR: JWT_SECRET not set in .env", file=sys.stderr)
    sys.exit(1)

payload = {
    "sub": os.getenv("JWT_TEST_USER_ID", "dev-user-001"),
    "scopes": os.getenv(
        "JWT_TEST_USER_SCOPES", "codebase:read,confluence:read,jira:read"
    ).split(","),
    "iat": int(datetime.now(tz=timezone.utc).timestamp()),
    "exp": 9999999999,  # far future — local dev only
}

token = jwt.encode(payload, secret, algorithm=os.getenv("JWT_ALGORITHM", "HS256"))
print(token)
```

- [ ] **Step 2: Make the script executable**

```bash
chmod +x scripts/generate_dev_token.py
```

---

## Task 9: Root Config Files

**Files:**
- Create: `.gitignore`
- Create: `.env.example`

- [ ] **Step 1: Create `.gitignore`**

```gitignore
# Secrets — never commit
.env
.env.local
.env.*.local

# Python
*.pyc
*.pyo
*.pyd
__pycache__/
.mypy_cache/
.ruff_cache/
.pytest_cache/
*.egg-info/
dist/
build/
.venv/
venv/
env/
*.log
.Python

# Node
node_modules/
.npm/
*.tsbuildinfo

# Docker
.docker/

# OS
.DS_Store
Thumbs.db
desktop.ini

# IDE
.idea/
.vscode/
*.swp
*.swo
```

- [ ] **Step 2: Verify `.env` is excluded but `.env.example` is not**

```bash
echo "TEST=1" > .env
git check-ignore -v .env
git check-ignore -v .env.example
```

Expected: `.env` is ignored (prints a match line); `.env.example` is NOT ignored (no output).

```bash
rm .env
```

- [ ] **Step 3: Create `.env.example`**

```bash
# ============================================================
# Enterprise AI Copilot — Environment Variables
# Copy this file to .env and fill in real values.
# Never commit .env to version control.
# Generate a dev JWT: python scripts/generate_dev_token.py
# ============================================================

# --- Azure OpenAI ---
# The full endpoint URL for your Azure OpenAI resource
AZURE_OPENAI_ENDPOINT=https://<your-resource>.openai.azure.com/
# API key from the Azure portal (Keys and Endpoint blade)
AZURE_OPENAI_API_KEY=<your-key>
# Name of the deployed GPT-4o model in Azure OpenAI Studio
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4o
# Azure OpenAI REST API version — check Azure docs for latest
AZURE_OPENAI_API_VERSION=2024-02-01
# Name of the deployed text-embedding-3-small model
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-3-small

# --- JWT Authentication ---
# Secret key for signing HS256 dev tokens — minimum 32 characters
JWT_SECRET=replace-with-a-long-random-string-minimum-32-chars
# Signing algorithm — HS256 for local dev; swap for RS256/Azure AD in prod
JWT_ALGORITHM=HS256
# User ID embedded in the dev token sub claim
JWT_TEST_USER_ID=dev-user-001
# Comma-separated scopes embedded in the dev token
JWT_TEST_USER_SCOPES=codebase:read,confluence:read,jira:read
# Dev token output from scripts/generate_dev_token.py — set after running it
DEV_JWT_TOKEN=

# --- Atlassian ---
# Your Atlassian cloud domain (the part before .atlassian.net)
ATLASSIAN_DOMAIN=<yoursite>.atlassian.net
# Email address associated with your Atlassian account
ATLASSIAN_EMAIL=<your-email>
# API token from id.atlassian.com/manage-profile/security/api-tokens
ATLASSIAN_API_TOKEN=<your-token>
# Jira project key for the AI Copilot project
JIRA_PROJECT_KEY=SCRUM
# Confluence space key for the AI Copilot space
CONFLUENCE_SPACE_KEY=SCRUM

# --- GitHub (for data import scripts) ---
# Personal access token with repo read scope
GITHUB_TOKEN=<your-pat>
# Source repo for test data import
PAPERLESS_REPO=paperless-ngx/paperless-ngx

# --- Infrastructure ---
# Qdrant vector database URL (Docker service on local dev)
QDRANT_URL=http://localhost:6333
# Redis connection URL (Docker service on local dev)
REDIS_URL=redis://localhost:6379/0
# PostgreSQL connection URL (Docker service on local dev)
DATABASE_URL=postgresql://user:pass@localhost:5432/copilot

# --- MCP Server URLs (internal Docker network on local dev) ---
MCP_CODEBASE_URL=http://mcp-codebase:8001
MCP_CONFLUENCE_URL=http://mcp-confluence:8002
MCP_JIRA_URL=http://mcp-jira:8003

# --- Feature Flags ---
# Enable LangSmith tracing (set false in production)
LANGSMITH_TRACING=true
# LangSmith API key from smith.langchain.com
LANGSMITH_API_KEY=<your-key>
# Enable embedding result caching in Redis
ENABLE_QUERY_CACHE=true
# TTL for cached embeddings in seconds (86400 = 24 hours)
EMBEDDING_CACHE_TTL_SECONDS=86400
```

---

## Task 10: Frontend Tooling Scaffold

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/tsconfig.json`
- Create: `frontend/.eslintrc.json`
- Create: `frontend/prettier.config.js`

Note: `node_modules` will not exist yet — frontend checks in `pre-merge-check.sh` are commented out until SPEC-02.

- [ ] **Step 1: Create `frontend/package.json`**

```json
{
  "name": "enterprise-ai-copilot-frontend",
  "version": "0.1.0",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc && vite build",
    "preview": "vite preview",
    "lint": "eslint src --ext ts,tsx --report-unused-disable-directives --max-warnings 0",
    "typecheck": "tsc --noEmit",
    "test": "vitest"
  },
  "dependencies": {
    "react": "^18.2.0",
    "react-dom": "^18.2.0"
  },
  "devDependencies": {
    "@types/react": "^18.2.0",
    "@types/react-dom": "^18.2.0",
    "@typescript-eslint/eslint-plugin": "^6.0.0",
    "@typescript-eslint/parser": "^6.0.0",
    "@vitejs/plugin-react": "^4.0.0",
    "eslint": "^8.45.0",
    "prettier": "^3.0.0",
    "typescript": "^5.0.2",
    "vite": "^4.4.0",
    "vitest": "^0.34.0"
  }
}
```

- [ ] **Step 2: Create `frontend/tsconfig.json`**

```json
{
  "compilerOptions": {
    "target": "ES2020",
    "useDefineForClassFields": true,
    "lib": ["ES2020", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "resolveJsonModule": true,
    "isolatedModules": true,
    "noEmit": true,
    "jsx": "react-jsx",
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "noFallthroughCasesInSwitch": true
  },
  "include": ["src"]
}
```

- [ ] **Step 3: Create `frontend/.eslintrc.json`**

```json
{
  "root": true,
  "env": {
    "browser": true,
    "es2020": true
  },
  "extends": [
    "eslint:recommended",
    "plugin:@typescript-eslint/recommended"
  ],
  "ignorePatterns": ["dist", ".eslintrc.json"],
  "parser": "@typescript-eslint/parser",
  "plugins": ["@typescript-eslint"],
  "rules": {
    "@typescript-eslint/no-explicit-any": "error",
    "@typescript-eslint/explicit-function-return-type": "warn"
  }
}
```

- [ ] **Step 4: Create `frontend/prettier.config.js`**

```js
export default {
  semi: true,
  singleQuote: true,
  tabWidth: 2,
  trailingComma: 'es5',
  printWidth: 100,
};
```

---

## Task 11: Docker Compose

**Files:**
- Create: `docker-compose.yml`
- Create: `docker-compose.prod.yml`

- [ ] **Step 1: Create `docker-compose.yml`**

```yaml
version: '3.9'

# Infrastructure services start cleanly with official images.
# Application services are commented out — Dockerfiles added in their spec:
#   backend: SPEC-07, frontend: SPEC-22
#   mcp-codebase: SPEC-10, mcp-confluence: SPEC-11, mcp-jira: SPEC-12

services:
  qdrant:
    image: qdrant/qdrant
    ports:
      - "6333:6333"
    volumes:
      - qdrant_data:/qdrant/storage

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"

  postgres:
    image: postgres:15
    ports:
      - "5432:5432"
    environment:
      POSTGRES_USER: user
      POSTGRES_PASSWORD: pass
      POSTGRES_DB: copilot
    volumes:
      - postgres_data:/var/lib/postgresql/data

  # backend:                          # Dockerfile added in SPEC-07
  #   build: ./backend
  #   ports:
  #     - "8000:8000"
  #   depends_on: [qdrant, redis, postgres]
  #   env_file: .env

  # frontend:                         # Dockerfile added in SPEC-22
  #   build: ./frontend
  #   ports:
  #     - "3000:3000"
  #   depends_on: [backend]

  # mcp-codebase:                     # Dockerfile added in SPEC-10
  #   build: ./mcp-servers/codebase
  #   ports:
  #     - "8001:8001"
  #   env_file: .env

  # mcp-confluence:                   # Dockerfile added in SPEC-11
  #   build: ./mcp-servers/confluence
  #   ports:
  #     - "8002:8002"
  #   env_file: .env

  # mcp-jira:                         # Dockerfile added in SPEC-12
  #   build: ./mcp-servers/jira
  #   ports:
  #     - "8003:8003"
  #   env_file: .env

volumes:
  qdrant_data:
  postgres_data:
```

- [ ] **Step 2: Create `docker-compose.prod.yml`**

```yaml
# Production overrides — fully populated in SPEC-27.
# Services to configure:
#   backend:        resource limits, Azure Container Apps target, Key Vault secrets
#   frontend:       CDN-served static build
#   mcp-codebase:   internal network only, no external port binding
#   mcp-confluence: internal network only
#   mcp-jira:       internal network only
#   qdrant:         replaced by Azure Cognitive Search or managed Qdrant
#   redis:          replaced by Azure Cache for Redis
#   postgres:       replaced by Azure Database for PostgreSQL

version: '3.9'

services: {}
```

---

## Task 12: README

**Files:**
- Create: `README.md`

- [ ] **Step 1: Create `README.md`**

```markdown
# Enterprise AI Copilot

## What This Is

An enterprise-grade, full-stack AI copilot built with CopilotKit and LangChain that provides
context-aware code suggestions, automated documentation generation, and natural language database
querying. The copilot integrates with Azure OpenAI via a private endpoint, exposes MCP tool
servers for Confluence, Jira, and a local codebase index, and enforces user-scoped permissions
via JWT token forwarding.

Test target codebase: [paperless-ngx](https://github.com/paperless-ngx/paperless-ngx)
(Python + TypeScript, ~70k LOC).

## Architecture

> Detailed architecture diagram added in SPEC-07 (FastAPI scaffold).

- **Frontend:** React 18 + TypeScript + CopilotKit — talks only to the FastAPI backend
- **Backend:** FastAPI + LangChain ReAct agent + Azure OpenAI (GPT-4o)
- **MCP Servers:** Three FastAPI microservices — codebase, Confluence, Jira
- **Vector DB:** Qdrant (Docker) — all queries are permission-scoped by JWT claims
- **Auth:** HS256 JWT for local dev; Azure AD JWKS in production

## Specs Status

| Spec | Title | Branch | Status |
|------|-------|--------|--------|
| SPEC-01 | Repository & Project Structure | spec/01-repo-structure | 🔄 In Progress |
| SPEC-02 | Local Development Environment | spec/02-local-dev-env | ⏳ Not Started |
| SPEC-03 | Azure OpenAI Integration | spec/03-azure-openai-integration | ⏳ Not Started |
| SPEC-04 | Paperless-ngx Codebase Indexer | spec/04-codebase-indexer | ⏳ Not Started |
| SPEC-05 | GitHub Issues → Jira Importer | spec/05-github-to-jira-importer | ⏳ Not Started |
| SPEC-06 | Documentation → Confluence Importer | spec/06-docs-to-confluence-importer | ⏳ Not Started |
| SPEC-07 | FastAPI Application Scaffold | spec/07-fastapi-scaffold | ⏳ Not Started |
| SPEC-08 | LangChain Agent Core | spec/08-langchain-agent-core | ⏳ Not Started |
| SPEC-09 | Vector Database Setup | spec/09-vector-database | ⏳ Not Started |
| SPEC-10 | Codebase MCP Server | spec/10-codebase-mcp-server | ⏳ Not Started |
| SPEC-11 | Confluence MCP Server | spec/11-confluence-mcp-server | ⏳ Not Started |
| SPEC-12 | Jira MCP Server | spec/12-jira-mcp-server | ⏳ Not Started |
| SPEC-13 | Context-Aware Code Suggestions | spec/13-code-suggestions | ⏳ Not Started |
| SPEC-14 | Automated Documentation Generation | spec/14-doc-generation | ⏳ Not Started |
| SPEC-15 | Natural Language Database Querying | spec/15-nl-database-query | ⏳ Not Started |
| SPEC-16 | JWT Authentication | spec/16-jwt-authentication | ⏳ Not Started |
| SPEC-17 | Permission-Scoped RAG Retrieval | spec/17-permission-scoped-retrieval | ⏳ Not Started |
| SPEC-18 | Token Forwarding to MCP Tools | spec/18-token-forwarding | ⏳ Not Started |
| SPEC-19 | Audit Logging | spec/19-audit-logging | ⏳ Not Started |
| SPEC-20 | Embedding Cache & Incremental Indexing | spec/20-embedding-cache | ⏳ Not Started |
| SPEC-21 | Query Response Cache | spec/21-query-cache | ⏳ Not Started |
| SPEC-22 | CopilotKit Integration | spec/22-copilotkit-integration | ⏳ Not Started |
| SPEC-23 | Inline Code Suggestion UI | spec/23-code-suggestion-ui | ⏳ Not Started |
| SPEC-24 | Documentation Generation UI | spec/24-doc-generation-ui | ⏳ Not Started |
| SPEC-25 | NL Query UI | spec/25-nl-query-ui | ⏳ Not Started |
| SPEC-26 | Private VNet Deployment | spec/26-vnet-deployment | ⏳ Not Started |
| SPEC-27 | Docker Production Compose | spec/27-docker-production | ⏳ Not Started |

## Setup & Running Locally

```bash
# 1. Copy env template and fill in values
cp .env.example .env

# 2. Generate a dev JWT token
python scripts/generate_dev_token.py
# Copy the output into DEV_JWT_TOKEN in your .env

# 3. Start infrastructure services (qdrant, redis, postgres)
docker-compose up -d

# 4. Install backend dependencies (SPEC-02)
cd backend && pip install -r requirements.txt && cd ..

# 5. Install frontend dependencies (SPEC-02)
cd frontend && npm install && cd ..
```

## Environment Variables

All required environment variables are documented in `.env.example`.
Copy it to `.env` and fill in real values. Never commit `.env`.

## Services & Ports

| Service | Port | Notes |
|---------|------|-------|
| backend | 8000 | FastAPI app (SPEC-07) |
| frontend | 3000 | React/Vite dev server (SPEC-22) |
| mcp-codebase | 8001 | Codebase MCP server (SPEC-10) |
| mcp-confluence | 8002 | Confluence MCP server (SPEC-11) |
| mcp-jira | 8003 | Jira MCP server (SPEC-12) |
| qdrant | 6333 | Vector database |
| redis | 6379 | Cache + task queue |
| postgres | 5432 | Relational database |

## How to Run Tests

```bash
# Backend tests
cd backend && pytest tests/ -v --cov=app --cov-report=term-missing && cd ..

# Frontend tests (after npm install in SPEC-02)
cd frontend && npm run test && npm run typecheck && npm run lint && cd ..

# Integration tests (after SPEC-07+)
docker-compose up -d
pytest tests/integration/ -v

# Pre-merge safety check
bash scripts/pre-merge-check.sh
```

## Changelog

### SPEC-01 — Repository & Project Structure (merged: 2026-05-13)
- Initialized git repository; established main and spec branch conventions
- Created full directory structure per CLAUDE.md
- Configured ruff, mypy, pytest for backend; TypeScript/eslint/prettier scaffold for frontend
- Added scripts/generate_dev_token.py (active in SPEC-02) and scripts/pre-merge-check.sh
- Added docker-compose.yml; infrastructure services active, app services scaffolded
- Written README.md with all 27 specs in status table
- Tests: test_pre_merge_check.py passing (2 tests); test_generate_token.py deferred to SPEC-02
```

---

## Task 13: Verify All Acceptance Criteria

- [ ] **Criterion 1: git log shows at least one commit on main**

We haven't committed yet — this will be satisfied after Task 14. Skip for now.

- [ ] **Criterion 2: ls shows all top-level directories**

```bash
ls -1
```

Expected directories present: `backend`, `data-import`, `docs`, `embeddings`, `frontend`, `infra`, `mcp-servers`, `scripts`, `specs`, `tests`

- [ ] **Criterion 3: generate_dev_token.py prints a valid JWT** (DEFERRED to SPEC-02)

Document explicitly: this criterion requires `python-jose` and `python-dotenv`, which are installed in SPEC-02. The script file exists; the tests are written but skipped.

- [ ] **Criterion 4: bash scripts/pre-merge-check.sh exits 0**

```bash
bash scripts/pre-merge-check.sh
```

Expected: `=== All checks passed ===`, exit code 0.

```bash
echo "Exit code: $?"
```

Expected: `Exit code: 0`

- [ ] **Criterion 5: .env.example contains every variable with a comment**

```bash
grep -c "^#" .env.example
```

Expected: > 0 (multiple comment lines present).

Manually verify each variable from CLAUDE.md is present:
```bash
grep "AZURE_OPENAI_ENDPOINT\|JWT_SECRET\|ATLASSIAN_DOMAIN\|QDRANT_URL\|MCP_CODEBASE_URL\|LANGSMITH_TRACING" .env.example
```

Expected: 6 matching lines.

- [ ] **Criterion 6: .gitignore prevents .env, __pycache__, node_modules, *.pyc, .DS_Store**

```bash
echo "TEST=1" > .env
mkdir -p __pycache__ && touch __pycache__/test.pyc
mkdir -p node_modules && touch node_modules/test.js
touch test.pyc
touch .DS_Store

git check-ignore -v .env __pycache__/ node_modules/ test.pyc .DS_Store
rm .env test.pyc .DS_Store
rm -rf __pycache__ node_modules
```

Expected: each file/dir is reported as ignored.

- [ ] **Criterion 7: README has Specs Status table with all 27 specs**

```bash
grep -c "⏳ Not Started\|🔄 In Progress\|✅ Complete" README.md
```

Expected: 27 (one for each spec).

---

## Task 14: Commit to Spec Branch

- [ ] **Step 1: Stage all files except .env**

```bash
git add \
  .gitignore \
  .env.example \
  README.md \
  docker-compose.yml \
  docker-compose.prod.yml \
  CLAUDE.md \
  scripts/generate_dev_token.py \
  scripts/pre-merge-check.sh \
  backend/pyproject.toml \
  backend/requirements.txt \
  backend/app/__init__.py \
  backend/tests/__init__.py \
  backend/tests/test_placeholder.py \
  frontend/package.json \
  frontend/tsconfig.json \
  frontend/.eslintrc.json \
  frontend/prettier.config.js \
  tests/test_pre_merge_check.py \
  tests/test_generate_token.py \
  specs/ \
  docs/
```

Then add all .gitkeep files:

```bash
git add $(find . -name ".gitkeep" | grep -v ".git/")
```

- [ ] **Step 2: Verify staging — confirm .env is NOT staged**

```bash
git status
```

Confirm `.env` does not appear in staged files. Confirm all expected files appear under "Changes to be committed".

- [ ] **Step 3: Create the commit**

```bash
git commit -m "$(cat <<'EOF'
[SPEC-01] establish repository scaffold and tooling configuration

- initialized git repository with main and spec/01-repo-structure branches
- created full directory structure per CLAUDE.md with .gitkeep placeholders
- configured ruff, mypy, pytest for backend (pyproject.toml)
- configured TypeScript, eslint, prettier scaffold for frontend
- added scripts/generate_dev_token.py (active in SPEC-02) and pre-merge-check.sh
- added docker-compose.yml with qdrant/redis/postgres active; app services scaffolded
- written README.md with all 27 specs in status table
- tests: test_pre_merge_check.py passing (2); test_generate_token.py deferred to SPEC-02
- acceptance criterion 3 (generate_dev_token.py) deferred to SPEC-02
EOF
)"
```

---

## Task 15: Merge to Main and Update README

- [ ] **Step 1: Switch to main**

```bash
git checkout main
```

- [ ] **Step 2: Merge the spec branch**

```bash
git merge spec/01-repo-structure
```

Expected: fast-forward merge, no conflicts.

- [ ] **Step 3: Update SPEC-01 status in README from 🔄 In Progress to ✅ Complete**

In `README.md`, find the SPEC-01 row and change the status cell:

Old:
```
| SPEC-01 | Repository & Project Structure | spec/01-repo-structure | 🔄 In Progress |
```

New:
```
| SPEC-01 | Repository & Project Structure | spec/01-repo-structure | ✅ Complete |
```

- [ ] **Step 4: Commit the README update directly to main**

```bash
git add README.md
git commit -m "$(cat <<'EOF'
[SPEC-01] mark complete in README after merge

- SPEC-01 status: 🔄 In Progress → ✅ Complete
EOF
)"
```

- [ ] **Step 5: Verify final state**

```bash
git log --oneline
```

Expected: at least 2 commits visible on main (initial SPEC-01 commit + README update).

```bash
git branch
```

Expected: `* main` is current; `spec/01-repo-structure` still exists (do not delete until next session).

---

## Self-Review Checklist

- [x] **Spec coverage:** All 7 acceptance criteria mapped to tasks. Criterion 3 explicitly deferred with documentation.
- [x] **Placeholder scan:** No TBDs. Deferred items are explicit decisions.
- [x] **Type consistency:** `test_placeholder() -> None`, `test_script_exists() -> None`, etc. — return types consistent throughout.
- [x] **Windows compatibility:** `test_script_is_executable` branches on `sys.platform == "win32"`. `pre-merge-check.sh` targets Git Bash.
- [x] **pytest exit codes:** `backend/tests/test_placeholder.py` prevents exit code 5 (no tests collected). Root `tests/` has skipped tests → exit 0.
- [x] **git add specificity:** Task 14 stages files by name rather than `git add .` to avoid accidentally committing `.env`.
