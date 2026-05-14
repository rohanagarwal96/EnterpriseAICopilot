# Enterprise AI Copilot — CLAUDE.md

> This file is the source of truth for every agent session on this project.
> Read it fully before taking any action. All instructions here take precedence
> over Superpowers defaults unless explicitly noted otherwise.

---

## Project Summary

An enterprise-grade, full-stack AI copilot built with CopilotKit and LangChain that provides:
- Context-aware code suggestions
- Automated documentation generation
- Natural language database querying

The copilot integrates with Azure OpenAI (via private endpoint), exposes MCP (Model Context
Protocol) tool servers for Confluence, Jira, and a local codebase index, and enforces
user-scoped permissions via hardcoded JWT token forwarding. The test target codebase is
paperless-ngx (Python + TypeScript, ~70k LOC).

---

## Repository Setup

### Initial Setup (run once, first session only)

```bash
git init enterprise-ai-copilot
cd enterprise-ai-copilot
git checkout -b main
```

Create the following at the repo root before any other work:
- This `CLAUDE.md` file
- `README.md` (see README rules below)
- `.gitignore` (see gitignore rules below)
- `.env.example` (see environment variables section)
- `docker-compose.yml` scaffold

Push to a new local remote:
```bash
git remote add origin <local-or-github-url>
git push -u origin main
```

### Branching Rules — NON-NEGOTIABLE

Every spec is worked on in its own branch. No exceptions.

Branch naming format: `spec/<spec-id>-<short-description>`

Examples:
- `spec/01-repo-structure`
- `spec/08-langchain-agent-core`
- `spec/16-jwt-auth`

**Workflow for every spec:**
```
1. git checkout main && git pull origin main
2. git checkout -b spec/<spec-id>-<short-description>
3. Implement the spec
4. Run all tests — spec is NOT complete until tests pass
5. git checkout main
6. git merge spec/<spec-id>-<short-description>
7. Update README.md (see README rules)
8. git push origin main
9. Do NOT delete the spec branch until the next session
```

Never commit directly to main. Never work across two specs in the same branch.
Never merge a spec branch if any test is failing.

### Commit Rules

Commit frequently — after every significant implementation unit, not just at
spec completion. A "significant unit" means: a working function or class,
a passing test suite, a Docker service that starts cleanly, a tool that returns
valid output.

Commit message format:
```
[SPEC-XX] short imperative description

- bullet describing what was added or changed
- bullet describing any decisions made
- bullet describing what still needs doing in this spec (if incomplete)
```

Examples:
```
[SPEC-08] add LangChain ReAct agent with Azure OpenAI

- wired AzureChatOpenAI to agent executor
- registered placeholder tool list (tools added in SPEC-10-12)
- streaming response not yet implemented (next commit)
```

```
[SPEC-16] complete JWT token validation middleware

- validates bearer token on every /api/* route
- decodes JWT using HS256 and JWT_SECRET from env
- extracts user_id and scopes into request.state
- returns 401 with descriptive error on invalid/expired token
- all auth tests passing
```

---

## README Rules

The README is a living document. Update it after every merge to main.

### README Structure (maintain this structure always)

```
# Enterprise AI Copilot

## What This Is
## Architecture
## Specs Status  ← table of all 27 specs with status
## Setup & Running Locally
## Environment Variables
## Services & Ports
## How to Run Tests
## Changelog  ← append after every merge
```

### Specs Status Table Format

| Spec | Title | Branch | Status |
|------|-------|--------|--------|
| SPEC-01 | Repository & Project Structure | spec/01-repo-structure | ✅ Complete |
| SPEC-02 | Local Development Environment | spec/02-local-dev-env | 🔄 In Progress |
| SPEC-03 | Azure OpenAI Integration | spec/03-azure-openai | ⏳ Not Started |

Status values: `✅ Complete` / `🔄 In Progress` / `⏳ Not Started` / `❌ Blocked`

### Changelog Format

Append to the bottom of the Changelog section after every merge. Never rewrite history.

```
### SPEC-08 — LangChain Agent Core (merged: YYYY-MM-DD)
- Added FastAPI `/chat` endpoint with LangChain ReAct agent
- Integrated AzureChatOpenAI with streaming response support
- Tool registration pattern established; tools wired in SPEC-10–12
- Tests: 14 passing, 0 failing
```

---

