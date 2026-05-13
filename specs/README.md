# Specs

27 spec files for the Enterprise AI Copilot project, organised by phase.

Each spec follows the format defined in `CLAUDE.md` and contains:
Goal, Dependencies, Scope, Out of Scope, Acceptance Criteria, Technical Design,
Test Plan, and Files Created / Modified.

## Execution Order

Work through specs in phase order. Within a phase, specs marked "can parallelise"
may be worked on in separate branches simultaneously.

| Phase | Specs | Parallelisable |
|-------|-------|----------------|
| 1 — Foundation | SPEC-01 → 02 → 03 | No — sequential |
| 2 — Test Data | SPEC-04, 05, 06 | Yes |
| 3 — Backend Core | SPEC-07 → 08 → 09 | No — sequential |
| 4 — MCP Servers | SPEC-10, 11, 12 | Yes |
| 5 — Auth | SPEC-16 → 17 → 18 | No — sequential |
| 6 — Features | SPEC-13, 14, 15 | Yes |
| 7 — Enterprise | SPEC-19, 20, 21 | Yes |
| 8 — Frontend | SPEC-22 → 23, 24, 25 | 23/24/25 parallel after 22 |
| 9 — Deployment | SPEC-26, SPEC-27 | No — sequential |

## Spec Index

### Phase 1 — Foundation
- [SPEC-01](phase-1-foundation/SPEC-01-repo-structure.md) — Repository & Project Structure
- [SPEC-02](phase-1-foundation/SPEC-02-local-dev-env.md) — Local Development Environment
- [SPEC-03](phase-1-foundation/SPEC-03-azure-openai-integration.md) — Azure OpenAI Integration

### Phase 2 — Test Data
- [SPEC-04](phase-2-test-data/SPEC-04-codebase-indexer.md) — Paperless-ngx Codebase Indexer
- [SPEC-05](phase-2-test-data/SPEC-05-github-to-jira-importer.md) — GitHub Issues → Jira Importer
- [SPEC-06](phase-2-test-data/SPEC-06-docs-to-confluence-importer.md) — Documentation → Confluence Importer

### Phase 3 — Backend Core
- [SPEC-07](phase-3-backend-core/SPEC-07-fastapi-scaffold.md) — FastAPI Application Scaffold
- [SPEC-08](phase-3-backend-core/SPEC-08-langchain-agent-core.md) — LangChain Agent Core
- [SPEC-09](phase-3-backend-core/SPEC-09-vector-database.md) — Vector Database Setup

### Phase 4 — MCP Servers
- [SPEC-10](phase-4-mcp-servers/SPEC-10-codebase-mcp-server.md) — Codebase MCP Server
- [SPEC-11](phase-4-mcp-servers/SPEC-11-confluence-mcp-server.md) — Confluence MCP Server
- [SPEC-12](phase-4-mcp-servers/SPEC-12-jira-mcp-server.md) — Jira MCP Server

### Phase 5 — Auth Layer
- [SPEC-16](phase-5-auth/SPEC-16-jwt-authentication.md) — JWT Authentication
- [SPEC-17](phase-5-auth/SPEC-17-permission-scoped-retrieval.md) — Permission-Scoped RAG Retrieval
- [SPEC-18](phase-5-auth/SPEC-18-token-forwarding.md) — Token Forwarding to MCP Tools

### Phase 6 — Features
- [SPEC-13](phase-6-features/SPEC-13-code-suggestions.md) — Context-Aware Code Suggestions
- [SPEC-14](phase-6-features/SPEC-14-doc-generation.md) — Automated Documentation Generation
- [SPEC-15](phase-6-features/SPEC-15-nl-database-query.md) — Natural Language Database Querying

### Phase 7 — Enterprise Layers
- [SPEC-19](phase-7-enterprise/SPEC-19-audit-logging.md) — Audit Logging
- [SPEC-20](phase-7-enterprise/SPEC-20-embedding-cache.md) — Embedding Cache & Incremental Indexing
- [SPEC-21](phase-7-enterprise/SPEC-21-query-cache.md) — Query Response Cache

### Phase 8 — Frontend
- [SPEC-22](phase-8-frontend/SPEC-22-copilotkit-integration.md) — CopilotKit Integration
- [SPEC-23](phase-8-frontend/SPEC-23-code-suggestion-ui.md) — Inline Code Suggestion UI
- [SPEC-24](phase-8-frontend/SPEC-24-doc-generation-ui.md) — Documentation Generation UI
- [SPEC-25](phase-8-frontend/SPEC-25-nl-query-ui.md) — Natural Language Query UI

### Phase 9 — Deployment
- [SPEC-26](phase-9-deployment/SPEC-26-vnet-deployment.md) — Private VNet Deployment
- [SPEC-27](phase-9-deployment/SPEC-27-docker-production.md) — Docker Production Compose
