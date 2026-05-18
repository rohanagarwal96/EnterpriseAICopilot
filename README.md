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
| SPEC-01 | Repository & Project Structure | spec/01-repo-structure | ✅ Complete |
| SPEC-02 | Local Development Environment | spec/02-local-dev-env | ✅ Complete |
| SPEC-03 | Azure OpenAI Integration | spec/03-azure-openai-integration | ✅ Complete |
| SPEC-04 | Paperless-ngx Codebase Indexer | spec/04-codebase-indexer | ✅ Complete |
| SPEC-05 | GitHub Issues → Jira Importer | spec/05-github-to-jira | ✅ Complete |
| SPEC-06 | Documentation → Confluence Importer | spec/06-docs-to-confluence | ✅ Complete |
| SPEC-07 | FastAPI Application Scaffold | spec/07-fastapi-scaffold | ✅ Complete |
| SPEC-08 | LangChain Agent Core | spec/08-langchain-agent-core | ✅ Complete |
| SPEC-09 | Vector Database Setup | spec/09-vector-database | ✅ Complete |
| SPEC-10 | Codebase MCP Server | spec/10-codebase-mcp-server | ✅ Complete |
| SPEC-11 | Confluence MCP Server | spec/11-confluence-mcp-server | ✅ Complete |
| SPEC-12 | Jira MCP Server | spec/12-jira-mcp-server | ✅ Complete |
| SPEC-13 | Context-Aware Code Suggestions | spec/13-code-suggestions | ✅ Complete |
| SPEC-14 | Automated Documentation Generation | spec/14-doc-generation | ✅ Complete |
| SPEC-15 | Natural Language Database Querying | spec/15-nl-database-query | ✅ Complete |
| SPEC-16 | JWT Authentication | spec/16-jwt-authentication | ✅ Complete |
| SPEC-17 | Permission-Scoped RAG Retrieval | spec/17-permission-scoped-retrieval | ✅ Complete |
| SPEC-18 | Token Forwarding to MCP Tools | spec/18-token-forwarding | ✅ Complete |
| SPEC-19 | Audit Logging | spec/19-audit-logging | ✅ Complete |
| SPEC-20 | Embedding Cache & Incremental Indexing | spec/20-embedding-cache | ✅ Complete |
| SPEC-21 | Query Response Cache | spec/21-query-cache | ✅ Complete |
| SPEC-22 | CopilotKit Integration | spec/22-copilotkit-integration | ✅ Complete |
| SPEC-23 | Inline Code Suggestion UI | spec/23-code-suggestion-ui | ✅ Complete |
| SPEC-24 | Documentation Generation UI | spec/24-doc-generation-ui | ✅ Complete |
| SPEC-25 | NL Query UI | spec/25-nl-query-ui | ✅ Complete |
| SPEC-26 | Private VNet Deployment | spec/26-vnet-deployment | ✅ Complete |
| SPEC-27 | Docker Production Compose | spec/27-docker-production | ✅ Complete |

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

### SPEC-02 — Local Development Environment (merged: 2026-05-13)
- Updated docker-compose.yml: healthchecks on all three infra services, copilot-net bridge network, container names (copilot-qdrant/redis/postgres), redis_data volume, postgres env-var credentials, init.sql mount
- Added scripts/setup-local.sh (venv creation, image pull, docker compose up --wait)
- Added scripts/reset-local.sh (docker compose down -v)
- Added requirements-dev.txt and repo-root .venv (requests, docker, psycopg2, redis, python-jose, python-dotenv)
- Updated pre-merge-check.sh: venv activation, Docker health guard for integration tests
- Added tests/integration/test_infrastructure.py: 4 tests, all passing
- Unskipped tests/test_generate_token.py: 3 tests now passing
- Tests: 10 passing (1 backend + 5 unit + 4 integration), exit 0

