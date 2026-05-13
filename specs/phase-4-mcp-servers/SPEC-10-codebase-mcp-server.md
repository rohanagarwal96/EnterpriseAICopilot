# SPEC-10: Codebase MCP Server

## Goal
Build the codebase MCP server — a standalone FastAPI microservice that exposes
file search, symbol lookup, and code retrieval tools over the indexed
paperless-ngx codebase. The LangChain agent calls this server's `/invoke`
endpoint when it needs to answer questions about the codebase.

## Dependencies
- SPEC-07 (MCP server contract established)
- SPEC-09 (Qdrant retriever — called by this server)

## Scope
- `mcp-servers/codebase/` — standalone FastAPI service
- Tool: `search_codebase(query)` — semantic search via Qdrant retriever
- Tool: `get_file(file_path)` — returns raw file content from the cloned repo
- Tool: `list_directory(directory_path)` — lists files in a given directory
- Tool: `get_symbol(symbol_name)` — looks up a function/class by name
- Dockerfile and docker-compose entry for the service
- JWT validation on all `/invoke` requests (uses same `JWT_SECRET`)

## Out of Scope
- Confluence tools (SPEC-11)
- Jira tools (SPEC-12)
- Permission scoping beyond JWT validation (SPEC-17 adds metadata filtering)

## Acceptance Criteria
1. `GET http://localhost:8001/health` returns `{"status": "ok", "service": "mcp-codebase"}`
2. `GET http://localhost:8001/tools` returns a list of 4 tool definitions with names and input schemas
3. `POST /invoke` with `{"tool": "search_codebase", "input": {"query": "document consumer"}}` returns relevant chunks
4. `POST /invoke` without a valid JWT returns HTTP 401
5. `POST /invoke` with an unknown tool name returns HTTP 400 with a descriptive error
6. `get_file` returns the actual file content from `data/paperless-ngx/`
7. The agent stub in SPEC-08 is updated to call this real server instead of returning stub text
8. `pytest mcp-servers/codebase/tests/ -v` passes

## Technical Design

### Service Structure
```
mcp-servers/codebase/
├── main.py           ← FastAPI app
├── tools.py          ← tool implementations
├── auth.py           ← JWT validation (shared pattern with backend)
├── requirements.txt
├── Dockerfile
└── tests/
```

### MCP Contract Implementation
```python
# GET /tools
[
  {
    "name": "search_codebase",
    "description": "Semantic search over the paperless-ngx codebase using embeddings",
    "input_schema": {
      "type": "object",
      "properties": {
        "query": {"type": "string", "description": "Natural language search query"}
      },
      "required": ["query"]
    }
  },
  {
    "name": "get_file",
    "description": "Retrieve the full content of a source file by path",
    "input_schema": {
      "type": "object",
      "properties": {
        "file_path": {"type": "string", "description": "Relative path from repo root"}
      },
      "required": ["file_path"]
    }
  },
  ...
]
```

### Tool Implementations (tools.py)

`search_codebase`: Calls the Qdrant retriever directly (shares the same Qdrant
instance). Returns formatted string of top chunks with file paths and line numbers.

`get_file`: Reads file from `data/paperless-ngx/<file_path>`. Validates path
is within the repo root (no path traversal). Returns file content as string,
truncated to 8000 tokens if necessary.

`list_directory`: Uses `os.listdir` on `data/paperless-ngx/<dir>`. Returns
sorted list of filenames with type indicators (file/directory).

`get_symbol`: Queries Qdrant with `chunk_name` metadata filter matching the
symbol name exactly, then falls back to semantic search if no exact match.

### JWT Auth (auth.py)
```python
from jose import jwt, JWTError
from fastapi import HTTPException, Header
from app.config import get_settings

async def verify_token(authorization: str = Header(...)) -> dict:
    try:
        token = authorization.removeprefix("Bearer ")
        payload = jwt.decode(token, get_settings().jwt_secret,
                             algorithms=[get_settings().jwt_algorithm])
        return payload
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
```

### docker-compose.yml update
```yaml
mcp-codebase:
  build: ./mcp-servers/codebase
  container_name: copilot-mcp-codebase
  ports:
    - "8001:8001"
  volumes:
    - ./data/paperless-ngx:/data/paperless-ngx:ro
  environment:
    - JWT_SECRET=${JWT_SECRET}
    - JWT_ALGORITHM=${JWT_ALGORITHM}
    - QDRANT_URL=http://qdrant:6333
    - AZURE_OPENAI_ENDPOINT=${AZURE_OPENAI_ENDPOINT}
    - AZURE_OPENAI_API_KEY=${AZURE_OPENAI_API_KEY}
    - AZURE_OPENAI_EMBEDDING_DEPLOYMENT=${AZURE_OPENAI_EMBEDDING_DEPLOYMENT}
    - AZURE_OPENAI_API_VERSION=${AZURE_OPENAI_API_VERSION}
  networks:
    - copilot-net
  depends_on:
    qdrant:
      condition: service_healthy
```

### Wiring back to SPEC-08 agent
Update `backend/app/agent/tools.py` to replace the `search_codebase` stub
with a real HTTP call to `http://mcp-codebase:8001/invoke`.

## Test Plan

`tests/unit/test_codebase_tools.py`:
- Assert `search_codebase` formats Qdrant results correctly (mocked retriever)
- Assert `get_file` rejects path traversal attempts (`../../etc/passwd`)
- Assert `get_file` returns truncated content for large files
- Assert unknown tool name returns 400

`tests/unit/test_codebase_auth.py`:
- Assert valid JWT passes auth
- Assert expired/invalid JWT returns 401
- Assert missing Authorization header returns 401

## Files Created / Modified
```
mcp-servers/codebase/
├── main.py            (new)
├── tools.py           (new)
├── auth.py            (new)
├── requirements.txt   (new)
├── Dockerfile         (new)
└── tests/
    ├── test_tools.py  (new)
    └── test_auth.py   (new)
docker-compose.yml     (updated — mcp-codebase service)
backend/app/agent/tools.py  (updated — search_codebase stub replaced)
```