## Tech Stack

### Backend
- **Language:** Python 3.11
- **Framework:** FastAPI 0.111+
- **AI Orchestration:** LangChain 0.3+ with LangGraph for agent loops
- **LLM:** Azure OpenAI (GPT-4o) via `langchain-openai` AzureChatOpenAI
- **Embeddings:** Azure OpenAI `text-embedding-3-small` (or `nomic-embed-text` via Ollama as fallback)
- **Vector DB:** Qdrant (local Docker container)
- **Cache:** Redis (local Docker container)
- **Task Queue:** Celery + Redis for background indexing jobs
- **Auth middleware:** `python-jose` for JWT validation (HS256, local secret key)

### Frontend
- **Framework:** React 18 + TypeScript
- **Copilot UI:** CopilotKit (latest)
- **Build tool:** Vite
- **Styling:** Tailwind CSS
- **Auth client:** Static JWT stored in-memory; token generated once via `scripts/generate_dev_token.py`

### MCP Servers
- Each MCP server is a standalone FastAPI microservice
- Runs inside Docker on an internal network only
- Exposed to the LangChain backend via internal DNS only

### Infrastructure
- **Containerisation:** Docker + Docker Compose (local), Azure Container Apps (prod)
- **VNet:** Azure Virtual Network with private endpoint for Azure OpenAI
- **Secrets:** `.env` locally, Azure Key Vault in production
- **Logging:** Structured JSON logs → Azure Monitor (prod) / stdout (local)
- **Tracing:** LangSmith (dev only — never in prod)

### Test Data
- **Codebase:** paperless-ngx (`github.com/paperless-ngx/paperless-ngx`)
- **Jira:** paperless-ngx GitHub issues imported via CSV
- **Confluence:** paperless-ngx official docs + wiki imported via script

---

## Directory Structure

Maintain this structure exactly. Do not create top-level directories not listed here
without updating this file first.

```
enterprise-ai-copilot/
├── CLAUDE.md                        ← this file
├── README.md
├── .env.example
├── .env                             ← never commit this
├── .gitignore
├── docker-compose.yml               ← local dev (all services)
├── docker-compose.prod.yml          ← production overrides
│
├── frontend/                        ← React + CopilotKit
│   ├── src/
│   │   ├── components/
│   │   │   ├── copilot/             ← CopilotKit UI components
│   │   │   ├── code-editor/
│   │   │   ├── doc-generator/
│   │   │   └── nl-query/
│   │   ├── hooks/
│   │   ├── lib/
│   │   │   └── auth/                ← JWT token storage and request interceptor
│   │   ├── pages/
│   │   └── main.tsx
│   ├── package.json
│   └── vite.config.ts
│
├── backend/                         ← FastAPI + LangChain agent
│   ├── app/
│   │   ├── main.py                  ← FastAPI app entry point
│   │   ├── api/
│   │   │   ├── routes/
│   │   │   └── middleware/
│   │   │       ├── auth.py          ← JWT token validation (python-jose, HS256)
│   │   │       └── audit.py         ← LangChain callback handler
│   │   ├── agent/
│   │   │   ├── core.py              ← LangChain ReAct agent
│   │   │   ├── tools.py             ← MCP tool registrations
│   │   │   ├── memory.py
│   │   │   └── prompts.py
│   │   ├── rag/
│   │   │   ├── indexer.py           ← embedding + upsert logic
│   │   │   ├── retriever.py         ← permission-scoped retrieval
│   │   │   └── cache.py             ← hash-based embedding cache
│   │   ├── models/                  ← Pydantic request/response models
│   │   └── config.py                ← settings via pydantic-settings
│   ├── tests/
│   ├── requirements.txt
│   └── Dockerfile
│
├── mcp-servers/
│   ├── codebase/                    ← file search + symbol lookup
│   │   ├── main.py
│   │   ├── tools.py
│   │   ├── requirements.txt
│   │   └── Dockerfile
│   ├── confluence/                  ← Confluence REST API wrapper
│   │   ├── main.py
│   │   ├── tools.py
│   │   ├── requirements.txt
│   │   └── Dockerfile
│   └── jira/                        ← Jira REST API wrapper
│       ├── main.py
│       ├── tools.py
│       ├── requirements.txt
│       └── Dockerfile
│
├── embeddings/                      ← indexing scripts + jobs
│   ├── index_codebase.py
│   ├── index_confluence.py
│   └── jobs/
│       └── celery_worker.py
│
├── data-import/                     ← one-time setup scripts
│   ├── github_to_jira.py
│   └── docs_to_confluence.py
│
├── infra/                           ← Azure Bicep / Terraform
│   ├── vnet.bicep
│   ├── openai.bicep
│   └── container-apps.bicep
│
├── specs/                           ← one markdown file per spec, grouped by phase
│   ├── README.md                    ← index of all specs
│   ├── phase-1-foundation/
│   ├── phase-2-test-data/
│   ├── phase-3-backend-core/
│   ├── phase-4-mcp-servers/
│   ├── phase-5-auth/
│   ├── phase-6-features/
│   ├── phase-7-enterprise/
│   ├── phase-8-frontend/
│   └── phase-9-deployment/
│
└── docs/                            ← architecture decisions (ADRs)
    ├── ADR-001-langchain-vs-llamaindex.md
    └── ADR-002-qdrant-vs-chromadb.md
```

