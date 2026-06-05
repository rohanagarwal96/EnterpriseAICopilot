# Enterprise AI Copilot

An AI-powered assistant built for engineering teams. It plugs into your existing Jira, Confluence, and codebase to answer questions, explain code, generate documentation, and query your database — all through a natural language chat interface.

---

## What It Does

Most developer tools make you switch contexts constantly: search Jira for a ticket, open Confluence for the docs, grep through the codebase, then switch back to your editor. This copilot removes that friction by giving you a single chat interface backed by all three sources at once.

**Three core capabilities:**

- **Code Suggestions** — Paste in a file or describe what you're working on. The copilot searches your indexed codebase for relevant context and suggests improvements, explains patterns, or flags issues — citing the exact files it referenced.

- **Documentation Generation** — Point it at a file path or function name. It reads the code, generates docstrings, Markdown docs, or Confluence-ready pages, and lets you copy the result in one click.

- **Natural Language Database Queries** — Ask questions like "how many documents were processed last week?" in plain English. The copilot translates your question into a safe, read-only SQL query, runs it, and returns the answer as a formatted table.

---

## How It Works

The copilot is built around a **LangChain ReAct agent** backed by **Azure OpenAI (GPT-4o)**. When you send a message, the agent decides which tools to call — searching the codebase, fetching a Confluence page, looking up a Jira issue, or querying the database — then synthesizes the results into a response.

```
Browser (React + CopilotKit)
        │
        │  JWT-authenticated requests
        ▼
FastAPI Backend  ──►  LangChain Agent (GPT-4o via Azure OpenAI)
                              │
                 ┌────────────┼────────────┐
                 ▼            ▼            ▼
           Codebase       Confluence     Jira
           MCP Server     MCP Server     MCP Server
                 │
                 ▼
             Qdrant
          (vector search)
```

**Key design decisions:**

- All requests go through the FastAPI backend. The browser never calls Azure OpenAI or any MCP server directly.
- Every tool call forwards the user's JWT token. The MCP servers validate it before touching Jira or Confluence — the agent never holds master credentials.
- Vector database queries are always filtered by the user's permission scopes from their JWT, so users only see content they're allowed to access.
- Every LLM call and tool invocation is audit-logged (token counts and metadata only — never raw prompt content).

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18 + TypeScript + CopilotKit + Tailwind CSS |
| Backend | Python 3.11 + FastAPI + LangChain + LangGraph |
| LLM | Azure OpenAI GPT-4o (via `AzureChatOpenAI`) |
| Embeddings | Azure OpenAI `text-embedding-3-small` |
| Vector DB | Qdrant (Docker) |
| Cache | Redis (response cache + conversation memory) |
| Task Queue | Celery + Redis (background re-indexing) |
| Auth | HS256 JWT for local dev; Azure AD JWKS for production |
| MCP Servers | Three FastAPI microservices (codebase, Confluence, Jira) |
| Infrastructure | Docker Compose (local) / Azure Container Apps + VNet (production) |

---

## Prerequisites

Before you start, you'll need:

- **Docker Desktop** installed and running
- **Python 3.11+**
- **Node.js 20+**
- An **Azure OpenAI** resource with a `gpt-4o` deployment and a `text-embedding-3-small` deployment
- An **Atlassian** account with API token access to Jira and Confluence (optional — the copilot works without these but those tools will be disabled)

---

## Getting Started

### 1. Clone and configure

```bash
git clone <repo-url>
cd enterprise-ai-copilot

# Copy the environment template and fill in your values
cp .env.example .env
```

Open `.env` and set at minimum:

```bash
AZURE_OPENAI_ENDPOINT=https://<your-resource>.openai.azure.com/
AZURE_OPENAI_API_KEY=<your-key>
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4o
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-3-small
JWT_SECRET=<any-long-random-string-32-chars-minimum>
```