### SPEC-03 — Azure OpenAI Integration (merged: 2026-05-13)
- Added backend/app/config.py: pydantic-settings Settings class + get_settings() cached factory
- Added backend/app/llm.py: get_llm() AzureChatOpenAI singleton with max_retries=3
- Added backend/app/embeddings.py: get_embeddings() AzureOpenAIEmbeddings singleton
- Added backend/app/callbacks.py: TokenTrackingCallback logs token usage via stdlib logging
- Added langchain-openai, langchain, langchain-core to backend/requirements.txt
- Added root pyproject.toml for mypy config; backend/pyproject.toml: pydantic plugin + langchain stubs
- Tests: 12 unit (5 config + 3 llm + 2 embeddings + 2 callbacks) + 2 Azure integration, all passing

### SPEC-04 — Paperless-ngx Codebase Indexer (merged: 2026-05-13)
- Added embeddings/chunkers/: python (AST), ts (fixed-size 300 tokens/50 overlap), markdown (heading-based)
- Added embeddings/utils.py: content_hash (SHA-256), count_tokens (tiktoken cl100k_base), detect_language
- Added embeddings/qdrant_helper.py: ensure_collection, get_existing_hashes, upsert, delete
- Added embeddings/index_codebase.py: typer CLI pipeline with rich progress + hash-based dedup
- Qdrant collection 'codebase' populated with 5,591 points from paperless-ngx (~70k LOC)
- Fixed AzureOpenAIEmbeddings parameter: deployment= (canonical field, mypy strict)
- Tests: 21 chunking + 5 dedup unit tests + 3 e2e integration tests, all passing

### SPEC-05 — GitHub Issues → Jira Importer (merged: 2026-05-13)
- Added data-import/adf_converter.py: markdown_to_adf (paragraph-based ADF conversion)
- Added data-import/github_to_jira.py: typer CLI, GitHub pagination with rate-limit guard, Jira Basic Auth, 0.2s throttle, exponential back-off on 429, crash-safe idempotency
- Idempotency via data-import/imported_issues.json (gitignored); re-run creates 0 new tickets
- Note: paperless-ngx has ~5 open GitHub issues currently; used state=all to import 20 for testing
- Tests: 12 mapping/ADF + 7 pagination/rate-limit unit tests = 19 passing

### SPEC-06 — Documentation → Confluence Importer (merged: 2026-05-14)
- Added data-import/md_to_confluence.py: Markdown → Confluence storage format via md2cf/mistune
- Added data-import/docs_to_confluence.py: typer CLI, 3-section hierarchy (Docs/DevRef/ADRs), title-based idempotency, 0.5s throttle, exponential backoff on 429
- Added data-import/adrs/: 5 pre-written ADR files referencing real paperless-ngx architecture
- Created 20 Confluence pages in SCRUM space: 3 parent sections + 12 docs + 5 ADRs
- Tests: 3 converter + 3 hierarchy unit tests = 6 passing

### SPEC-07 — FastAPI Application Scaffold (merged: 2026-05-14)
- Added backend/app/main.py: create_app() factory with CORS, structlog middleware, global error handler
- Added GET /health (always 200) and GET /ready (async Qdrant/Redis/Postgres checks, returns 200/503)
- Added POST /api/chat, /api/docs/generate, /api/query stubs (501)
- Added backend/app/db/session.py: SQLAlchemy 2.0 async engine + async_sessionmaker
- Added backend/Dockerfile; docker-compose backend service with health check
- All three dependency checks (qdrant, redis, postgres) return ok in /ready
- Tests: 12 unit tests passing; curl /health → 200, POST /api/chat → 501

### SPEC-08 — LangChain Agent Core (merged: 2026-05-14)
- Added backend/app/agent/: core.py (build_agent factory), tools.py (3 stub tools), memory.py (AsyncRedisSaver), prompts.py (system prompt)
- Added backend/app/models/chat.py: ChatRequest Pydantic model (message, session_id, user_token)
- Replaced POST /api/chat 501 stub with SSE streaming route using astream_events(version="v2")
- Conversation history persisted in Redis Stack via AsyncRedisSaver; lifespan init on startup
- Memory verified: follow-up "what did I just ask?" returns prior question; persists across restart; new session_id starts fresh
- Updated docker-compose.yml: redis image → redis/redis-stack-server:latest (RediSearch modules required by langgraph-checkpoint-redis)
- Tests: 12 unit tests passing (36 total backend unit); curl --no-buffer POST /api/chat streams tokens