---

## Environment Variables

All secrets come from environment variables. Never hardcode values. Never commit `.env`.

### Required Variables

```bash
# Azure OpenAI
AZURE_OPENAI_ENDPOINT=https://<your-resource>.openai.azure.com/
AZURE_OPENAI_API_KEY=<your-key>
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4o
AZURE_OPENAI_API_VERSION=2024-02-01
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-3-small

# JWT Auth (local dev — swap for Azure AD JWKS in production)
# Generate a dev token by running: python scripts/generate_dev_token.py
JWT_SECRET=replace-with-a-long-random-string-minimum-32-chars
JWT_ALGORITHM=HS256
JWT_TEST_USER_ID=dev-user-001
JWT_TEST_USER_SCOPES=codebase:read,confluence:read,jira:read

# Atlassian
ATLASSIAN_DOMAIN=<yoursite>.atlassian.net
ATLASSIAN_EMAIL=<your-email>
ATLASSIAN_API_TOKEN=<your-token>
JIRA_PROJECT_KEY=SCRUM
CONFLUENCE_SPACE_KEY=SCRUM

# GitHub (for data import)
GITHUB_TOKEN=<your-pat>
PAPERLESS_REPO=paperless-ngx/paperless-ngx

# Infrastructure
QDRANT_URL=http://localhost:6333
REDIS_URL=redis://localhost:6379/0
DATABASE_URL=postgresql://user:pass@localhost:5432/copilot

# MCP Servers (internal URLs — change for prod)
MCP_CODEBASE_URL=http://mcp-codebase:8001
MCP_CONFLUENCE_URL=http://mcp-confluence:8002
MCP_JIRA_URL=http://mcp-jira:8003

# Feature flags
LANGSMITH_TRACING=true           # set false in prod
LANGSMITH_API_KEY=<your-key>
ENABLE_QUERY_CACHE=true
EMBEDDING_CACHE_TTL_SECONDS=86400
```

Reference `.env.example` for descriptions of each variable. Never add a variable to
the code without first adding it to `.env.example` with a description.

---

## Coding Conventions

### Python (backend + MCP servers)

- Python 3.11, strictly typed (`mypy` in strict mode)
- `ruff` for linting and formatting (replaces black + isort + flake8)
- `pydantic` v2 for all data models — no plain dicts as function contracts
- `pydantic-settings` for all config — never `os.getenv()` directly in app code
- Async everywhere: all FastAPI routes and LangChain calls use `async/await`
- Never catch bare `Exception` — always catch specific exception types
- All functions over 10 lines must have a docstring
- Log with `structlog` (structured JSON), never with `print()`

### TypeScript (frontend)

- Strict TypeScript — `"strict": true` in tsconfig
- `eslint` + `prettier` enforced
- No `any` types — use `unknown` and narrow
- Components are functional only — no class components
- Custom hooks for all data fetching and auth logic
- Never store tokens in localStorage — use in-memory state + MSAL session

### General

- No secrets in code, ever
- No hardcoded URLs — all come from config/env
- Every new module needs at least one test before the spec is considered complete
- Tests live in `tests/` mirroring the source structure

---

## Testing Requirements

A spec is NOT complete until all of the following pass:

### Backend
```bash
cd backend
pytest tests/ -v --cov=app --cov-report=term-missing
# Minimum: all tests passing, coverage > 70% for new code
```

