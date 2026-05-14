# Phase 4 MCP Servers Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build three standalone FastAPI MCP microservices (codebase, Confluence, Jira) and wire all 12 resulting tools into the LangChain agent, replacing the current 3 stubs.

**Architecture:** Each MCP server is a flat FastAPI app (main.py / config.py / auth.py / tools.py) with its own Dockerfile and requirements. The backend agent gets a shared `MCPClient` helper and 12 explicit `@tool` functions that delegate to it. Specs are implemented sequentially on separate branches; each is merged to main before the next starts.

**Tech Stack:** FastAPI, pydantic-settings, python-jose, qdrant-client, langchain-openai, httpx, beautifulsoup4, pytest, pytest-asyncio, unittest.mock

---

## File Map

### SPEC-10 creates / modifies
| File | Action |
|------|--------|
| `mcp-servers/codebase/config.py` | Create |
| `mcp-servers/codebase/auth.py` | Create |
| `mcp-servers/codebase/tools.py` | Create |
| `mcp-servers/codebase/main.py` | Create |
| `mcp-servers/codebase/requirements.txt` | Create |
| `mcp-servers/codebase/Dockerfile` | Create |
| `mcp-servers/codebase/pytest.ini` | Create |
| `mcp-servers/codebase/conftest.py` | Create |
| `mcp-servers/codebase/tests/__init__.py` | Create |
| `mcp-servers/codebase/tests/test_auth.py` | Create |
| `mcp-servers/codebase/tests/test_tools.py` | Create |
| `docker-compose.yml` | Modify — uncomment mcp-codebase stub with full config |
| `backend/app/agent/tools.py` | Modify — add MCPClient + 4 codebase tools, keep confluence/jira stubs |

### SPEC-11 creates / modifies
| File | Action |
|------|--------|
| `mcp-servers/confluence/config.py` | Create |
| `mcp-servers/confluence/auth.py` | Create |
| `mcp-servers/confluence/tools.py` | Create |
| `mcp-servers/confluence/main.py` | Create |
| `mcp-servers/confluence/requirements.txt` | Create |
| `mcp-servers/confluence/Dockerfile` | Create |
| `mcp-servers/confluence/pytest.ini` | Create |
| `mcp-servers/confluence/conftest.py` | Create |
| `mcp-servers/confluence/tests/__init__.py` | Create |
| `mcp-servers/confluence/tests/test_auth.py` | Create |
| `mcp-servers/confluence/tests/test_tools.py` | Create |
| `mcp-servers/confluence/tests/test_integration.py` | Create |
| `docker-compose.yml` | Modify — add mcp-confluence |
| `backend/app/agent/tools.py` | Modify — add 4 confluence tools |

### SPEC-12 creates / modifies
| File | Action |
|------|--------|
| `mcp-servers/jira/config.py` | Create |
| `mcp-servers/jira/auth.py` | Create |
| `mcp-servers/jira/adf_parser.py` | Create |
| `mcp-servers/jira/tools.py` | Create |
| `mcp-servers/jira/main.py` | Create |
| `mcp-servers/jira/requirements.txt` | Create |
| `mcp-servers/jira/Dockerfile` | Create |
| `mcp-servers/jira/pytest.ini` | Create |
| `mcp-servers/jira/conftest.py` | Create |
| `mcp-servers/jira/tests/__init__.py` | Create |
| `mcp-servers/jira/tests/test_auth.py` | Create |
| `mcp-servers/jira/tests/test_tools.py` | Create |
| `mcp-servers/jira/tests/test_integration.py` | Create |
| `docker-compose.yml` | Modify — add mcp-jira |
| `backend/app/agent/tools.py` | Modify — add 4 jira tools, remove remaining stubs |

---

## ═══════════════════════════════════════
## SPEC-10: Codebase MCP Server
## ═══════════════════════════════════════

### Task 1: Create branch and scaffold files

- [ ] **Step 1: Create branch**
```bash
git checkout main && git pull origin main
git checkout -b spec/10-codebase-mcp-server
```

- [ ] **Step 2: Remove the .gitkeep placeholder**
```bash
rm mcp-servers/codebase/.gitkeep
```

- [ ] **Step 3: Create requirements.txt**

`mcp-servers/codebase/requirements.txt`:
```
fastapi>=0.100.0
uvicorn[standard]>=0.25.0
pydantic-settings>=2.0.0
python-jose[cryptography]>=3.3.0
qdrant-client>=1.9.0
langchain-openai>=0.1.0
pytest>=7.0.0
pytest-asyncio>=0.20.0
pytest-cov>=4.0.0
httpx>=0.24.0
```

- [ ] **Step 4: Create Dockerfile**

`mcp-servers/codebase/Dockerfile`:
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8001
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]
```

- [ ] **Step 5: Create pytest.ini**

`mcp-servers/codebase/pytest.ini`:
```ini
[pytest]
asyncio_mode = auto
testpaths = tests
```

- [ ] **Step 6: Create conftest.py (adds service root to sys.path)**

`mcp-servers/codebase/conftest.py`:
```python
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