### SPEC-09 — Vector Database Setup (merged: 2026-05-14)
- Fixed SPEC-04 gap: added "content": ch.text to Qdrant payload in embeddings/index_codebase.py; re-indexed 5,594 codebase chunks with --full-reindex
- Added backend/app/rag/: models.py (RetrievedChunk), qdrant_client.py (AsyncQdrantClient singleton + ensure_collection), cache.py (Redis query cache with hash_query), retriever.py (retrieve() function)
- retrieve() uses query_points() (qdrant-client 1.18+ API), MatchAny scope filter, Redis cache keyed by hash(query+sorted_scopes)
- Integration conftest resets Redis singleton between tests to handle Windows event loop lifecycle
- Tests: 20 unit tests (6 retriever + 8 cache + 4 qdrant_client + 2 models) + 3 integration tests passing against live Qdrant; 56 backend unit total

### SPEC-10 — Codebase MCP Server (merged: 2026-05-14)
- Built mcp-codebase FastAPI service on port 8001
- Tools: search_codebase (Qdrant semantic), get_file, list_directory, get_symbol
- JWT auth on /invoke; path-traversal guard uses Path.is_relative_to()
- Backend agent updated: MCPClient helper + 4 real codebase tools (+ 2 stubs for SPEC-11/12)
- Tests: 16 MCP server tests + 3 backend tool tests, all passing

### SPEC-11 — Confluence MCP Server (merged: 2026-05-14)
- Built mcp-confluence FastAPI service on port 8002
- Tools: search_confluence (CQL), get_page, get_page_by_title, list_space_pages
- HTML stripped with BeautifulSoup; env-based Atlassian Basic Auth
- Integration tests marked @pytest.mark.integration (skip without real credentials)
- Backend agent now has 9 tools (4 codebase + 4 confluence + 1 jira stub)

### SPEC-12 — Jira MCP Server (merged: 2026-05-14)
- Built mcp-jira FastAPI service on port 8003
- Tools: search_jira, get_issue, list_open_issues, get_recent_issues
- ADF-to-text parser handles paragraphs, lists, headings, code blocks
- Integration tests marked @pytest.mark.integration (skip without real credentials)
- Backend agent now has all 12 tools — Phase 4 complete

### SPEC-16 — JWT Authentication (merged: 2026-05-14)
- GET /health and /ready remain public; POST /api/chat requires Bearer JWT
- Missing/expired/malformed tokens return 401 with typed error dict
- UserContext(user_id, scopes, raw_token) available in every authenticated route
- ChatRequest.user_token removed — token comes exclusively from Authorization header
- Tests: 6 auth middleware + 3 route protection, all passing

### SPEC-17 — Permission-Scoped Retrieval (merged: 2026-05-14)
- get_tools() now accepts user_scopes and returns only permitted tools
- codebase:read → 4 tools, confluence:read → 4 tools, jira:read → 4 tools
- RAG retriever refactored: SCOPE_COLLECTION_MAP drives collection selection (no Qdrant metadata filter)
- Empty/unknown scopes → 0 tools returned, 0 Qdrant queries made
- Tests: 4 retrieval + 3 scope map + 5 tool scope-gating + 3 agent core

### SPEC-18 — Token Forwarding to MCP Tools (merged: 2026-05-14)
- MCPClient extracted to backend/app/agent/mcp_client.py with factory functions
- MCPAuthError raised on HTTP 401 from any MCP server; caught per-tool as user-facing string
- Other MCP HTTP errors propagate to the chat route's global exception handler
- tools.py now imports MCPClient from mcp_client (ToolError and inline class removed)
- Tests: 4 mcp_client unit tests + 5 tools scope-gating tests, all passing
- Phase 5 complete