### Frontend
```bash
cd frontend
npm run test
npm run typecheck
npm run lint
```

### Integration (run from repo root)
```bash
docker-compose up -d
pytest tests/integration/ -v
```

### Before every merge to main
```bash
# From repo root
./scripts/pre-merge-check.sh
# This script runs: backend tests, frontend tests, lint, typecheck, docker-compose up --wait
```

Create `scripts/pre-merge-check.sh` in SPEC-01 and keep it updated as new test
suites are added.

---

## Azure OpenAI Usage

Always use `AzureChatOpenAI` from `langchain-openai`, never the base `ChatOpenAI`.

```python
from langchain_openai import AzureChatOpenAI
from app.config import settings

llm = AzureChatOpenAI(
    azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
    azure_deployment=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
    openai_api_version=settings.AZURE_OPENAI_API_VERSION,
    openai_api_key=settings.AZURE_OPENAI_API_KEY,
    streaming=True,
    temperature=0,
)
```

For embeddings:
```python
from langchain_openai import AzureOpenAIEmbeddings

embeddings = AzureOpenAIEmbeddings(
    azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
    azure_deployment=settings.AZURE_OPENAI_EMBEDDING_DEPLOYMENT,
    openai_api_version=settings.AZURE_OPENAI_API_VERSION,
    openai_api_key=settings.AZURE_OPENAI_API_KEY,
)
```

Never call the Azure OpenAI API directly via `httpx` or `requests`. Always go through
the LangChain wrapper. This ensures tracing, caching, and error handling are consistent.

---

## Auth & Permission Rules

These rules are architectural constraints. Never violate them.

1. Authentication uses hardcoded JWT (HS256) signed with `JWT_SECRET` from env.
   Generate a dev token once with `scripts/generate_dev_token.py` and set it in
   `.env` as `DEV_JWT_TOKEN`. The frontend reads this and attaches it to every request
   as `Authorization: Bearer <token>`.

   **Production migration path:** replace the HS256 secret validation in `auth.py`
   with Azure AD JWKS endpoint verification. All downstream code stays the same.

2. The LangChain agent NEVER has its own credentials for Jira or Confluence.
   It always forwards the user's JWT from the incoming request.

3. Token forwarding pattern — inject into every MCP tool call:
   ```python
   # In agent/tools.py
   def build_tools(user_token: str) -> list:
       # Pass token into each MCP client constructor
       # The MCP client includes it as Authorization: Bearer <token>
   ```

4. Vector DB queries MUST include a permission metadata filter. Never return
   chunks to the LLM without first filtering by the user's allowed scopes.
   Allowed scopes come from the `scopes` claim in the decoded JWT.

5. The frontend never calls Azure OpenAI or any MCP server directly.
   All requests go through the FastAPI backend.

---

## MCP Server Contract

Each MCP server must implement this interface:

```
GET  /health          → { "status": "ok", "service": "<name>" }
GET  /tools           → list of tool definitions (name, description, input_schema)
POST /invoke          → { "tool": "<name>", "input": {...} }
                      → { "output": <tool result> }
```

All POST `/invoke` requests include `Authorization: Bearer <token>` forwarded
from the user's session. Each MCP server validates the token before invoking
the underlying API (Jira, Confluence, filesystem).

---

## Audit Logging

Every LLM call and tool invocation must be logged. The audit log schema is:

```json
{
  "timestamp": "ISO-8601",
  "session_id": "uuid",
  "user_id": "jwt-sub-claim",
  "event_type": "llm_call | tool_invoke | tool_result | error",
  "spec_context": "which feature triggered this",
  "tool_name": "optional — only for tool events",
  "input_tokens": 0,
  "output_tokens": 0,
  "latency_ms": 0,
  "model": "gpt-4o",
  "error": "optional"
}
```

Never log raw prompt content or completion content in production. Log only
token counts and metadata. In development (LANGSMITH_TRACING=true), full
traces go to LangSmith only.

---

## Spec Execution Order

Work through specs strictly in this order. Do not start a spec until all
specs it depends on are merged to main.