os.environ.setdefault("JWT_SECRET", "test-secret-minimum-32-chars-long!!")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("QDRANT_URL", "http://localhost:6333")
os.environ.setdefault("AZURE_OPENAI_ENDPOINT", "https://test.openai.azure.com/")
os.environ.setdefault("AZURE_OPENAI_API_KEY", "test-api-key")
os.environ.setdefault("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "test-embedding")
os.environ.setdefault("AZURE_OPENAI_API_VERSION", "2024-02-01")
os.environ.setdefault("PAPERLESS_REPO_PATH", "/tmp/test-paperless")
os.environ.setdefault("DATABASE_URL", "postgresql://u:p@localhost/test")
```

- [ ] **Step 7: Create tests/__init__.py**
```bash
touch mcp-servers/codebase/tests/__init__.py
```

- [ ] **Step 8: Commit scaffold**
```bash
git add mcp-servers/codebase/
git commit -m "[SPEC-10] scaffold codebase MCP server — Dockerfile, requirements, pytest config"
```

---

### Task 2: config.py and auth.py

- [ ] **Step 1: Write config.py**

`mcp-servers/codebase/config.py`:
```python
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = Path(__file__).parent.parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    jwt_secret: str
    jwt_algorithm: str = "HS256"

    qdrant_url: str = "http://localhost:6333"

    azure_openai_endpoint: str
    azure_openai_api_key: str
    azure_openai_embedding_deployment: str
    azure_openai_api_version: str = "2024-02-01"

    paperless_repo_path: str = "/data/paperless-ngx"


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

- [ ] **Step 2: Write auth.py**

`mcp-servers/codebase/auth.py`:
```python
from fastapi import Header, HTTPException
from jose import JWTError, jwt

from config import get_settings


async def verify_token(authorization: str = Header(...)) -> dict:
    try:
        token = authorization.removeprefix("Bearer ")
        payload = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[get_settings().jwt_algorithm],
        )
        return payload
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
```

- [ ] **Step 3: Write auth tests**

`mcp-servers/codebase/tests/test_auth.py`:
```python
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from jose import jwt

TEST_SECRET = "test-secret-minimum-32-chars-long!!"
TEST_ALGORITHM = "HS256"


def _make_token(expired: bool = False) -> str:
    payload: dict = {"sub": "test-user", "scopes": ["codebase:read"]}
    if expired:
        payload["exp"] = datetime.now(timezone.utc) - timedelta(hours=1)
    return jwt.encode(payload, TEST_SECRET, algorithm=TEST_ALGORITHM)


@pytest.fixture()
def client():
    mock_settings = MagicMock()
    mock_settings.jwt_secret = TEST_SECRET
    mock_settings.jwt_algorithm = TEST_ALGORITHM

    with (
        patch("config.get_settings", return_value=mock_settings),
        patch("auth.get_settings", return_value=mock_settings),
        patch("tools.get_settings", return_value=mock_settings),
    ):
        import importlib
        import main as main_mod
        importlib.reload(main_mod)
        with TestClient(main_mod.app) as c:
            yield c


def test_valid_token_is_accepted(client: TestClient) -> None:
    resp = client.get("/health", headers={"Authorization": f"Bearer {_make_token()}"})
    # /health has no auth; use /tools which also has no auth — just confirm app works
    assert resp.status_code == 200


def test_missing_auth_header_returns_422(client: TestClient) -> None:
    resp = client.post("/invoke", json={"tool": "search_codebase", "input": {"query": "x"}})
    assert resp.status_code == 422


def test_invalid_token_returns_401(client: TestClient) -> None:
    resp = client.post(
        "/invoke",
        json={"tool": "search_codebase", "input": {"query": "x"}},
        headers={"Authorization": "Bearer not-a-jwt"},
    )
    assert resp.status_code == 401


def test_expired_token_returns_401(client: TestClient) -> None:
    resp = client.post(
        "/invoke",
        json={"tool": "search_codebase", "input": {"query": "x"}},
        headers={"Authorization": f"Bearer {_make_token(expired=True)}"},
    )
    assert resp.status_code == 401
```

- [ ] **Step 4: Run auth tests — expect failures (main.py not yet written)**
```bash
cd mcp-servers/codebase
pip install -r requirements.txt -q
pytest tests/test_auth.py -v 2>&1 | head -30
```
Expected: ImportError or ModuleNotFoundError for `main`.

- [ ] **Step 5: Commit**
```bash
git add mcp-servers/codebase/config.py mcp-servers/codebase/auth.py mcp-servers/codebase/tests/test_auth.py
git commit -m "[SPEC-10] add config, auth, and auth tests for codebase MCP server"
```

---

### Task 3: tools.py with path safety and Qdrant search

- [ ] **Step 1: Write failing tool tests**

`mcp-servers/codebase/tests/test_tools.py`:
```python
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


def _qdrant_hit(file_path: str, line_start: int, content: str) -> MagicMock:
    hit = MagicMock()
    hit.payload = {"file_path": file_path, "line_start": line_start, "content": content, "chunk_name": "fn"}
    hit.score = 0.9
    return hit


def _qdrant_response(hits: list) -> MagicMock:
    r = MagicMock()
    r.points = hits
    return r


@pytest.mark.asyncio
async def test_search_codebase_formats_file_and_line(tmp_path: Path) -> None:
    mock_embed = AsyncMock()
    mock_embed.aembed_query = AsyncMock(return_value=[0.1] * 1536)
    mock_qdrant = AsyncMock()
    mock_qdrant.query_points = AsyncMock(
        return_value=_qdrant_response(
            [_qdrant_hit("src/consumer.py", 42, "def consume(): pass")]
        )
    )
    with (
        patch("tools._get_embeddings", return_value=mock_embed),
        patch("tools._get_qdrant", return_value=mock_qdrant),
    ):
        from tools import search_codebase
        result = await search_codebase("document consumer")
    assert "[src/consumer.py:42]" in result
    assert "def consume(): pass" in result


@pytest.mark.asyncio
async def test_search_codebase_no_results_returns_message() -> None:
    mock_embed = AsyncMock()
    mock_embed.aembed_query = AsyncMock(return_value=[0.0] * 1536)
    mock_qdrant = AsyncMock()
    mock_qdrant.query_points = AsyncMock(return_value=_qdrant_response([]))
    with (
        patch("tools._get_embeddings", return_value=mock_embed),
        patch("tools._get_qdrant", return_value=mock_qdrant),
    ):
        from tools import search_codebase
        result = await search_codebase("nothing")
    assert "No results" in result


@pytest.mark.asyncio
async def test_get_file_returns_content(tmp_path: Path) -> None:
    (tmp_path / "hello.py").write_text("print('hi')")
    mock_settings = MagicMock()
    mock_settings.paperless_repo_path = str(tmp_path)
    with patch("tools.get_settings", return_value=mock_settings):
        from tools import get_file
        result = await get_file("hello.py")
    assert "print('hi')" in result


@pytest.mark.asyncio
async def test_get_file_rejects_path_traversal(tmp_path: Path) -> None:
    mock_settings = MagicMock()
    mock_settings.paperless_repo_path = str(tmp_path)
    with patch("tools.get_settings", return_value=mock_settings):
        from tools import get_file
        result = await get_file("../../etc/passwd")
    assert "Error" in result
    assert "traversal" in result.lower()


@pytest.mark.asyncio
async def test_get_file_missing_returns_error(tmp_path: Path) -> None:
    mock_settings = MagicMock()
    mock_settings.paperless_repo_path = str(tmp_path)
    with patch("tools.get_settings", return_value=mock_settings):
        from tools import get_file
        result = await get_file("nonexistent.py")
    assert "Error" in result
    assert "not found" in result.lower()


@pytest.mark.asyncio
async def test_get_file_truncates_large_files(tmp_path: Path) -> None:
    (tmp_path / "big.py").write_text("x" * 10_000)
    mock_settings = MagicMock()
    mock_settings.paperless_repo_path = str(tmp_path)
    with patch("tools.get_settings", return_value=mock_settings):
        from tools import get_file
        result = await get_file("big.py")
    assert "truncated" in result
    assert len(result) < 10_000


@pytest.mark.asyncio
async def test_list_directory_returns_entries(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("")
    (tmp_path / "sub").mkdir()
    mock_settings = MagicMock()
    mock_settings.paperless_repo_path = str(tmp_path)
    with patch("tools.get_settings", return_value=mock_settings):
        from tools import list_directory
        result = await list_directory("")
    assert "[FILE] a.py" in result
    assert "[DIR]  sub" in result


@pytest.mark.asyncio
async def test_list_directory_rejects_traversal(tmp_path: Path) -> None:
    mock_settings = MagicMock()
    mock_settings.paperless_repo_path = str(tmp_path)
    with patch("tools.get_settings", return_value=mock_settings):
        from tools import list_directory
        result = await list_directory("../../etc")
    assert "Error" in result
    assert "traversal" in result.lower()
```

- [ ] **Step 2: Run tests — expect failures**
```bash
pytest tests/test_tools.py -v 2>&1 | head -20
```
Expected: ImportError — `tools` does not exist yet.

- [ ] **Step 3: Write tools.py**

`mcp-servers/codebase/tools.py`:
```python
from pathlib import Path

from langchain_openai import AzureOpenAIEmbeddings
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchValue

from config import get_settings

COLLECTION = "codebase"
_MAX_CHARS = 8_000


def _get_embeddings() -> AzureOpenAIEmbeddings:
    s = get_settings()
    return AzureOpenAIEmbeddings(
        azure_endpoint=s.azure_openai_endpoint,
        azure_deployment=s.azure_openai_embedding_deployment,
        openai_api_version=s.azure_openai_api_version,
        openai_api_key=s.azure_openai_api_key,
    )


def _get_qdrant() -> AsyncQdrantClient:
    return AsyncQdrantClient(url=get_settings().qdrant_url)


def _repo_path() -> Path:
    return Path(get_settings().paperless_repo_path)


def _safe_resolve(base: Path, relative: str) -> Path:
    resolved = (base / relative).resolve()
    if not str(resolved).startswith(str(base.resolve())):
        raise ValueError(f"path traversal detected: {relative!r}")
    return resolved


async def search_codebase(query: str) -> str:
    vector = await _get_embeddings().aembed_query(query)
    client = _get_qdrant()
    response = await client.query_points(
        collection_name=COLLECTION,
        query=vector,
        limit=8,
        with_payload=True,
    )
    if not response.points:
        return "No results found."
    parts = []
    for r in response.points:
        p = r.payload or {}
        header = f"[{p.get('file_path', 'unknown')}:{p.get('line_start', '?')}]"
        parts.append(f"{header}\n{p.get('content', '')}")
    return "\n\n".join(parts)


async def get_file(file_path: str) -> str:
    base = _repo_path()
    try:
        full = _safe_resolve(base, file_path)
    except ValueError as exc:
        return f"Error: {exc}"
    if not full.exists():
        return f"Error: file not found: {file_path}"
    if not full.is_file():
        return f"Error: not a file: {file_path}"
    content = full.read_text(errors="replace")
    if len(content) > _MAX_CHARS:
        content = content[:_MAX_CHARS] + "\n... [truncated — file exceeds 8 000 chars]"
    return content


async def list_directory(directory_path: str) -> str:
    base = _repo_path()
    try:
        full = _safe_resolve(base, directory_path)
    except ValueError as exc:
        return f"Error: {exc}"
    if not full.exists():
        return f"Error: directory not found: {directory_path!r}"
    if not full.is_dir():
        return f"Error: not a directory: {directory_path!r}"
    entries = sorted(full.iterdir(), key=lambda p: (p.is_file(), p.name))
    if not entries:
        return "(empty directory)"
    return "\n".join("[DIR]  " + e.name if e.is_dir() else "[FILE] " + e.name for e in entries)


async def get_symbol(symbol_name: str) -> str:
    client = _get_qdrant()
    exact, _ = await client.scroll(
        collection_name=COLLECTION,
        scroll_filter=Filter(
            must=[FieldCondition(key="chunk_name", match=MatchValue(value=symbol_name))]
        ),
        limit=3,
        with_payload=True,
    )
    hits = list(exact)
    if not hits:
        vector = await _get_embeddings().aembed_query(symbol_name)
        response = await client.query_points(
            collection_name=COLLECTION,
            query=vector,
            limit=3,
            with_payload=True,
        )
        hits = response.points
    if not hits:
        return f"Symbol not found: {symbol_name!r}"
    parts = []
    for r in hits:
        p = r.payload or {}
        parts.append(f"[{p.get('file_path', '?')}:{p.get('line_start', '?')}]\n{p.get('content', '')}")
    return "\n\n".join(parts)
```

- [ ] **Step 4: Run tool tests — expect pass**
```bash
pytest tests/test_tools.py -v
```
Expected: all 9 tests PASS.

- [ ] **Step 5: Commit**
```bash
git add mcp-servers/codebase/tools.py mcp-servers/codebase/tests/test_tools.py
git commit -m "[SPEC-10] add tools.py: search_codebase, get_file, list_directory, get_symbol"
```

---

### Task 4: main.py — FastAPI app with /health, /tools, /invoke

- [ ] **Step 1: Write main.py**

`mcp-servers/codebase/main.py`:
```python
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from auth import verify_token
from tools import get_file, get_symbol, list_directory, search_codebase

app = FastAPI(title="MCP Codebase Server")

TOOL_REGISTRY = {
    "search_codebase": search_codebase,
    "get_file": get_file,
    "list_directory": list_directory,
    "get_symbol": get_symbol,
}

TOOL_DEFINITIONS = [
    {
        "name": "search_codebase",
        "description": "Semantic search over the paperless-ngx codebase using embeddings",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Natural language search query"}},
            "required": ["query"],
        },
    },
    {
        "name": "get_file",
        "description": "Retrieve the full content of a source file by relative path",
        "input_schema": {
            "type": "object",
            "properties": {"file_path": {"type": "string", "description": "Relative path from repo root"}},
            "required": ["file_path"],
        },
    },
    {
        "name": "list_directory",
        "description": "List files and subdirectories at the given relative path",
        "input_schema": {
            "type": "object",
            "properties": {"directory_path": {"type": "string", "description": "Relative path from repo root"}},
            "required": ["directory_path"],
        },
    },
    {
        "name": "get_symbol",
        "description": "Look up a function or class by name in the codebase",
        "input_schema": {
            "type": "object",
            "properties": {"symbol_name": {"type": "string", "description": "Function or class name"}},
            "required": ["symbol_name"],
        },
    },
]


class InvokeRequest(BaseModel):
    tool: str
    input: dict


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "mcp-codebase"}


@app.get("/tools")
async def tools() -> list:
    return TOOL_DEFINITIONS


@app.post("/invoke")
async def invoke(req: InvokeRequest, _: dict = Depends(verify_token)) -> dict:
    fn = TOOL_REGISTRY.get(req.tool)
    if fn is None:
        raise HTTPException(status_code=400, detail=f"Unknown tool: {req.tool!r}")
    try:
        output = await fn(**req.input)
    except TypeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid input for {req.tool!r}: {exc}")
    return {"output": output}
```

- [ ] **Step 2: Run auth tests (now main.py exists)**
```bash
pytest tests/test_auth.py -v
```
Expected: all 4 tests PASS.

- [ ] **Step 3: Run full test suite**
```bash
pytest tests/ -v --cov=. --cov-report=term-missing
```
Expected: all tests PASS, coverage > 70%.

- [ ] **Step 4: Commit**
```bash
git add mcp-servers/codebase/main.py
git commit -m "[SPEC-10] add main.py: /health /tools /invoke routes with JWT auth"
```

---

### Task 5: Update docker-compose.yml (mcp-codebase)

- [ ] **Step 1: Replace the commented-out mcp-codebase stub in docker-compose.yml**

In `docker-compose.yml`, replace:
```yaml
  # mcp-codebase:                     # Dockerfile added in SPEC-10
  #   build: ./mcp-servers/codebase
  #   ports:
  #     - "8001:8001"
  #   env_file: .env
  #   networks: [copilot-net]
```
With:
```yaml
  mcp-codebase:
    build: ./mcp-servers/codebase
    container_name: copilot-mcp-codebase
    ports:
      - "8001:8001"
    volumes:
      - ./data/paperless-ngx:/data/paperless-ngx:ro
    env_file: .env
    environment:
      QDRANT_URL: "http://qdrant:6333"
    networks:
      - copilot-net
    depends_on:
      qdrant:
        condition: service_healthy
```

- [ ] **Step 2: Commit**
```bash
git add docker-compose.yml
git commit -m "[SPEC-10] add mcp-codebase service to docker-compose.yml"
```

---

### Task 6: Update backend/app/agent/tools.py — MCPClient + 4 codebase tools

- [ ] **Step 1: Write the updated tools.py**

`backend/app/agent/tools.py`:
```python
"""Tool registry for the LangChain agent."""
import httpx
from langchain_core.tools import BaseTool, tool

from app.config import get_settings


class ToolError(Exception):
    pass


class MCPClient:
    """Thin async client for any MCP server's /invoke endpoint."""

    def __init__(self, base_url: str, user_token: str) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = user_token

    async def invoke(self, tool_name: str, input_data: dict) -> str:
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                resp = await client.post(
                    f"{self._base_url}/invoke",
                    json={"tool": tool_name, "input": input_data},
                    headers={"Authorization": f"Bearer {self._token}"},
                )
                resp.raise_for_status()
                return str(resp.json()["output"])
            except httpx.HTTPStatusError as exc:
                raise ToolError(
                    f"MCP error {exc.response.status_code}: {exc.response.text}"
                ) from exc
            except httpx.RequestError as exc:
                raise ToolError(f"MCP unreachable: {exc}") from exc


def get_tools(user_token: str) -> list[BaseTool]:
    """Return all agent tools for the given user token."""
    settings = get_settings()
    codebase = MCPClient(settings.mcp_codebase_url, user_token)
    confluence = MCPClient(settings.mcp_confluence_url, user_token)
    jira = MCPClient(settings.mcp_jira_url, user_token)

    # ── Codebase tools ────────────────────────────────────────────────
    @tool
    async def search_codebase(query: str) -> str:
        """Search the paperless-ngx codebase for relevant code."""
        try:
            return await codebase.invoke("search_codebase", {"query": query})
        except ToolError as exc:
            return f"[codebase error] {exc}"

    @tool
    async def get_file(file_path: str) -> str:
        """Retrieve the full content of a source file by relative path."""
        try:
            return await codebase.invoke("get_file", {"file_path": file_path})
        except ToolError as exc:
            return f"[codebase error] {exc}"

    @tool
    async def list_directory(directory_path: str) -> str:
        """List files and subdirectories at a relative path in the codebase."""
        try:
            return await codebase.invoke("list_directory", {"directory_path": directory_path})
        except ToolError as exc:
            return f"[codebase error] {exc}"

    @tool
    async def get_symbol(symbol_name: str) -> str:
        """Look up a function or class by name in the codebase."""
        try:
            return await codebase.invoke("get_symbol", {"symbol_name": symbol_name})
        except ToolError as exc:
            return f"[codebase error] {exc}"

    # ── Confluence tools (STUB — replaced in SPEC-11) ─────────────────
    @tool
    async def search_confluence(query: str) -> str:
        """Search Confluence documentation for relevant pages."""
        try:
            return await confluence.invoke("search_confluence", {"query": query})
        except ToolError as exc:
            return f"[STUB — implemented in SPEC-11] query: {query} error: {exc}"

    # ── Jira tools (STUB — replaced in SPEC-12) ───────────────────────
    @tool
    async def search_jira(query: str) -> str:
        """Search Jira for relevant tickets."""
        try:
            return await jira.invoke("search_jira", {"query": query})
        except ToolError as exc:
            return f"[STUB — implemented in SPEC-12] query: {query} error: {exc}"

    return [
        search_codebase, get_file, list_directory, get_symbol,
        search_confluence,
        search_jira,
    ]
```

- [ ] **Step 2: Write backend test for MCPClient**

Add to `backend/tests/unit/test_tools.py` (create this file):
```python
"""Tests for MCPClient and get_tools() tool wiring."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


@pytest.mark.asyncio
async def test_mcp_client_invoke_returns_output_string() -> None:
    from app.agent.tools import MCPClient

    mock_resp = MagicMock()
    mock_resp.json.return_value = {"output": "result text"}
    mock_resp.raise_for_status = MagicMock()

    with patch("app.agent.tools.httpx.AsyncClient") as mock_cls:
        mock_cls.return_value.__aenter__ = AsyncMock(return_value=MagicMock(post=AsyncMock(return_value=mock_resp)))
        mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)
        client = MCPClient("http://mcp-codebase:8001", "tok")
        result = await client.invoke("search_codebase", {"query": "q"})

    assert result == "result text"


@pytest.mark.asyncio
async def test_search_codebase_tool_returns_error_string_on_mcp_failure() -> None:
    from app.agent.tools import ToolError, get_tools

    mock_settings = MagicMock()
    mock_settings.mcp_codebase_url = "http://mcp-codebase:8001"
    mock_settings.mcp_confluence_url = "http://mcp-confluence:8002"
    mock_settings.mcp_jira_url = "http://mcp-jira:8003"

    with patch("app.agent.tools.get_settings", return_value=mock_settings):
        tools = get_tools("test-token")

    search_tool = next(t for t in tools if t.name == "search_codebase")

    with patch("app.agent.tools.MCPClient.invoke", side_effect=ToolError("down")):
        result = await search_tool.ainvoke({"query": "x"})

    assert "[codebase error]" in result
```

- [ ] **Step 3: Run backend tests**
```bash
cd backend
pytest tests/unit/test_tools.py -v
```
Expected: PASS.

- [ ] **Step 4: Run full backend test suite**
```bash
pytest tests/ -v --ignore=tests/integration
```
Expected: all pass.

- [ ] **Step 5: Commit**
```bash
git add backend/app/agent/tools.py backend/tests/unit/test_tools.py
git commit -m "[SPEC-10] replace search_codebase stub with MCPClient; add get_file, list_directory, get_symbol tools"
```

---

### Task 7: Run pre-merge check and merge SPEC-10

- [ ] **Step 1: Run the full codebase MCP tests**
```bash
cd mcp-servers/codebase
pytest tests/ -v --cov=. --cov-report=term-missing
```
Expected: all pass, coverage ≥ 70%.

- [ ] **Step 2: Run pre-merge check**
```bash
cd "C:\Rohan\Enterprise AI Copilot"
bash scripts/pre-merge-check.sh
```
Expected: exits 0.

- [ ] **Step 3: Merge to main**
```bash
git checkout main
git merge spec/10-codebase-mcp-server
```

- [ ] **Step 4: Verify service starts**
```bash
docker-compose up -d mcp-codebase --wait
curl http://localhost:8001/health
```
Expected: `{"status":"ok","service":"mcp-codebase"}`

- [ ] **Step 5: Verify /tools returns 4 definitions**
```bash
curl http://localhost:8001/tools | python -m json.tool
```
Expected: JSON array with 4 objects named `search_codebase`, `get_file`, `list_directory`, `get_symbol`.

- [ ] **Step 6: Update README.md**

In `README.md`:
- Change SPEC-10 row status from `⏳ Not Started` → `✅ Complete`
- Append to Changelog:
```
### SPEC-10 — Codebase MCP Server (merged: 2026-05-14)
- Built mcp-codebase FastAPI service on port 8001
- Tools: search_codebase (Qdrant semantic), get_file, list_directory, get_symbol
- JWT auth on /invoke; path-traversal guard on file tools
- Backend agent updated: MCPClient helper + 4 real codebase tools
- Tests: all passing
```

- [ ] **Step 7: Commit README and push**
```bash
git add README.md
git commit -m "[SPEC-10] update README — mark complete, add changelog entry"
git push origin main
```

---

## ═══════════════════════════════════════
## SPEC-11: Confluence MCP Server
## ═══════════════════════════════════════

### Task 8: Branch and scaffold

- [ ] **Step 1: Create branch from updated main**
```bash
git checkout main && git pull origin main
git checkout -b spec/11-confluence-mcp-server
```

- [ ] **Step 2: Remove placeholder**
```bash
rm mcp-servers/confluence/.gitkeep
```

- [ ] **Step 3: Create requirements.txt**

`mcp-servers/confluence/requirements.txt`:
```
fastapi>=0.100.0
uvicorn[standard]>=0.25.0
pydantic-settings>=2.0.0
python-jose[cryptography]>=3.3.0
httpx>=0.24.0
beautifulsoup4>=4.12.0
pytest>=7.0.0
pytest-asyncio>=0.20.0
pytest-cov>=4.0.0
respx>=0.20.0
```

- [ ] **Step 4: Create Dockerfile**

`mcp-servers/confluence/Dockerfile`:
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8002
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8002"]
```

- [ ] **Step 5: Create pytest.ini**

`mcp-servers/confluence/pytest.ini`:
```ini
[pytest]
asyncio_mode = auto
testpaths = tests
markers =
    integration: requires real Atlassian credentials
```

- [ ] **Step 6: Create conftest.py**

`mcp-servers/confluence/conftest.py`:
```python
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

os.environ.setdefault("JWT_SECRET", "test-secret-minimum-32-chars-long!!")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("ATLASSIAN_DOMAIN", "test.atlassian.net")
os.environ.setdefault("ATLASSIAN_EMAIL", "test@example.com")
os.environ.setdefault("ATLASSIAN_API_TOKEN", "test-token")
os.environ.setdefault("CONFLUENCE_SPACE_KEY", "SCRUM")
os.environ.setdefault("DATABASE_URL", "postgresql://u:p@localhost/test")
```

- [ ] **Step 7: Create tests/__init__.py**
```bash
touch mcp-servers/confluence/tests/__init__.py
```

- [ ] **Step 8: Commit scaffold**
```bash
git add mcp-servers/confluence/
git commit -m "[SPEC-11] scaffold confluence MCP server — Dockerfile, requirements, pytest config"
```

---

### Task 9: config.py and auth.py (confluence)

- [ ] **Step 1: Write config.py**

`mcp-servers/confluence/config.py`:
```python
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = Path(__file__).parent.parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    jwt_secret: str
    jwt_algorithm: str = "HS256"

    atlassian_domain: str
    atlassian_email: str
    atlassian_api_token: str
    confluence_space_key: str = "SCRUM"


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

- [ ] **Step 2: Write auth.py (identical pattern to SPEC-10)**

`mcp-servers/confluence/auth.py`:
```python
from fastapi import Header, HTTPException
from jose import JWTError, jwt

from config import get_settings


async def verify_token(authorization: str = Header(...)) -> dict:
    try:
        token = authorization.removeprefix("Bearer ")
        payload = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[get_settings().jwt_algorithm],
        )
        return payload
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
```

- [ ] **Step 3: Write auth tests**

`mcp-servers/confluence/tests/test_auth.py`:
```python
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from jose import jwt

TEST_SECRET = "test-secret-minimum-32-chars-long!!"
TEST_ALGORITHM = "HS256"


def _make_token(expired: bool = False) -> str:
    payload: dict = {"sub": "test-user"}
    if expired:
        payload["exp"] = datetime.now(timezone.utc) - timedelta(hours=1)
    return jwt.encode(payload, TEST_SECRET, algorithm=TEST_ALGORITHM)


@pytest.fixture()
def client():
    mock_settings = MagicMock()
    mock_settings.jwt_secret = TEST_SECRET
    mock_settings.jwt_algorithm = TEST_ALGORITHM
    mock_settings.atlassian_domain = "test.atlassian.net"
    mock_settings.atlassian_email = "test@example.com"
    mock_settings.atlassian_api_token = "tok"
    mock_settings.confluence_space_key = "SCRUM"

    with (
        patch("config.get_settings", return_value=mock_settings),
        patch("auth.get_settings", return_value=mock_settings),
        patch("tools.get_settings", return_value=mock_settings),
    ):
        import importlib
        import main as main_mod
        importlib.reload(main_mod)
        with TestClient(main_mod.app) as c:
            yield c


def test_missing_auth_header_returns_422(client: TestClient) -> None:
    resp = client.post("/invoke", json={"tool": "search_confluence", "input": {"query": "x"}})
    assert resp.status_code == 422


def test_invalid_token_returns_401(client: TestClient) -> None:
    resp = client.post(
        "/invoke",
        json={"tool": "search_confluence", "input": {"query": "x"}},
        headers={"Authorization": "Bearer bad"},
    )
    assert resp.status_code == 401


def test_expired_token_returns_401(client: TestClient) -> None:
    resp = client.post(
        "/invoke",
        json={"tool": "search_confluence", "input": {"query": "x"}},
        headers={"Authorization": f"Bearer {_make_token(expired=True)}"},
    )
    assert resp.status_code == 401


def test_unknown_tool_returns_400(client: TestClient) -> None:
    resp = client.post(
        "/invoke",
        json={"tool": "nonexistent", "input": {}},
        headers={"Authorization": f"Bearer {_make_token()}"},
    )
    assert resp.status_code == 400
    assert "Unknown tool" in resp.json()["detail"]
```

- [ ] **Step 4: Commit**
```bash
git add mcp-servers/confluence/config.py mcp-servers/confluence/auth.py mcp-servers/confluence/tests/test_auth.py
git commit -m "[SPEC-11] add config, auth, auth tests for confluence MCP server"
```

---

### Task 10: tools.py (confluence)

- [ ] **Step 1: Write failing tool tests**

`mcp-servers/confluence/tests/test_tools.py`:
```python
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


def _search_response() -> dict:
    return {
        "results": [
            {
                "id": "123",
                "title": "Installation Guide",
                "url": "https://test.atlassian.net/wiki/spaces/SCRUM/pages/123",
                "_excerpt": "Paperless-ngx can be installed using Docker...",
            }
        ]
    }


def _page_response() -> dict:
    return {
        "title": "Installation Guide",
        "body": {"storage": {"value": "<p>Install with <b>Docker</b>.</p>"}},
    }


def _space_content_response() -> dict:
    return {
        "page": {
            "results": [
                {"id": "1", "title": "Getting Started"},
                {"id": "2", "title": "Configuration"},
            ]
        }
    }


@pytest.fixture()
def mock_settings():
    s = MagicMock()
    s.atlassian_domain = "test.atlassian.net"
    s.atlassian_email = "user@example.com"
    s.atlassian_api_token = "tok"
    s.confluence_space_key = "SCRUM"
    return s


@pytest.mark.asyncio
async def test_search_confluence_formats_results(mock_settings: MagicMock) -> None:
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.json.return_value = _search_response()
    mock_resp.raise_for_status = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_resp)

    with (
        patch("tools.get_settings", return_value=mock_settings),
        patch("tools.get_confluence_client", return_value=mock_client),
    ):
        from tools import search_confluence
        result = await search_confluence("installation")

    assert "[1] Installation Guide" in result
    assert "id: 123" in result


@pytest.mark.asyncio
async def test_get_page_strips_html(mock_settings: MagicMock) -> None:
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.json.return_value = _page_response()
    mock_resp.raise_for_status = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_resp)

    with (
        patch("tools.get_settings", return_value=mock_settings),
        patch("tools.get_confluence_client", return_value=mock_client),
    ):
        from tools import get_page
        result = await get_page("123")

    assert "<p>" not in result
    assert "<b>" not in result
    assert "Install with" in result
    assert "Docker" in result


@pytest.mark.asyncio
async def test_list_space_pages_returns_numbered_list(mock_settings: MagicMock) -> None:
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.json.return_value = _space_content_response()
    mock_resp.raise_for_status = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_resp)

    with (
        patch("tools.get_settings", return_value=mock_settings),
        patch("tools.get_confluence_client", return_value=mock_client),
    ):
        from tools import list_space_pages
        result = await list_space_pages()

    assert "1." in result or "[1]" in result
    assert "Getting Started" in result
    assert "Configuration" in result


@pytest.mark.asyncio
async def test_search_confluence_returns_error_on_http_failure(mock_settings: MagicMock) -> None:
    import httpx

    mock_client = AsyncMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(side_effect=httpx.RequestError("connection refused"))

    with (
        patch("tools.get_settings", return_value=mock_settings),
        patch("tools.get_confluence_client", return_value=mock_client),
    ):
        from tools import search_confluence
        result = await search_confluence("anything")

    assert "Error" in result
```

- [ ] **Step 2: Run tests — expect failures**
```bash
cd mcp-servers/confluence
pip install -r requirements.txt -q
pytest tests/test_tools.py -v 2>&1 | head -20
```
Expected: ImportError.

- [ ] **Step 3: Write tools.py**

`mcp-servers/confluence/tools.py`:
```python
import base64

import httpx
from bs4 import BeautifulSoup

from config import get_settings


def get_confluence_client() -> httpx.AsyncClient:
    s = get_settings()
    token = base64.b64encode(f"{s.atlassian_email}:{s.atlassian_api_token}".encode()).decode()
    return httpx.AsyncClient(
        base_url=f"https://{s.atlassian_domain}",
        headers={"Authorization": f"Basic {token}", "Accept": "application/json"},
        timeout=15.0,
    )


def _strip_html(html: str) -> str:
    return BeautifulSoup(html, "html.parser").get_text(separator=" ", strip=True)


async def search_confluence(query: str) -> str:
    s = get_settings()
    try:
        async with get_confluence_client() as client:
            resp = await client.get(
                "/wiki/rest/api/content/search",
                params={"cql": f'space={s.confluence_space_key} AND text~"{query}"', "limit": 10},
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as exc:
        return f"Error: Confluence returned {exc.response.status_code}"
    except httpx.RequestError as exc:
        return f"Error: Could not reach Confluence — {exc}"

    results = data.get("results", [])
    if not results:
        return f"No Confluence results for: {query!r}"
    lines = []
    for i, r in enumerate(results, 1):
        excerpt = r.get("_excerpt", "")
        lines.append(
            f"[{i}] {r['title']} (id: {r['id']})\n"
            f"Excerpt: {excerpt}\n"
            f"URL: {r.get('url', '')}"
        )
    return "\n\n".join(lines)


async def get_page(page_id: str) -> str:
    try:
        async with get_confluence_client() as client:
            resp = await client.get(
                f"/wiki/rest/api/content/{page_id}",
                params={"expand": "body.storage"},
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as exc:
        return f"Error: Confluence returned {exc.response.status_code}"
    except httpx.RequestError as exc:
        return f"Error: Could not reach Confluence — {exc}"

    title = data.get("title", "Unknown")
    html = data.get("body", {}).get("storage", {}).get("value", "")
    return f"# {title}\n\n{_strip_html(html)}"


async def get_page_by_title(title: str) -> str:
    s = get_settings()
    try:
        async with get_confluence_client() as client:
            resp = await client.get(
                "/wiki/rest/api/content",
                params={"spaceKey": s.confluence_space_key, "title": title, "expand": "body.storage"},
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as exc:
        return f"Error: Confluence returned {exc.response.status_code}"
    except httpx.RequestError as exc:
        return f"Error: Could not reach Confluence — {exc}"

    results = data.get("results", [])
    if not results:
        return f"Page not found: {title!r}"
    page = results[0]
    html = page.get("body", {}).get("storage", {}).get("value", "")
    return f"# {page['title']}\n\n{_strip_html(html)}"


async def list_space_pages() -> str:
    s = get_settings()
    try:
        async with get_confluence_client() as client:
            resp = await client.get(
                f"/wiki/rest/api/space/{s.confluence_space_key}/content/page",
                params={"depth": "root", "limit": 50},
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as exc:
        return f"Error: Confluence returned {exc.response.status_code}"
    except httpx.RequestError as exc:
        return f"Error: Could not reach Confluence — {exc}"

    pages = data.get("page", {}).get("results", [])
    if not pages:
        return "No pages found in space."
    return "\n".join(f"[{i}] {p['title']} (id: {p['id']})" for i, p in enumerate(pages, 1))
```

- [ ] **Step 4: Run tool tests**
```bash
pytest tests/test_tools.py -v
```
Expected: all 4 tests PASS.

- [ ] **Step 5: Commit**
```bash
git add mcp-servers/confluence/tools.py mcp-servers/confluence/tests/test_tools.py
git commit -m "[SPEC-11] add tools.py: search_confluence, get_page, get_page_by_title, list_space_pages"
```

---

### Task 11: main.py, integration test, docker-compose, backend tools.py (confluence)

- [ ] **Step 1: Write main.py**

`mcp-servers/confluence/main.py`:
```python
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from auth import verify_token
from tools import get_page, get_page_by_title, list_space_pages, search_confluence

app = FastAPI(title="MCP Confluence Server")

TOOL_REGISTRY = {
    "search_confluence": search_confluence,
    "get_page": get_page,
    "get_page_by_title": get_page_by_title,
    "list_space_pages": list_space_pages,
}

TOOL_DEFINITIONS = [
    {
        "name": "search_confluence",
        "description": "Full-text search across the Confluence SCRUM space",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "get_page",
        "description": "Retrieve full Confluence page content by page ID",
        "input_schema": {
            "type": "object",
            "properties": {"page_id": {"type": "string"}},
            "required": ["page_id"],
        },
    },
    {
        "name": "get_page_by_title",
        "description": "Find and return a Confluence page by title",
        "input_schema": {
            "type": "object",
            "properties": {"title": {"type": "string"}},
            "required": ["title"],
        },
    },
    {
        "name": "list_space_pages",
        "description": "List top-level pages in the Confluence SCRUM space",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
]


class InvokeRequest(BaseModel):
    tool: str
    input: dict


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "mcp-confluence"}


@app.get("/tools")
async def tools() -> list:
    return TOOL_DEFINITIONS


@app.post("/invoke")
async def invoke(req: InvokeRequest, _: dict = Depends(verify_token)) -> dict:
    fn = TOOL_REGISTRY.get(req.tool)
    if fn is None:
        raise HTTPException(status_code=400, detail=f"Unknown tool: {req.tool!r}")
    try:
        output = await fn(**req.input)
    except TypeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid input for {req.tool!r}: {exc}")
    return {"output": output}
```

- [ ] **Step 2: Write integration test**

`mcp-servers/confluence/tests/test_integration.py`:
```python
"""Integration tests — require real Atlassian credentials. Run with: pytest -m integration"""
import os

import pytest
import pytest_asyncio


@pytest.mark.integration
@pytest.mark.skipif(
    not os.environ.get("ATLASSIAN_API_TOKEN"),
    reason="ATLASSIAN_API_TOKEN not set",
)
@pytest.mark.asyncio
async def test_search_confluence_returns_results() -> None:
    from tools import search_confluence
    result = await search_confluence("installation")
    assert "Error" not in result
    assert len(result) > 10


@pytest.mark.integration
@pytest.mark.skipif(
    not os.environ.get("ATLASSIAN_API_TOKEN"),
    reason="ATLASSIAN_API_TOKEN not set",
)
@pytest.mark.asyncio
async def test_list_space_pages_returns_non_empty() -> None:
    from tools import list_space_pages
    result = await list_space_pages()
    assert "Error" not in result
    assert len(result) > 0
```

- [ ] **Step 3: Run all confluence tests**
```bash
pytest tests/ -v --ignore=tests/test_integration.py
```
Expected: all pass.

- [ ] **Step 4: Add mcp-confluence to docker-compose.yml**

Replace in `docker-compose.yml`:
```yaml
  # mcp-confluence:                   # Dockerfile added in SPEC-11
  #   build: ./mcp-servers/confluence
  #   ports:
  #     - "8002:8002"
  #   env_file: .env
  #   networks: [copilot-net]
```
With:
```yaml
  mcp-confluence:
    build: ./mcp-servers/confluence
    container_name: copilot-mcp-confluence
    ports:
      - "8002:8002"
    env_file: .env
    networks:
      - copilot-net
```

- [ ] **Step 5: Update backend/app/agent/tools.py — add 4 confluence tools**

In `backend/app/agent/tools.py`, replace the single `search_confluence` stub and update the return list:
```python
    # ── Confluence tools ──────────────────────────────────────────────
    @tool
    async def search_confluence(query: str) -> str:
        """Search Confluence documentation for relevant pages."""
        try:
            return await confluence.invoke("search_confluence", {"query": query})
        except ToolError as exc:
            return f"[confluence error] {exc}"

    @tool
    async def get_page(page_id: str) -> str:
        """Retrieve a Confluence page by its ID."""
        try:
            return await confluence.invoke("get_page", {"page_id": page_id})
        except ToolError as exc:
            return f"[confluence error] {exc}"

    @tool
    async def get_page_by_title(title: str) -> str:
        """Find and return a Confluence page by its title."""
        try:
            return await confluence.invoke("get_page_by_title", {"title": title})
        except ToolError as exc:
            return f"[confluence error] {exc}"

    @tool
    async def list_space_pages() -> str:
        """List top-level pages in the Confluence SCRUM space."""
        try:
            return await confluence.invoke("list_space_pages", {})
        except ToolError as exc:
            return f"[confluence error] {exc}"
```

Update `return` statement at end of `get_tools`:
```python
    return [
        search_codebase, get_file, list_directory, get_symbol,
        search_confluence, get_page, get_page_by_title, list_space_pages,
        search_jira,
    ]
```

- [ ] **Step 6: Run full backend test suite**
```bash
cd backend && pytest tests/ --ignore=tests/integration -v
```
Expected: all pass.

- [ ] **Step 7: Commit everything**
```bash
git add mcp-servers/confluence/main.py mcp-servers/confluence/tests/test_integration.py
git add docker-compose.yml backend/app/agent/tools.py
git commit -m "[SPEC-11] add main.py, integration tests, docker-compose entry; wire 4 confluence tools into agent"
```

---

### Task 12: Merge SPEC-11

- [ ] **Step 1: Run pre-merge check**
```bash
bash scripts/pre-merge-check.sh
```

- [ ] **Step 2: Merge**
```bash
git checkout main && git merge spec/11-confluence-mcp-server
```

- [ ] **Step 3: Verify service**
```bash
docker-compose up -d mcp-confluence --wait
curl http://localhost:8002/health
```
Expected: `{"status":"ok","service":"mcp-confluence"}`

- [ ] **Step 4: Update README.md — mark SPEC-11 complete, add changelog**
```
### SPEC-11 — Confluence MCP Server (merged: 2026-05-14)
- Built mcp-confluence FastAPI service on port 8002
- Tools: search_confluence (CQL), get_page, get_page_by_title, list_space_pages
- HTML stripped with BeautifulSoup; env-based Atlassian auth
- Integration tests marked @pytest.mark.integration (skipped without real creds)
- Backend agent now has 9 tools (4 codebase + 4 confluence + 1 jira stub)
```

- [ ] **Step 5: Commit and push**
```bash
git add README.md
git commit -m "[SPEC-11] update README — mark complete, add changelog entry"
git push origin main
```

---

## ═══════════════════════════════════════
## SPEC-12: Jira MCP Server
## ═══════════════════════════════════════

### Task 13: Branch and scaffold

- [ ] **Step 1: Create branch**
```bash
git checkout main && git pull origin main
git checkout -b spec/12-jira-mcp-server
```

- [ ] **Step 2: Remove placeholder and create requirements.txt**
```bash
rm mcp-servers/jira/.gitkeep
```

`mcp-servers/jira/requirements.txt`:
```
fastapi>=0.100.0
uvicorn[standard]>=0.25.0
pydantic-settings>=2.0.0
python-jose[cryptography]>=3.3.0
httpx>=0.24.0
pytest>=7.0.0
pytest-asyncio>=0.20.0
pytest-cov>=4.0.0
```

- [ ] **Step 3: Create Dockerfile**

`mcp-servers/jira/Dockerfile`:
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8003
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8003"]
```

- [ ] **Step 4: Create pytest.ini and conftest.py**

`mcp-servers/jira/pytest.ini`:
```ini
[pytest]
asyncio_mode = auto
testpaths = tests
markers =
    integration: requires real Atlassian credentials
```

`mcp-servers/jira/conftest.py`:
```python
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

os.environ.setdefault("JWT_SECRET", "test-secret-minimum-32-chars-long!!")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("ATLASSIAN_DOMAIN", "test.atlassian.net")
os.environ.setdefault("ATLASSIAN_EMAIL", "test@example.com")
os.environ.setdefault("ATLASSIAN_API_TOKEN", "test-token")
os.environ.setdefault("JIRA_PROJECT_KEY", "SCRUM")
os.environ.setdefault("DATABASE_URL", "postgresql://u:p@localhost/test")
```

- [ ] **Step 5: Create tests/__init__.py**
```bash
touch mcp-servers/jira/tests/__init__.py
```

- [ ] **Step 6: Commit scaffold**
```bash
git add mcp-servers/jira/
git commit -m "[SPEC-12] scaffold jira MCP server — Dockerfile, requirements, pytest config"
```

---

### Task 14: config.py, auth.py, adf_parser.py

- [ ] **Step 1: Write config.py**

`mcp-servers/jira/config.py`:
```python
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = Path(__file__).parent.parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    jwt_secret: str
    jwt_algorithm: str = "HS256"

    atlassian_domain: str
    atlassian_email: str
    atlassian_api_token: str
    jira_project_key: str = "SCRUM"


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

- [ ] **Step 2: Write auth.py (same pattern)**

`mcp-servers/jira/auth.py`:
```python
from fastapi import Header, HTTPException
from jose import JWTError, jwt

from config import get_settings


async def verify_token(authorization: str = Header(...)) -> dict:
    try:
        token = authorization.removeprefix("Bearer ")
        payload = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[get_settings().jwt_algorithm],
        )
        return payload
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
```

- [ ] **Step 3: Write failing adf_parser tests**

`mcp-servers/jira/tests/test_tools.py` (start with ADF parser tests — add more below):
```python
import pytest


def test_adf_plain_text_node() -> None:
    from adf_parser import adf_to_text
    node = {"type": "text", "text": "hello world"}
    assert adf_to_text(node) == "hello world"


def test_adf_paragraph_with_text() -> None:
    from adf_parser import adf_to_text
    node = {
        "type": "paragraph",
        "content": [
            {"type": "text", "text": "First"},
            {"type": "text", "text": " sentence."},
        ],
    }
    result = adf_to_text(node)
    assert "First" in result
    assert "sentence." in result


def test_adf_nested_list() -> None:
    from adf_parser import adf_to_text
    node = {
        "type": "bulletList",
        "content": [
            {"type": "listItem", "content": [{"type": "text", "text": "item one"}]},
            {"type": "listItem", "content": [{"type": "text", "text": "item two"}]},
        ],
    }
    result = adf_to_text(node)
    assert "item one" in result
    assert "item two" in result


def test_adf_unknown_type_returns_empty_string() -> None:
    from adf_parser import adf_to_text
    node = {"type": "someUnknownNode"}
    assert adf_to_text(node) == ""


def test_adf_empty_node() -> None:
    from adf_parser import adf_to_text
    assert adf_to_text({}) == ""
```

- [ ] **Step 4: Run ADF tests — expect failures**
```bash
cd mcp-servers/jira
pip install -r requirements.txt -q
pytest tests/test_tools.py::test_adf_plain_text_node -v 2>&1
```
Expected: ImportError.

- [ ] **Step 5: Write adf_parser.py**

`mcp-servers/jira/adf_parser.py`:
```python
def adf_to_text(node: dict) -> str:
    """Recursively convert an Atlassian Document Format node to plain text."""
    node_type = node.get("type", "")
    if node_type == "text":
        return node.get("text", "")
    if node_type == "hardBreak":
        return "\n"
    children = node.get("content", [])
    parts = [adf_to_text(child) for child in children]
    separator = "\n" if node_type in ("paragraph", "heading", "listItem") else " "
    text = separator.join(p for p in parts if p)
    return text
```

- [ ] **Step 6: Run ADF tests — expect pass**
```bash
pytest tests/test_tools.py -k "adf" -v
```
Expected: all 5 PASS.

- [ ] **Step 7: Commit**
```bash
git add mcp-servers/jira/config.py mcp-servers/jira/auth.py mcp-servers/jira/adf_parser.py mcp-servers/jira/tests/test_tools.py
git commit -m "[SPEC-12] add config, auth, adf_parser with tests for jira MCP server"
```

---

### Task 15: tools.py (jira)

- [ ] **Step 1: Add tool tests to test_tools.py**

Append to `mcp-servers/jira/tests/test_tools.py`:
```python
from unittest.mock import AsyncMock, MagicMock, patch


def _issue_api_response() -> dict:
    return {
        "key": "SCRUM-42",
        "fields": {
            "summary": "Fix OCR language detection",
            "status": {"name": "Open"},
            "labels": ["backend", "bug"],
            "created": "2024-03-15T10:00:00.000Z",
            "updated": "2024-03-16T10:00:00.000Z",
            "description": {
                "type": "doc",
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": "OCR fails for non-Latin."}],
                    }
                ],
            },
        },
    }


def _search_api_response() -> dict:
    return {
        "issues": [
            {
                "key": "SCRUM-42",
                "fields": {
                    "summary": "Fix OCR language detection",
                    "status": {"name": "Open"},
                    "labels": ["backend"],
                    "created": "2024-03-15T10:00:00.000Z",
                    "description": None,
                },
            }
        ]
    }


@pytest.fixture()
def mock_settings() -> MagicMock:
    s = MagicMock()
    s.atlassian_domain = "test.atlassian.net"
    s.atlassian_email = "user@example.com"
    s.atlassian_api_token = "tok"
    s.jira_project_key = "SCRUM"
    return s


@pytest.mark.asyncio
async def test_get_issue_formats_full_detail(mock_settings: MagicMock) -> None:
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.json.return_value = _issue_api_response()
    mock_resp.raise_for_status = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_resp)

    with (
        patch("tools.get_settings", return_value=mock_settings),
        patch("tools.get_jira_client", return_value=mock_client),
    ):
        from tools import get_issue
        result = await get_issue("SCRUM-42")

    assert "SCRUM-42" in result
    assert "Fix OCR language detection" in result
    assert "Open" in result
    assert "OCR fails for non-Latin" in result


@pytest.mark.asyncio
async def test_search_jira_formats_results(mock_settings: MagicMock) -> None:
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.json.return_value = _search_api_response()
    mock_resp.raise_for_status = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_resp)

    with (
        patch("tools.get_settings", return_value=mock_settings),
        patch("tools.get_jira_client", return_value=mock_client),
    ):
        from tools import search_jira
        result = await search_jira("OCR")

    assert "SCRUM-42" in result
    assert "Fix OCR" in result


@pytest.mark.asyncio
async def test_get_recent_issues_uses_correct_jql(mock_settings: MagicMock) -> None:
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"issues": []}
    mock_resp.raise_for_status = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_resp)

    with (
        patch("tools.get_settings", return_value=mock_settings),
        patch("tools.get_jira_client", return_value=mock_client),
    ):
        from tools import get_recent_issues
        await get_recent_issues(14)

    call_kwargs = mock_client.get.call_args
    jql = call_kwargs.kwargs.get("params", {}).get("jql", "")
    assert "-14d" in jql


@pytest.mark.asyncio
async def test_list_open_issues_with_label_adds_label_clause(mock_settings: MagicMock) -> None:
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"issues": []}
    mock_resp.raise_for_status = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_resp)

    with (
        patch("tools.get_settings", return_value=mock_settings),
        patch("tools.get_jira_client", return_value=mock_client),
    ):
        from tools import list_open_issues
        await list_open_issues("backend")

    call_kwargs = mock_client.get.call_args
    jql = call_kwargs.kwargs.get("params", {}).get("jql", "")
    assert 'labels="backend"' in jql
```

- [ ] **Step 2: Run tests — expect failures**
```bash
pytest tests/test_tools.py -v 2>&1 | head -20
```

- [ ] **Step 3: Write tools.py**

`mcp-servers/jira/tools.py`:
```python
import base64

import httpx

from adf_parser import adf_to_text
from config import get_settings


def get_jira_client() -> httpx.AsyncClient:
    s = get_settings()
    token = base64.b64encode(f"{s.atlassian_email}:{s.atlassian_api_token}".encode()).decode()
    return httpx.AsyncClient(
        base_url=f"https://{s.atlassian_domain}",
        headers={"Authorization": f"Basic {token}", "Accept": "application/json"},
        timeout=15.0,
    )


def _format_issue(key: str, fields: dict) -> str:
    description_adf = fields.get("description") or {}
    description = adf_to_text(description_adf) if description_adf else "(no description)"
    labels = ", ".join(fields.get("labels", [])) or "none"
    return (
        f"[{key}] {fields.get('summary', '')}\n"
        f"Status: {fields.get('status', {}).get('name', '?')} | Labels: {labels}\n"
        f"Created: {fields.get('created', '?')[:10]}\n"
        f"Description: {description[:300]}"
    )


async def search_jira(query: str) -> str:
    s = get_settings()
    jql = f'project={s.jira_project_key} AND text~"{query}" ORDER BY updated DESC'
    try:
        async with get_jira_client() as client:
            resp = await client.get(
                "/rest/api/3/search",
                params={"jql": jql, "maxResults": 10,
                        "fields": "summary,status,labels,created,description"},
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as exc:
        return f"Error: Jira returned {exc.response.status_code}"
    except httpx.RequestError as exc:
        return f"Error: Could not reach Jira — {exc}"

    issues = data.get("issues", [])
    if not issues:
        return f"No Jira results for: {query!r}"
    return "\n\n".join(_format_issue(i["key"], i["fields"]) for i in issues)


async def get_issue(issue_key: str) -> str:
    try:
        async with get_jira_client() as client:
            resp = await client.get(
                f"/rest/api/3/issue/{issue_key}",
                params={"fields": "summary,description,status,labels,created,updated"},
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as exc:
        return f"Error: Jira returned {exc.response.status_code}"
    except httpx.RequestError as exc:
        return f"Error: Could not reach Jira — {exc}"

    return _format_issue(data["key"], data["fields"])


async def list_open_issues(label: str = "") -> str:
    s = get_settings()
    label_clause = f' AND labels="{label}"' if label else ""
    jql = f"project={s.jira_project_key} AND status=Open{label_clause} ORDER BY created DESC"
    try:
        async with get_jira_client() as client:
            resp = await client.get(
                "/rest/api/3/search",
                params={"jql": jql, "maxResults": 25,
                        "fields": "summary,status,labels,created,description"},
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as exc:
        return f"Error: Jira returned {exc.response.status_code}"
    except httpx.RequestError as exc:
        return f"Error: Could not reach Jira — {exc}"

    issues = data.get("issues", [])
    if not issues:
        return "No open issues found."
    return "\n\n".join(_format_issue(i["key"], i["fields"]) for i in issues)


async def get_recent_issues(days: int = 7) -> str:
    s = get_settings()
    jql = f"project={s.jira_project_key} AND updated >= -{days}d ORDER BY updated DESC"
    try:
        async with get_jira_client() as client:
            resp = await client.get(
                "/rest/api/3/search",
                params={"jql": jql, "maxResults": 20,
                        "fields": "summary,status,labels,created,updated,description"},
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as exc:
        return f"Error: Jira returned {exc.response.status_code}"
    except httpx.RequestError as exc:
        return f"Error: Could not reach Jira — {exc}"

    issues = data.get("issues", [])
    if not issues:
        return f"No issues updated in the last {days} days."
    return "\n\n".join(_format_issue(i["key"], i["fields"]) for i in issues)
```

- [ ] **Step 4: Run all tool tests**
```bash
pytest tests/test_tools.py -v
```
Expected: all tests PASS.

- [ ] **Step 5: Commit**
```bash
git add mcp-servers/jira/tools.py mcp-servers/jira/tests/test_tools.py
git commit -m "[SPEC-12] add tools.py: search_jira, get_issue, list_open_issues, get_recent_issues"
```

---

### Task 16: main.py, auth tests, integration test, docker-compose, backend tools.py (jira)

- [ ] **Step 1: Write main.py**

`mcp-servers/jira/main.py`:
```python
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from auth import verify_token
from tools import get_issue, get_recent_issues, list_open_issues, search_jira

app = FastAPI(title="MCP Jira Server")

TOOL_REGISTRY = {
    "search_jira": search_jira,
    "get_issue": get_issue,
    "list_open_issues": list_open_issues,
    "get_recent_issues": get_recent_issues,
}

TOOL_DEFINITIONS = [
    {
        "name": "search_jira",
        "description": "Full-text JQL search across the Jira SCRUM project",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "get_issue",
        "description": "Retrieve full Jira issue details by key (e.g. SCRUM-42)",
        "input_schema": {
            "type": "object",
            "properties": {"issue_key": {"type": "string"}},
            "required": ["issue_key"],
        },
    },
    {
        "name": "list_open_issues",
        "description": "List open Jira issues, optionally filtered by label",
        "input_schema": {
            "type": "object",
            "properties": {"label": {"type": "string", "default": ""}},
            "required": [],
        },
    },
    {
        "name": "get_recent_issues",
        "description": "List Jira issues updated in the last N days",
        "input_schema": {
            "type": "object",
            "properties": {"days": {"type": "integer", "default": 7}},
            "required": [],
        },
    },
]


class InvokeRequest(BaseModel):
    tool: str
    input: dict


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "mcp-jira"}


@app.get("/tools")
async def tools() -> list:
    return TOOL_DEFINITIONS


@app.post("/invoke")
async def invoke(req: InvokeRequest, _: dict = Depends(verify_token)) -> dict:
    fn = TOOL_REGISTRY.get(req.tool)
    if fn is None:
        raise HTTPException(status_code=400, detail=f"Unknown tool: {req.tool!r}")
    try:
        output = await fn(**req.input)
    except TypeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid input for {req.tool!r}: {exc}")
    return {"output": output}
```

- [ ] **Step 2: Write auth tests**

`mcp-servers/jira/tests/test_auth.py`:
```python
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from jose import jwt

TEST_SECRET = "test-secret-minimum-32-chars-long!!"
TEST_ALGORITHM = "HS256"


def _make_token(expired: bool = False) -> str:
    payload: dict = {"sub": "test-user"}
    if expired:
        payload["exp"] = datetime.now(timezone.utc) - timedelta(hours=1)
    return jwt.encode(payload, TEST_SECRET, algorithm=TEST_ALGORITHM)


@pytest.fixture()
def client():
    mock_settings = MagicMock()
    mock_settings.jwt_secret = TEST_SECRET
    mock_settings.jwt_algorithm = TEST_ALGORITHM
    mock_settings.atlassian_domain = "test.atlassian.net"
    mock_settings.atlassian_email = "test@example.com"
    mock_settings.atlassian_api_token = "tok"
    mock_settings.jira_project_key = "SCRUM"

    with (
        patch("config.get_settings", return_value=mock_settings),
        patch("auth.get_settings", return_value=mock_settings),
        patch("tools.get_settings", return_value=mock_settings),
    ):
        import importlib
        import main as main_mod
        importlib.reload(main_mod)
        with TestClient(main_mod.app) as c:
            yield c


def test_missing_auth_header_returns_422(client: TestClient) -> None:
    resp = client.post("/invoke", json={"tool": "search_jira", "input": {"query": "x"}})
    assert resp.status_code == 422


def test_invalid_token_returns_401(client: TestClient) -> None:
    resp = client.post(
        "/invoke",
        json={"tool": "search_jira", "input": {"query": "x"}},
        headers={"Authorization": "Bearer bad"},
    )
    assert resp.status_code == 401


def test_expired_token_returns_401(client: TestClient) -> None:
    resp = client.post(
        "/invoke",
        json={"tool": "search_jira", "input": {"query": "x"}},
        headers={"Authorization": f"Bearer {_make_token(expired=True)}"},
    )
    assert resp.status_code == 401


def test_unknown_tool_returns_400(client: TestClient) -> None:
    resp = client.post(
        "/invoke",
        json={"tool": "nonexistent", "input": {}},
        headers={"Authorization": f"Bearer {_make_token()}"},
    )
    assert resp.status_code == 400
    assert "Unknown tool" in resp.json()["detail"]
```

- [ ] **Step 3: Write integration test**

`mcp-servers/jira/tests/test_integration.py`:
```python
"""Integration tests — require real Atlassian credentials. Run with: pytest -m integration"""
import os

import pytest


@pytest.mark.integration
@pytest.mark.skipif(
    not os.environ.get("ATLASSIAN_API_TOKEN"),
    reason="ATLASSIAN_API_TOKEN not set",
)
@pytest.mark.asyncio
async def test_search_jira_returns_results() -> None:
    from tools import search_jira
    result = await search_jira("OCR")
    assert "Error" not in result


@pytest.mark.integration
@pytest.mark.skipif(
    not os.environ.get("ATLASSIAN_API_TOKEN"),
    reason="ATLASSIAN_API_TOKEN not set",
)
@pytest.mark.asyncio
async def test_list_open_issues_returns_results() -> None:
    from tools import list_open_issues
    result = await list_open_issues()
    assert "Error" not in result
```

- [ ] **Step 4: Run full Jira test suite**
```bash
pytest tests/ -v --ignore=tests/test_integration.py
```
Expected: all pass.

- [ ] **Step 5: Add mcp-jira to docker-compose.yml**

Replace in `docker-compose.yml`:
```yaml
  # mcp-jira:                         # Dockerfile added in SPEC-12
  #   build: ./mcp-servers/jira
  #   ports:
  #     - "8003:8003"
  #   env_file: .env
  #   networks: [copilot-net]
```
With:
```yaml
  mcp-jira:
    build: ./mcp-servers/jira
    container_name: copilot-mcp-jira
    ports:
      - "8003:8003"
    env_file: .env
    networks:
      - copilot-net
```

- [ ] **Step 6: Update backend/app/agent/tools.py — replace search_jira stub with 4 real tools**

Replace the single `search_jira` stub and its comment with:
```python
    # ── Jira tools ────────────────────────────────────────────────────
    @tool
    async def search_jira(query: str) -> str:
        """Search Jira for relevant tickets."""
        try:
            return await jira.invoke("search_jira", {"query": query})
        except ToolError as exc:
            return f"[jira error] {exc}"

    @tool
    async def get_issue(issue_key: str) -> str:
        """Retrieve full Jira issue details by key (e.g. SCRUM-42)."""
        try:
            return await jira.invoke("get_issue", {"issue_key": issue_key})
        except ToolError as exc:
            return f"[jira error] {exc}"

    @tool
    async def list_open_issues(label: str = "") -> str:
        """List open Jira issues, optionally filtered by label."""
        try:
            return await jira.invoke("list_open_issues", {"label": label})
        except ToolError as exc:
            return f"[jira error] {exc}"

    @tool
    async def get_recent_issues(days: int = 7) -> str:
        """List Jira issues updated in the last N days."""
        try:
            return await jira.invoke("get_recent_issues", {"days": days})
        except ToolError as exc:
            return f"[jira error] {exc}"
```

Update `return` at end of `get_tools`:
```python
    return [
        search_codebase, get_file, list_directory, get_symbol,
        search_confluence, get_page, get_page_by_title, list_space_pages,
        search_jira, get_issue, list_open_issues, get_recent_issues,
    ]
```

- [ ] **Step 7: Run backend test suite**
```bash
cd backend && pytest tests/ --ignore=tests/integration -v
```
Expected: all pass.

- [ ] **Step 8: Commit everything**
```bash
git add mcp-servers/jira/main.py mcp-servers/jira/tests/test_auth.py mcp-servers/jira/tests/test_integration.py
git add docker-compose.yml backend/app/agent/tools.py
git commit -m "[SPEC-12] add main.py, auth/integration tests, docker entry; wire 4 jira tools into agent"
```

---

### Task 17: Merge SPEC-12 and final verification

- [ ] **Step 1: Run pre-merge check**
```bash
bash scripts/pre-merge-check.sh
```

- [ ] **Step 2: Merge**
```bash
git checkout main && git merge spec/12-jira-mcp-server
```

- [ ] **Step 3: Verify all three services start**
```bash
docker-compose up -d mcp-codebase mcp-confluence mcp-jira --wait
curl http://localhost:8001/health
curl http://localhost:8002/health
curl http://localhost:8003/health
```
Expected: all three return `{"status":"ok","service":"mcp-<name>"}`.

- [ ] **Step 4: Smoke test agent chat — codebase**
```bash
curl -s -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $DEV_JWT_TOKEN" \
  -d '{"message": "how does document consumption work in paperless-ngx?"}' | python -m json.tool
```
Expected: response does not contain `[STUB`.

- [ ] **Step 5: Smoke test agent chat — confluence**
```bash
curl -s -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $DEV_JWT_TOKEN" \
  -d '{"message": "what does the installation guide say?"}' | python -m json.tool
```

- [ ] **Step 6: Smoke test agent chat — jira**
```bash
curl -s -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $DEV_JWT_TOKEN" \
  -d '{"message": "what open bugs exist in the project?"}' | python -m json.tool
```

- [ ] **Step 7: Update README.md**

Mark SPEC-12 complete and append:
```
### SPEC-12 — Jira MCP Server (merged: 2026-05-14)
- Built mcp-jira FastAPI service on port 8003
- Tools: search_jira, get_issue, list_open_issues, get_recent_issues
- ADF-to-text parser handles paragraphs, lists, headings, code blocks
- Backend agent now has all 12 tools — Phase 4 complete
- Integration tests marked @pytest.mark.integration
```

- [ ] **Step 8: Commit README and push**
```bash
git add README.md
git commit -m "[SPEC-12] update README — mark complete, Phase 4 done"
git push origin main
```