### SPEC-13 — Context-Aware Code Suggestions (merged: 2026-05-14)
- Added FileContext model (current_file_path, current_file_content truncated at 2000 chars, cursor_line)
- Extended ChatRequest with mode (default/code/docs/query) and optional FileContext
- Renamed SYSTEM_PROMPT → DEFAULT_PROMPT; added CODE_SUGGESTION_PROMPT (instructs search_codebase first, cite file paths)
- Added placeholder DOC_GENERATION_PROMPT and NL_QUERY_PROMPT (replaced by SPEC-14/15)
- Added SYSTEM_PROMPTS dict and mode param to build_agent; unknown modes fall back to DEFAULT_PROMPT
- Chat route: prepends file path/cursor/content header to LLM message; pre-warms RAG cache in code mode
- Tests: 16 unit tests + 2 integration tests

### SPEC-14 — Automated Documentation Generation (merged: 2026-05-14)
- Added DocGenerationRequest model (file_path+symbol or source_code, format enum, model_validator)
- Added DOC_GENERATION_PROMPT (instructs get_file first, search_codebase for related code)
- Added build_doc_prompt helper + _format_instructions (docstring/markdown/confluence rules)
- Added backend/app/utils/md_to_confluence.py (Confluence storage format converter)
- Replaced /api/docs/generate 501 stub: ainvoke in mode=docs, extract last AIMessage, convert if confluence
- Tests: 15 unit tests + 2 integration tests

### SPEC-15 — Natural Language Database Querying (merged: 2026-05-15)
- Added QueryRequest model (question + session_id)
- Added NL_QUERY_PROMPT (SELECT-only rules, explain before run, Markdown table format)
- Added sql_safety.py: is_safe_query (keyword scan + sqlparse) + SafeQuerySQLDataBaseTool
- Added sql_tools.py: get_sql_tools() builds SQLDatabaseToolkit with safe executor
- Updated build_agent: injects SQL tools when mode='query' only
- Replaced /api/query 501 stub: ainvoke in mode=query, extract last AIMessage
- Tests: 14 unit tests + 2 integration tests
- Phase 6 complete

### SPEC-19 — Audit Logging (merged: 2026-05-15)
- Added app/api/middleware/audit.py: AuditEvent, scrub_pii, _audit_log deque, AuditCallbackHandler
- AuditCallbackHandler: logs llm_call/tool_invoke/tool_result/error; never logs prompt/completion content
- build_agent now returns (agent, audit_cb) tuple; user_id param added
- All three routes (chat, docs, query) wire audit callback via RunnableConfig callbacks
- Added GET /api/admin/audit-log (auth-protected, returns last 100 events)
- Tests: 10 new unit tests (8 callback + 2 endpoint), 136 total passing

### SPEC-20 — Embedding Cache & Incremental Indexing (merged: 2026-05-15)
- Added backend/app/rag/embed_cache.py: Redis-backed embedding cache (embed_batch_with_cache)
- Added backend/app/worker/: Celery app + index_codebase_incremental task (30-min schedule)
- embed_fn injection into run_indexer — embeddings/index_codebase.py unchanged
- Added GET /api/admin/index-status (returns last run timestamp, counts, error)
- Docker: celery-worker + celery-beat services with embeddings/ volume mount
- Tests: 9 new unit tests (4 embed_cache + 3 celery_tasks + 2 index_status), 145 total passing

### SPEC-21 — Query Response Cache (merged: 2026-05-15)
- Added backend/app/cache/response_cache.py: make_response_key, response_cache_get/set, get_stats
- Mode-based TTLs: code=30m, docs=60m, query=15m, default=30m; key includes scopes for isolation
- Chat route: cache hit streams cached text as single SSE chunk; miss accumulates and caches on success
- NL query route: cache hit returns answer dict; miss caches non-empty answers
- ChatRequest.no_cache: bool = False — bypasses both read and write
- Added GET /api/admin/cache-stats (hits, misses, writes, hit_rate)
- Tests: 12 new unit tests, all passing

### SPEC-22 — CopilotKit Integration (merged: 2026-05-15)
- Scaffolded React 18 + Vite + TypeScript + Tailwind frontend in `frontend/`
- CopilotKit chat sidebar wired to FastAPI backend via `/api/copilotkit`
- JWT forwarded from `VITE_DEV_JWT_TOKEN` env var on every request (in-memory, never localStorage)
- `CopilotKitRemoteEndpoint` + `LangGraphAGUIAgent` (copilotkit 0.1.89) with per-request agent factory
- `CopilotKitAuthMiddleware` validates JWT on `/api/copilotkit/*` paths (early 401 rejection)
- Frontend Dockerfile (Node 20 Alpine) + docker-compose `frontend` service added
- Tests: 5 frontend unit tests; 5 new backend middleware tests; 170 backend unit tests passing