```
Phase 1 — Foundation (sequential)
  SPEC-01  Repository & Project Structure
  SPEC-02  Local Development Environment
  SPEC-03  Azure OpenAI Integration

Phase 2 — Test Data (can parallelise)
  SPEC-04  Paperless-ngx Codebase Indexer
  SPEC-05  GitHub Issues → Jira Importer
  SPEC-06  Documentation → Confluence Importer

Phase 3 — Backend Core (sequential)
  SPEC-07  FastAPI Application Scaffold
  SPEC-08  LangChain Agent Core
  SPEC-09  Vector Database Setup

Phase 4 — MCP Servers (can parallelise, depend on SPEC-07)
  SPEC-10  Codebase MCP Server
  SPEC-11  Confluence MCP Server
  SPEC-12  Jira MCP Server

Phase 5 — Auth Layer (sequential, depends on SPEC-07)
  SPEC-16  JWT Authentication
  SPEC-17  Permission-Scoped RAG Retrieval
  SPEC-18  Token Forwarding to MCP Tools

Phase 6 — Features (can parallelise, depend on SPEC-08, 09, 10-12, 16-18)
  SPEC-13  Context-Aware Code Suggestions
  SPEC-14  Automated Documentation Generation
  SPEC-15  Natural Language Database Querying

Phase 7 — Enterprise Layers (can parallelise, depend on Phase 6)
  SPEC-19  Audit Logging
  SPEC-20  Embedding Cache & Incremental Indexing
  SPEC-21  Query Response Cache

Phase 8 — Frontend (can parallelise, depend on Phase 6)
  SPEC-22  CopilotKit Integration
  SPEC-23  Inline Code Suggestion UI
  SPEC-24  Documentation Generation UI
  SPEC-25  NL Query UI

Phase 9 — Deployment (sequential, depends on all above)
  SPEC-26  Private VNet Deployment
  SPEC-27  Docker Production Compose
```

---

## Spec Document Format

Each spec lives in `specs/SPEC-XX-<name>.md`. Before implementing any spec,
write its spec document and commit it to the spec branch. The spec document is
the contract — implementation must match it, not the other way around.

Required sections in every spec document:

```markdown
# SPEC-XX: Title

## Goal
One paragraph. What does this spec deliver and why does it exist.

## Dependencies
List of spec IDs that must be complete before this one starts.

## Scope
Bulleted list of exactly what is in scope.

## Out of Scope
Bulleted list of things explicitly NOT done in this spec.

## Acceptance Criteria
Numbered list of testable conditions that define "done".
Each item must be verifiable by running a command or observing behaviour.

## Technical Design
How it will be built. Enough detail for an agent to implement without ambiguity.

## Test Plan
What tests will be written and what they must assert.

## Files Created / Modified
List every file this spec touches.
```

---

## What NOT to Do

These are hard stops. If you find yourself about to do any of these, stop and
re-read the relevant section of this file.

- **Never commit to main directly** — always use a spec branch
- **Never merge a failing spec** — all tests must pass first
- **Never hardcode secrets, URLs, or model names** — always use config/env
- **Never call Azure OpenAI from the frontend** — backend only
- **Never give the agent master credentials** — always forward user tokens
- **Never skip writing the spec document** — spec doc before implementation
- **Never skip updating the README** — update it on every merge to main
- **Never use `print()` for logging** — use `structlog`
- **Never store auth tokens in localStorage** — in-memory state only, never persisted
- **Never query the vector DB without a permission filter** — scoped retrieval only
- **Never work across two specs in one branch** — one branch per spec
- **Never log raw LLM prompt/completion content in production** — metadata only

---

## Quick Reference

| What | Where |
|------|-------|
| Spec documents | `specs/SPEC-XX-<name>.md` |
| Architecture decisions | `docs/ADR-XXX-<name>.md` |
| Environment variables | `.env.example` |
| Generate dev JWT token | `python scripts/generate_dev_token.py` |
| Pre-merge checks | `scripts/pre-merge-check.sh` |
| Backend tests | `cd backend && pytest tests/ -v` |
| Frontend tests | `cd frontend && npm run test` |
| Start all services | `docker-compose up -d` |
| Check service health | `curl http://localhost:8000/health` |
| View logs | `docker-compose logs -f <service>` |

---

*Last updated: replaced Azure AD auth with local JWT (HS256) for dev simplicity. Production
migration path documented in Auth & Permission Rules. Update this file whenever architectural
decisions change. Changes to CLAUDE.md must be committed to main directly with
the message `[META] update CLAUDE.md: <brief description of change>`.*