See [Environment Variables](#environment-variables) below for the full list.

### 2. Generate a dev JWT token

The frontend authenticates every request with a JWT. For local development, generate one with:

```bash
python scripts/generate_dev_token.py
```

Copy the printed token into your `.env` as `DEV_JWT_TOKEN`.

### 3. Start all services

```bash
# Pull images and start Qdrant, Redis, Postgres, and all app services
docker-compose up -d
```

This starts everything: the backend API, frontend dev server, three MCP servers, and the infrastructure services. Wait about 20–30 seconds for all health checks to pass.

### 4. Verify everything is up

```bash
curl http://localhost:8000/ready
# Should return: {"status": "ok", "qdrant": "ok", "redis": "ok", "postgres": "ok"}
```

### 5. Open the app

Navigate to **http://localhost:3000** in your browser. The CopilotKit chat sidebar will appear on the right. Start with a question like:

> "What does the `DocumentClassifier` class do?"

---

## Indexing Your Codebase

The copilot's code search is powered by a vector index of your codebase. To populate it, point the indexer at a local checkout of the target repository:

```bash
python embeddings/index_codebase.py --repo-path /path/to/your/repo
```

The indexer chunks the code by language (AST-based for Python, fixed-size for TypeScript, heading-based for Markdown), embeds each chunk, and upserts into Qdrant. It's incremental — re-running only processes changed files. A background Celery job re-indexes automatically every 30 minutes.

To index Confluence docs or import GitHub issues into Jira, use:

```bash
# Import GitHub issues into Jira
python data-import/github_to_jira.py --repo paperless-ngx/paperless-ngx

# Import Markdown docs into Confluence
python data-import/docs_to_confluence.py --docs-dir /path/to/docs
```

---

## Services & Ports

| Service | URL | Description |
|---------|-----|-------------|
| Frontend | http://localhost:3000 | React app + CopilotKit chat UI |
| Backend API | http://localhost:8000 | FastAPI — all client requests go here |
| Codebase MCP | http://localhost:8001 | Semantic code search + file access |
| Confluence MCP | http://localhost:8002 | Confluence search and page retrieval |
| Jira MCP | http://localhost:8003 | Jira issue search and lookup |
| Qdrant | http://localhost:6333 | Vector database dashboard |
| Redis | localhost:6379 | Cache and task queue |
| Postgres | localhost:5432 | Relational database for SQL queries |

---

## Environment Variables

All configuration comes from environment variables. The full reference is in `.env.example`. Never commit `.env`.

| Variable | Required | Description |
|----------|----------|-------------|
| `AZURE_OPENAI_ENDPOINT` | Yes | Your Azure OpenAI resource URL |
| `AZURE_OPENAI_API_KEY` | Yes | Azure OpenAI API key |
| `AZURE_OPENAI_DEPLOYMENT_NAME` | Yes | GPT-4o deployment name |
| `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` | Yes | Embedding model deployment name |
| `JWT_SECRET` | Yes | Secret for signing dev JWTs (32+ chars) |
| `DEV_JWT_TOKEN` | Yes | Pre-generated token (from `generate_dev_token.py`) |
| `ATLASSIAN_DOMAIN` | No | Your Atlassian workspace URL |
| `ATLASSIAN_EMAIL` | No | Atlassian account email |
| `ATLASSIAN_API_TOKEN` | No | Atlassian API token |
| `JIRA_PROJECT_KEY` | No | Jira project key (e.g. `SCRUM`) |
| `CONFLUENCE_SPACE_KEY` | No | Confluence space key |
| `GITHUB_TOKEN` | No | GitHub PAT for issue import |
| `QDRANT_URL` | No | Qdrant URL (default: `http://localhost:6333`) |
| `REDIS_URL` | No | Redis URL (default: `redis://localhost:6379/0`) |
| `DATABASE_URL` | No | Postgres connection string |
| `LANGSMITH_TRACING` | No | Enable LangSmith traces in dev (`true`/`false`) |
| `LANGSMITH_API_KEY` | No | LangSmith API key |

---

## Running Tests

```bash
# Backend unit tests
cd backend
pytest tests/ -v --cov=app --cov-report=term-missing

# Frontend tests, type checking, and linting
cd frontend
npm run test
npm run typecheck
npm run lint

# Integration tests (requires docker-compose up -d first)
pytest tests/integration/ -v

# Full pre-merge check (runs all of the above)
bash scripts/pre-merge-check.sh
```

---

## Production Deployment

The production stack runs on **Azure Container Apps** inside a private VNet, with a private endpoint for Azure OpenAI so traffic never leaves the Azure backbone.

```bash
# Build and push all Docker images
bash scripts/build-all.sh
bash scripts/push-all.sh

# Deploy infrastructure (Bicep)
bash infra/deploy.sh --resource-group <rg> --location eastus

# Start the production compose stack
docker-compose -f docker-compose.prod.yml up -d
```

For a full deployment walkthrough including prerequisites, post-deployment checks, and rollback procedures, see [`docs/deployment.md`](docs/deployment.md).

**Key differences from local dev in production:**
- JWT validation switches from HS256 local secret to Azure AD JWKS endpoint
- LangSmith tracing is disabled (`LANGSMITH_TRACING=false`)
- Frontend is served by nginx (not the Vite dev server)
- All app services run in a private subnet with no public internet access

---

## Project Structure

```
enterprise-ai-copilot/
├── frontend/          # React 18 + CopilotKit UI
├── backend/           # FastAPI + LangChain agent
│   └── app/
│       ├── agent/     # ReAct agent, tools, memory, prompts
│       ├── api/       # Routes and middleware (auth, audit)
│       └── rag/       # Vector retrieval, embedding cache
├── mcp-servers/
│   ├── codebase/      # Semantic code search + file tools
│   ├── confluence/    # Confluence REST API wrapper
│   └── jira/          # Jira REST API wrapper
├── embeddings/        # Indexing scripts and Celery jobs
├── data-import/       # One-time GitHub → Jira, docs → Confluence scripts
├── infra/             # Azure Bicep templates
├── scripts/           # Dev utilities (token generation, pre-merge checks)
└── docs/              # Architecture decisions (ADRs) and deployment guide
```

---

## License

MIT