### SPEC-23 — Inline Code Suggestion UI (merged: 2026-05-15)
- 3-tab layout (Code Editor / Doc Generator / NL Query) in App.tsx
- CodeEditorPanel: file path input + code textarea + Get Suggestions button
- useCopilotReadable exposes editor state to CopilotKit sidebar chat
- useCopilotAction("suggestCodeImprovement") handles sidebar-triggered suggestions
- streamChat utility: native fetch + ReadableStream SSE parsing with error handling
- AttributionTag: deduplicated file:line regex + blue badge component
- Tests: 32 frontend unit tests passing

### SPEC-24 — Documentation Generation UI (merged: 2026-05-15)
- useSessionId hook extracted (shared by CodeEditorPanel and DocGeneratorPanel)
- DocGeneratorPanel: file path, optional symbol, format selector (docstring/markdown/confluence)
- POST /api/docs/generate via Axios apiClient (JSON response, not SSE)
- react-markdown renders markdown output; pre block for docstring and confluence
- Copy-to-clipboard with 2-second "Copied!" confirmation
- Doc Generator tab now live in 3-tab layout (was placeholder)
- Tests: 43 frontend unit tests passing

### SPEC-25 — NL Query UI (merged: 2026-05-15)
- Added NLQueryPanel with two-column layout (history sidebar + query area)
- Example chips visible when input is empty; hidden when user starts typing
- ReactMarkdown renders prose answers and Markdown tables with Tailwind styling
- Copy button with 2-second confirmation reset
- SQL toggle rendered only when backend answer includes a ```sql``` block
- In-memory session history; clicking a history item repopulates the input
- Tests: 11 passing, 0 failing

### SPEC-27 — Docker Production Compose (merged: 2026-05-18)
- Added `docker-compose.prod.yml` with resource limits for all 10 services
- Multi-stage `Dockerfile.prod` for backend, frontend, and all 3 MCP servers
- Frontend served by `nginx:alpine` (not Vite dev server); `nginx.conf` with SPA routing and `/api/` reverse proxy
- Celery worker and beat included in production compose with `LANGSMITH_TRACING=false`
- `codebase_data` named volume replaces bind mount for mcp-codebase
- `scripts/build-all.sh` and `scripts/push-all.sh` for image management
- `requirements-prod.txt` for all services (excludes ruff, mypy, pytest from prod images)
- Redis override uses `redis-stack-server` to preserve RediSearch module for langgraph
- Integration test suite: 4 tests verifying health checks, nginx Server header, and prod env vars — skip guard detects when prod stack is not running
- Tests: 163 backend unit + 56 root unit + 7 integration passing; 4 prod compose tests pass when prod stack is live

### SPEC-26 — Private VNet Deployment (merged: 2026-05-18)
- Added `infra/vnet.bicep`: VNet (10.0.0.0/16), 3 subnets (app/data/pe), 3 NSGs, NAT Gateway with static public IP
- Added `infra/openai.bicep`: private endpoint for Azure OpenAI, private DNS zone + VNet link + DNS zone group
- Added `infra/container-apps.bicep`: Log Analytics workspace, Container Apps Environment in app-subnet, 5 container apps (frontend external, backend+MCP internal)
- Added `infra/main.bicep`: orchestrator — `bicep build --file infra/main.bicep` passes, produces valid ARM JSON
- Added `infra/deploy.sh`: `bash infra/deploy.sh --resource-group <rg> --location eastus` CLI wrapper
- Added `docs/deployment.md`: architecture diagram, prerequisites, numbered runbook, post-deployment checklist (5 acceptance criteria), rollback procedure
- Updated `.env.example`: added `AZURE_SUBSCRIPTION_ID` and `ACR_NAME`
- Bicep CLI v0.43.8 installed via winget; `bicep build` exits 0 — all Bicep syntax valid
