# SPEC-09 Vector Database Setup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Qdrant RAG retriever (`retrieve()`) that the LangChain agent uses to search the indexed codebase, with Redis query caching and a content-field fix to the indexer.

**Architecture:** `AsyncQdrantClient` singleton queries Qdrant with a scope-based permission filter; results are cached in Redis using a hash of query + sorted scopes as the key. A missing `content` field in the SPEC-04 indexer payload is fixed first, requiring a full re-index of the codebase collection before the retriever tests can pass end-to-end.

**Tech Stack:** Python 3.11, FastAPI, `qdrant-client>=1.9.0` (AsyncQdrantClient), `redis.asyncio` (Redis[str]), LangChain AzureOpenAIEmbeddings, Pydantic v2, pytest-asyncio

---

## Context for the Implementer

You are working on branch `spec/09-vector-database` of the Enterprise AI Copilot repo at `C:\Rohan\Enterprise AI Copilot`.

**Existing code you depend on (do not modify unless instructed):**
- `backend/app/embeddings.py` — `get_embeddings() -> AzureOpenAIEmbeddings` (already mocked in tests via conftest)
- `backend/app/config.py` — `get_settings()` returns `Settings` with `qdrant_url`, `redis_url`, `enable_query_cache`, `embedding_cache_ttl_seconds`
- `backend/tests/conftest.py` — auto-stubs `langchain_openai` and `langgraph.checkpoint.redis` if not installed; also patches `init_memory` on startup — do NOT modify this file

**Backend test commands (run from `backend/` directory):**
```bash
python -m ruff check .
python -m mypy app/
python -m pytest tests/ -v -m "not integration"
```

**Root-level integration test command (run from repo root):**
```bash
python -m pytest tests/integration/ backend/tests/integration/ -v -m integration
```

---

## File Map

```
embeddings/index_codebase.py                     (modify — add "content": ch.text to payload at line 196)
tests/integration/test_indexer_e2e.py            (modify — add "content" to required_fields set)

backend/app/rag/.gitkeep                         (delete)
backend/app/rag/__init__.py                      (create — empty package marker)
backend/app/rag/models.py                        (create — RetrievedChunk Pydantic model)
backend/app/rag/qdrant_client.py                 (create — AsyncQdrantClient singleton + ensure_collection)
backend/app/rag/cache.py                         (create — hash_query, cache_get, cache_set, get_cache_redis)
backend/app/rag/retriever.py                     (create — retrieve() async function)

backend/tests/unit/test_rag_models.py            (create)
backend/tests/unit/test_qdrant_client.py         (create)
backend/tests/unit/test_rag_cache.py             (create)
backend/tests/unit/test_retriever.py             (create)
backend/tests/integration/__init__.py            (create — empty)
backend/tests/integration/test_qdrant_retrieval.py  (create)
```

---

## Task 1: Create spec branch

**Files:** none (git operation only)

- [ ] **Step 1: Create and check out the spec branch**

```bash
git checkout main
git pull
git checkout -b spec/09-vector-database
```

Expected: `Switched to a new branch 'spec/09-vector-database'`

---

## Task 2: Fix indexer — add `content` field to Qdrant payload, re-index codebase

**Files:**
- Modify: `embeddings/index_codebase.py` (lines 190–202)
- Modify: `tests/integration/test_indexer_e2e.py` (line 79)

The SPEC-04 indexer never stored `ch.text` in the Qdrant payload. The `codebase` collection's 5,591 points have no `content` field. Fix the test first (TDD), then fix the indexer, then re-run the indexer against the real codebase collection.

- [ ] **Step 1: Add `"content"` to the required_fields assertion in the existing integration test**

Open `tests/integration/test_indexer_e2e.py` and change line 79:

```python
# Before:
required_fields = {"file_path", "language", "chunk_type", "content_hash", "source"}

# After:
required_fields = {"file_path", "language", "chunk_type", "content_hash", "source", "content"}
```

- [ ] **Step 2: Run the test to confirm it now fails (content field not yet in payload)**

```bash
python -m pytest tests/integration/test_indexer_e2e.py::test_metadata_fields_present_on_indexed_points -v -m integration
```

Expected: FAIL — `AssertionError: Point ... missing fields: {'content'}`

- [ ] **Step 3: Add `"content": ch.text` to the payload in `embeddings/index_codebase.py`**

In `embeddings/index_codebase.py`, change lines 190–202 (the `payload={...}` dict inside the `PointStruct` list comprehension):

```python
# Before:
payload={
    "file_path": relative,
    "relative_path": relative,
    "language": language,
    "chunk_type": ch.chunk_type,
    "chunk_name": ch.chunk_name,
    "content_hash": h,
    "source": "paperless-ngx",
    "repo_commit": repo_commit,
    "line_start": ch.line_start,
    "line_end": ch.line_end,
    "scope": "codebase:read",
},

# After:
payload={
    "content": ch.text,
    "file_path": relative,
    "relative_path": relative,
    "language": language,
    "chunk_type": ch.chunk_type,
    "chunk_name": ch.chunk_name,
    "content_hash": h,
    "source": "paperless-ngx",
    "repo_commit": repo_commit,
    "line_start": ch.line_start,
    "line_end": ch.line_end,
    "scope": "codebase:read",
},
```

- [ ] **Step 4: Run the integration test to confirm it now passes**

```bash
python -m pytest tests/integration/test_indexer_e2e.py -v -m integration
```

Expected: 3 PASSED

- [ ] **Step 5: Re-index the codebase collection with `--full-reindex` to backfill `content` on all existing points**

The existing 5,591 Qdrant points have no `content` field. `--full-reindex` drops and recreates the collection, then re-embeds and re-upserts all chunks.

```bash
# Run from repo root. Requires .env with Azure credentials and running Qdrant.
python -m embeddings.index_codebase \
  --repo-path <path-to-paperless-ngx-repo> \
  --collection codebase \
  --full-reindex
```

Replace `<path-to-paperless-ngx-repo>` with the actual path where paperless-ngx is cloned (check `.env` or prior session notes for the path used in SPEC-04).

Expected output ends with: `Done: 5591 new, 0 skipped, 0 deleted` (numbers may vary slightly).

- [ ] **Step 6: Commit**

```bash
git add embeddings/index_codebase.py tests/integration/test_indexer_e2e.py
git commit -m "[SPEC-09] add content field to Qdrant payload; update integration test"
```

---

## Task 3: RetrievedChunk model and RAG package init

**Files:**
- Delete: `backend/app/rag/.gitkeep`
- Create: `backend/app/rag/__init__.py`
- Create: `backend/app/rag/models.py`
- Create: `backend/tests/unit/test_rag_models.py`

- [ ] **Step 1: Write the failing test**

Create `backend/tests/unit/test_rag_models.py`:

```python
"""Tests for RAG Pydantic models."""
from app.rag.models import RetrievedChunk


def test_retrieved_chunk_constructs_with_required_fields() -> None:
    chunk = RetrievedChunk(
        content="def foo(): pass",
        file_path="src/foo.py",
        chunk_type="function",
        chunk_name="foo",
        score=0.95,
        source="paperless-ngx",
        scope="codebase:read",
    )
    assert chunk.content == "def foo(): pass"
    assert chunk.score == 0.95
    assert chunk.line_start is None
    assert chunk.line_end is None


def test_retrieved_chunk_constructs_with_optional_line_numbers() -> None:
    chunk = RetrievedChunk(
        content="x = 1",
        file_path="src/x.py",
        chunk_type="block",
        chunk_name="x",
        score=0.5,
        source="paperless-ngx",
        scope="codebase:read",
        line_start=10,
        line_end=20,
    )
    assert chunk.line_start == 10
    assert chunk.line_end == 20
```

- [ ] **Step 2: Run the test to confirm it fails**

```bash
cd backend && python -m pytest tests/unit/test_rag_models.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'app.rag'`

- [ ] **Step 3: Remove `.gitkeep` and create the package files**

```bash
# From repo root:
del backend\app\rag\.gitkeep
```

Create `backend/app/rag/__init__.py`:

```python
"""RAG (Retrieval-Augmented Generation) package."""
```

Create `backend/app/rag/models.py`:

```python
"""Pydantic models for the RAG retrieval layer."""
from pydantic import BaseModel


class RetrievedChunk(BaseModel):
    """A single retrieved document chunk returned by the retriever."""

    content: str
    file_path: str
    chunk_type: str
    chunk_name: str
    score: float
    source: str
    scope: str
    line_start: int | None = None
    line_end: int | None = None
```

- [ ] **Step 4: Run the test to confirm it passes**

```bash
cd backend && python -m pytest tests/unit/test_rag_models.py -v
```

Expected: 2 PASSED

- [ ] **Step 5: Commit**

```bash
git add backend/app/rag/__init__.py backend/app/rag/models.py \
        backend/tests/unit/test_rag_models.py
git commit -m "[SPEC-09] add RAG package init and RetrievedChunk model"
```

---

## Task 4: AsyncQdrantClient singleton and `ensure_collection`

**Files:**
- Create: `backend/app/rag/qdrant_client.py`
- Create: `backend/tests/unit/test_qdrant_client.py`

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/unit/test_qdrant_client.py`:

```python
"""Tests for the AsyncQdrantClient singleton and ensure_collection helper."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


@pytest.fixture(autouse=True)
def clear_qdrant_cache() -> None:
    """Clear the lru_cache on get_qdrant before and after each test."""
    try:
        from app.rag.qdrant_client import get_qdrant
        get_qdrant.cache_clear()
    except ImportError:
        pass
    yield
    try:
        from app.rag.qdrant_client import get_qdrant
        get_qdrant.cache_clear()
    except ImportError:
        pass


def test_get_qdrant_constructs_client_with_settings_url() -> None:
    with (
        patch("app.rag.qdrant_client.AsyncQdrantClient") as mock_cls,
        patch("app.rag.qdrant_client.get_settings") as mock_settings,
    ):
        mock_settings.return_value.qdrant_url = "http://localhost:6333"
        from app.rag.qdrant_client import get_qdrant
        client = get_qdrant()
    mock_cls.assert_called_once_with(url="http://localhost:6333")
    assert client is mock_cls.return_value


def test_get_qdrant_returns_same_instance_on_repeated_calls() -> None:
    with (
        patch("app.rag.qdrant_client.AsyncQdrantClient"),
        patch("app.rag.qdrant_client.get_settings"),
    ):
        from app.rag.qdrant_client import get_qdrant
        a = get_qdrant()
        b = get_qdrant()
    assert a is b


@pytest.mark.asyncio
async def test_ensure_collection_creates_when_not_existing() -> None:
    from qdrant_client.models import Distance, VectorParams
    mock_client = AsyncMock()
    mock_client.get_collections.return_value = MagicMock(collections=[])
    with patch("app.rag.qdrant_client.get_qdrant", return_value=mock_client):
        from app.rag.qdrant_client import ensure_collection
        await ensure_collection("my_collection")
    mock_client.create_collection.assert_awaited_once()
    call_kwargs = mock_client.create_collection.call_args.kwargs
    assert call_kwargs["collection_name"] == "my_collection"
    assert isinstance(call_kwargs["vectors_config"], VectorParams)
    assert call_kwargs["vectors_config"].distance == Distance.COSINE
    assert call_kwargs["vectors_config"].size == 1536


@pytest.mark.asyncio
async def test_ensure_collection_skips_creation_when_already_exists() -> None:
    existing_col = MagicMock()
    existing_col.name = "my_collection"
    mock_client = AsyncMock()
    mock_client.get_collections.return_value = MagicMock(collections=[existing_col])
    with patch("app.rag.qdrant_client.get_qdrant", return_value=mock_client):
        from app.rag.qdrant_client import ensure_collection
        await ensure_collection("my_collection")
    mock_client.create_collection.assert_not_awaited()
```

- [ ] **Step 2: Run the tests to confirm they fail**

```bash
cd backend && python -m pytest tests/unit/test_qdrant_client.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'app.rag.qdrant_client'`

- [ ] **Step 3: Implement `backend/app/rag/qdrant_client.py`**

```python
"""AsyncQdrantClient singleton and collection management."""
from functools import lru_cache

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, VectorParams

from app.config import get_settings


@lru_cache
def get_qdrant() -> AsyncQdrantClient:
    """Return a cached AsyncQdrantClient instance."""
    return AsyncQdrantClient(url=get_settings().qdrant_url)


async def ensure_collection(name: str, vector_size: int = 1536) -> None:
    """Create the Qdrant collection if it does not already exist."""
    client = get_qdrant()
    existing = [c.name for c in (await client.get_collections()).collections]
    if name not in existing:
        await client.create_collection(
            collection_name=name,
            vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
        )
```

- [ ] **Step 4: Run the tests to confirm they pass**

```bash
cd backend && python -m pytest tests/unit/test_qdrant_client.py -v
```

Expected: 4 PASSED

- [ ] **Step 5: Commit**

```bash
git add backend/app/rag/qdrant_client.py backend/tests/unit/test_qdrant_client.py
git commit -m "[SPEC-09] add AsyncQdrantClient singleton and ensure_collection helper"
```

---

## Task 5: Cache module — `hash_query`, `cache_get`, `cache_set`

**Files:**
- Create: `backend/app/rag/cache.py`
- Create: `backend/tests/unit/test_rag_cache.py`

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/unit/test_rag_cache.py`:

```python
"""Tests for the RAG embedding query cache."""
import json
import pytest
from unittest.mock import AsyncMock, patch


# ── hash_query ────────────────────────────────────────────────────────────────

def test_hash_query_is_deterministic() -> None:
    from app.rag.cache import hash_query
    assert hash_query("hello", ["codebase:read"]) == hash_query("hello", ["codebase:read"])


def test_hash_query_scope_order_insensitive() -> None:
    from app.rag.cache import hash_query
    assert hash_query("q", ["a", "b"]) == hash_query("q", ["b", "a"])


def test_hash_query_different_queries_produce_different_keys() -> None:
    from app.rag.cache import hash_query
    assert hash_query("q1", ["s"]) != hash_query("q2", ["s"])


def test_hash_query_different_scopes_produce_different_keys() -> None:
    from app.rag.cache import hash_query
    assert hash_query("q", ["s1"]) != hash_query("q", ["s2"])


def test_hash_query_returns_16_character_hex_string() -> None:
    from app.rag.cache import hash_query
    result = hash_query("test", ["scope:read"])
    assert len(result) == 16
    assert all(c in "0123456789abcdef" for c in result)


# ── cache_get ────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_cache_get_returns_none_on_miss() -> None:
    mock_redis = AsyncMock()
    mock_redis.get.return_value = None
    with patch("app.rag.cache.get_cache_redis", return_value=mock_redis):
        from app.rag.cache import cache_get
        result = await cache_get("rag:codebase:abc123")
    assert result is None


@pytest.mark.asyncio
async def test_cache_get_returns_deserialized_list_on_hit() -> None:
    mock_redis = AsyncMock()
    data = [{"content": "foo", "score": 0.9, "file_path": "f.py"}]
    mock_redis.get.return_value = json.dumps(data)
    with patch("app.rag.cache.get_cache_redis", return_value=mock_redis):
        from app.rag.cache import cache_get
        result = await cache_get("some-key")
    assert result == data


# ── cache_set ────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_cache_set_calls_redis_set_with_serialized_data_and_ttl() -> None:
    mock_redis = AsyncMock()
    chunks = [{"content": "bar", "score": 0.7}]
    with patch("app.rag.cache.get_cache_redis", return_value=mock_redis):
        from app.rag.cache import cache_set
        await cache_set("my-key", chunks, 3600)
    mock_redis.set.assert_awaited_once_with("my-key", json.dumps(chunks), ex=3600)
```

- [ ] **Step 2: Run the tests to confirm they fail**

```bash
cd backend && python -m pytest tests/unit/test_rag_cache.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'app.rag.cache'`

- [ ] **Step 3: Implement `backend/app/rag/cache.py`**

```python
"""Embedding query cache backed by Redis."""
import hashlib
import json

from redis.asyncio import Redis

from app.config import get_settings

_redis: Redis[str] | None = None


def get_cache_redis() -> Redis[str]:
    """Return the module-level Redis singleton, creating it on first call."""
    global _redis
    if _redis is None:
        _redis = Redis.from_url(  # type: ignore[assignment]
            get_settings().redis_url, decode_responses=True
        )
    return _redis


def hash_query(query: str, scopes: list[str]) -> str:
    """16-char hex digest of query + sorted scopes — cache-key safe."""
    payload = json.dumps({"q": query, "s": sorted(scopes)}, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


async def cache_get(key: str) -> list[dict[str, object]] | None:
    """Return cached JSON list or None on miss."""
    raw = await get_cache_redis().get(key)
    if raw is None:
        return None
    result: list[dict[str, object]] = json.loads(raw)
    return result


async def cache_set(key: str, data: list[dict[str, object]], ttl: int) -> None:
    """Serialize and store data with the given TTL (seconds)."""
    await get_cache_redis().set(key, json.dumps(data), ex=ttl)
```

- [ ] **Step 4: Run the tests to confirm they pass**

```bash
cd backend && python -m pytest tests/unit/test_rag_cache.py -v
```

Expected: 8 PASSED

- [ ] **Step 5: Commit**

```bash
git add backend/app/rag/cache.py backend/tests/unit/test_rag_cache.py
git commit -m "[SPEC-09] add Redis query cache module with hash_query, cache_get, cache_set"
```

---

## Task 6: Retriever — `retrieve()` async function

**Files:**
- Create: `backend/app/rag/retriever.py`
- Create: `backend/tests/unit/test_retriever.py`

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/unit/test_retriever.py`:

```python
"""Tests for the RAG retrieve() function."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


def _make_qdrant_hit(
    content: str,
    score: float,
    scope: str = "codebase:read",
    chunk_name: str = "foo",
) -> MagicMock:
    """Build a mock Qdrant ScoredPoint."""
    hit = MagicMock()
    hit.score = score
    hit.payload = {
        "content": content,
        "file_path": "src/foo.py",
        "chunk_type": "function",
        "chunk_name": chunk_name,
        "source": "paperless-ngx",
        "scope": scope,
        "line_start": 1,
        "line_end": 10,
    }
    return hit


@pytest.mark.asyncio
async def test_retrieve_returns_list_of_retrieved_chunks() -> None:
    mock_qdrant = AsyncMock()
    mock_qdrant.search.return_value = [_make_qdrant_hit("def foo(): pass", 0.95)]
    mock_embeddings = AsyncMock()
    mock_embeddings.aembed_query.return_value = [0.1] * 1536
    mock_settings = MagicMock()
    mock_settings.enable_query_cache = False

    with (
        patch("app.rag.retriever.get_qdrant", return_value=mock_qdrant),
        patch("app.rag.retriever.get_embeddings", return_value=mock_embeddings),
        patch("app.rag.retriever.get_settings", return_value=mock_settings),
    ):
        from app.rag.retriever import retrieve
        chunks = await retrieve("find foo", scopes=["codebase:read"])

    assert len(chunks) == 1
    assert chunks[0].content == "def foo(): pass"
    assert chunks[0].score == 0.95
    assert chunks[0].file_path == "src/foo.py"


@pytest.mark.asyncio
async def test_retrieve_passes_top_k_as_limit_to_qdrant() -> None:
    mock_qdrant = AsyncMock()
    mock_qdrant.search.return_value = []
    mock_embeddings = AsyncMock()
    mock_embeddings.aembed_query.return_value = [0.0] * 1536
    mock_settings = MagicMock()
    mock_settings.enable_query_cache = False

    with (
        patch("app.rag.retriever.get_qdrant", return_value=mock_qdrant),
        patch("app.rag.retriever.get_embeddings", return_value=mock_embeddings),
        patch("app.rag.retriever.get_settings", return_value=mock_settings),
    ):
        from app.rag.retriever import retrieve
        await retrieve("q", scopes=["codebase:read"], top_k=3)

    call_kwargs = mock_qdrant.search.call_args.kwargs
    assert call_kwargs["limit"] == 3


@pytest.mark.asyncio
async def test_retrieve_scope_filter_uses_match_any_with_provided_scopes() -> None:
    from qdrant_client.models import MatchAny
    mock_qdrant = AsyncMock()
    mock_qdrant.search.return_value = []
    mock_embeddings = AsyncMock()
    mock_embeddings.aembed_query.return_value = [0.0] * 1536
    mock_settings = MagicMock()
    mock_settings.enable_query_cache = False

    with (
        patch("app.rag.retriever.get_qdrant", return_value=mock_qdrant),
        patch("app.rag.retriever.get_embeddings", return_value=mock_embeddings),
        patch("app.rag.retriever.get_settings", return_value=mock_settings),
    ):
        from app.rag.retriever import retrieve
        await retrieve("q", scopes=["codebase:read", "confluence:read"])

    call_kwargs = mock_qdrant.search.call_args.kwargs
    scope_filter = call_kwargs["query_filter"]
    condition = scope_filter.must[0]
    assert isinstance(condition.match, MatchAny)
    assert set(condition.match.any) == {"codebase:read", "confluence:read"}


@pytest.mark.asyncio
async def test_retrieve_cache_hit_skips_embedding_call() -> None:
    cached_data = [
        {
            "content": "cached chunk",
            "file_path": "f.py",
            "chunk_type": "function",
            "chunk_name": "f",
            "score": 0.8,
            "source": "paperless-ngx",
            "scope": "codebase:read",
            "line_start": None,
            "line_end": None,
        }
    ]
    mock_settings = MagicMock()
    mock_settings.enable_query_cache = True
    mock_embeddings = AsyncMock()

    with (
        patch("app.rag.retriever.get_settings", return_value=mock_settings),
        patch("app.rag.retriever.cache_get", new=AsyncMock(return_value=cached_data)),
        patch("app.rag.retriever.get_embeddings", return_value=mock_embeddings),
    ):
        from app.rag.retriever import retrieve
        chunks = await retrieve("q", scopes=["codebase:read"])

    mock_embeddings.aembed_query.assert_not_called()
    assert len(chunks) == 1
    assert chunks[0].content == "cached chunk"


@pytest.mark.asyncio
async def test_retrieve_cache_miss_calls_cache_set_with_correct_ttl() -> None:
    mock_qdrant = AsyncMock()
    mock_qdrant.search.return_value = [_make_qdrant_hit("result", 0.9)]
    mock_embeddings = AsyncMock()
    mock_embeddings.aembed_query.return_value = [0.0] * 1536
    mock_settings = MagicMock()
    mock_settings.enable_query_cache = True
    mock_settings.embedding_cache_ttl_seconds = 3600
    mock_cache_set = AsyncMock()

    with (
        patch("app.rag.retriever.get_qdrant", return_value=mock_qdrant),
        patch("app.rag.retriever.get_embeddings", return_value=mock_embeddings),
        patch("app.rag.retriever.get_settings", return_value=mock_settings),
        patch("app.rag.retriever.cache_get", new=AsyncMock(return_value=None)),
        patch("app.rag.retriever.cache_set", new=mock_cache_set),
    ):
        from app.rag.retriever import retrieve
        await retrieve("q", scopes=["codebase:read"])

    mock_cache_set.assert_awaited_once()
    assert mock_cache_set.call_args.args[2] == 3600  # ttl is 3rd positional arg


@pytest.mark.asyncio
async def test_retrieve_cache_disabled_skips_both_cache_get_and_cache_set() -> None:
    mock_qdrant = AsyncMock()
    mock_qdrant.search.return_value = []
    mock_embeddings = AsyncMock()
    mock_embeddings.aembed_query.return_value = [0.0] * 1536
    mock_settings = MagicMock()
    mock_settings.enable_query_cache = False
    mock_cache_get = AsyncMock()
    mock_cache_set = AsyncMock()

    with (
        patch("app.rag.retriever.get_qdrant", return_value=mock_qdrant),
        patch("app.rag.retriever.get_embeddings", return_value=mock_embeddings),
        patch("app.rag.retriever.get_settings", return_value=mock_settings),
        patch("app.rag.retriever.cache_get", new=mock_cache_get),
        patch("app.rag.retriever.cache_set", new=mock_cache_set),
    ):
        from app.rag.retriever import retrieve
        await retrieve("q", scopes=["codebase:read"])

    mock_cache_get.assert_not_called()
    mock_cache_set.assert_not_called()
```

- [ ] **Step 2: Run the tests to confirm they fail**

```bash
cd backend && python -m pytest tests/unit/test_retriever.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'app.rag.retriever'`

- [ ] **Step 3: Implement `backend/app/rag/retriever.py`**

```python
"""Permission-scoped Qdrant RAG retriever with Redis caching."""
from qdrant_client.models import FieldCondition, Filter, MatchAny

from app.config import get_settings
from app.embeddings import get_embeddings
from app.rag.cache import cache_get, cache_set, hash_query
from app.rag.models import RetrievedChunk
from app.rag.qdrant_client import get_qdrant


async def retrieve(
    query: str,
    scopes: list[str],
    collection: str = "codebase",
    top_k: int = 8,
) -> list[RetrievedChunk]:
    """Embed query, filter by scope, return top_k relevant chunks (cached).

    Results are ordered by relevance score descending (Qdrant's default).
    Cache is keyed by collection + hash(query, sorted_scopes).
    """
    settings = get_settings()
    cache_key = f"rag:{collection}:{hash_query(query, scopes)}"

    if settings.enable_query_cache:
        cached = await cache_get(cache_key)
        if cached is not None:
            return [RetrievedChunk.model_validate(c) for c in cached]

    query_vector = await get_embeddings().aembed_query(query)

    scope_filter = Filter(
        must=[FieldCondition(key="scope", match=MatchAny(any=scopes))]
    )

    results = await get_qdrant().search(
        collection_name=collection,
        query_vector=query_vector,
        query_filter=scope_filter,
        limit=top_k,
        with_payload=True,
    )

    chunks = [
        RetrievedChunk(
            content=r.payload["content"],
            file_path=r.payload["file_path"],
            chunk_type=r.payload["chunk_type"],
            chunk_name=r.payload.get("chunk_name", ""),
            score=r.score,
            source=r.payload["source"],
            scope=r.payload["scope"],
            line_start=r.payload.get("line_start"),
            line_end=r.payload.get("line_end"),
        )
        for r in results
    ]

    if settings.enable_query_cache:
        await cache_set(  # type: ignore[arg-type]
            cache_key,
            [c.model_dump() for c in chunks],
            settings.embedding_cache_ttl_seconds,
        )

    return chunks
```

- [ ] **Step 4: Run the tests to confirm they pass**

```bash
cd backend && python -m pytest tests/unit/test_retriever.py -v
```

Expected: 6 PASSED

- [ ] **Step 5: Commit**

```bash
git add backend/app/rag/retriever.py backend/tests/unit/test_retriever.py
git commit -m "[SPEC-09] add retrieve() function with scope filter and Redis cache"
```

---

## Task 7: Integration test against live Qdrant codebase collection

**Files:**
- Create: `backend/tests/integration/__init__.py`
- Create: `backend/tests/integration/test_qdrant_retrieval.py`

This test requires Qdrant running with the re-indexed `codebase` collection (Task 2 Step 5) AND real Azure OpenAI credentials in `.env`.

- [ ] **Step 1: Create the integration test directory and init**

Create `backend/tests/integration/__init__.py` (empty file).

- [ ] **Step 2: Write `backend/tests/integration/test_qdrant_retrieval.py`**

```python
"""Integration test: real Qdrant query against the indexed codebase collection.

Prerequisites:
  - Qdrant running with 'codebase' collection re-indexed with content field (Task 2, Step 5)
  - Real Azure OpenAI credentials in .env (for embedding the query)

Run: cd backend && pytest tests/integration/test_qdrant_retrieval.py -v -m integration
"""
import asyncio

import pytest


@pytest.mark.integration
def test_retrieve_returns_chunks_for_document_consumption_query() -> None:
    """Real Qdrant query returns at least one RetrievedChunk."""

    async def _run() -> list:
        from app.rag.retriever import retrieve
        return await retrieve(
            "how does document consumption work",
            scopes=["codebase:read"],
        )

    chunks = asyncio.run(_run())
    assert len(chunks) >= 1


@pytest.mark.integration
def test_retrieve_chunks_have_non_empty_content_field() -> None:
    """All returned chunks have non-empty content — verifies the payload fix."""

    async def _run() -> list:
        from app.rag.retriever import retrieve
        return await retrieve(
            "document consumption",
            scopes=["codebase:read"],
            top_k=5,
        )

    chunks = asyncio.run(_run())
    assert len(chunks) >= 1
    assert all(chunk.content for chunk in chunks), "Found chunk with empty content"


@pytest.mark.integration
def test_retrieve_results_are_ordered_by_score_descending() -> None:
    """Results come back in descending relevance order."""

    async def _run() -> list:
        from app.rag.retriever import retrieve
        return await retrieve(
            "document consumption pipeline",
            scopes=["codebase:read"],
            top_k=5,
        )

    chunks = asyncio.run(_run())
    if len(chunks) >= 2:
        for i in range(len(chunks) - 1):
            assert chunks[i].score >= chunks[i + 1].score, (
                f"Score out of order at index {i}: {chunks[i].score} < {chunks[i+1].score}"
            )
```

- [ ] **Step 3: Run the integration test (requires Qdrant + Azure credentials)**

```bash
cd backend && python -m pytest tests/integration/test_qdrant_retrieval.py -v -m integration
```

Expected: 3 PASSED. If Azure credentials are not configured, these tests will fail with an auth error — that is acceptable for CI; they pass in a properly configured dev environment.

- [ ] **Step 4: Commit**

```bash
git add backend/tests/integration/__init__.py \
        backend/tests/integration/test_qdrant_retrieval.py
git commit -m "[SPEC-09] add integration test for real Qdrant retrieval against codebase collection"
```

---

## Task 8: Pre-merge check, merge to main, update README

**Files:**
- Modify: `README.md` (SPEC-09 status row + changelog entry)

- [ ] **Step 1: Run the full pre-merge check from repo root**

```bash
bash scripts/pre-merge-check.sh
```

Expected: `=== All checks passed ===`

Fix any lint or type errors before proceeding. Common issues:
- `ANN201` — add return type annotations to any public functions missing them
- `I001` — run `python -m ruff check --fix .` in `backend/` to auto-fix import ordering
- `type-arg` — add `# type: ignore[type-arg]` to bare generic types from external libraries

Re-run `bash scripts/pre-merge-check.sh` after fixing until exit code is 0.

- [ ] **Step 2: Merge to main**

```bash
git checkout main
git merge spec/09-vector-database
```

- [ ] **Step 3: Update README.md — change SPEC-09 status row**

In `README.md`, change the SPEC-09 row from:

```
| SPEC-09 | Vector Database Setup | spec/09-vector-database | ⏳ Not Started |
```

to:

```
| SPEC-09 | Vector Database Setup | spec/09-vector-database | ✅ Complete |
```

- [ ] **Step 4: Append changelog entry for SPEC-09**

At the bottom of the `## Changelog` section in `README.md`, add:

```markdown
### SPEC-09 — Vector Database Setup (merged: 2026-05-14)
- Added backend/app/rag/: models.py (RetrievedChunk), qdrant_client.py (AsyncQdrantClient singleton), cache.py (Redis query cache), retriever.py (retrieve() function)
- Fixed SPEC-04 gap: added "content": ch.text to Qdrant payload in embeddings/index_codebase.py; re-indexed codebase collection with --full-reindex
- retrieve() uses AsyncQdrantClient, MatchAny scope filter, and Redis cache (TTL from embedding_cache_ttl_seconds)
- Tests: 20 unit tests passing (6 retriever + 8 cache + 4 qdrant_client + 2 models); 3 integration tests passing against live Qdrant
```

- [ ] **Step 5: Commit the README update**

```bash
git add README.md
git commit -m "[SPEC-09] update README — mark complete, add changelog entry"
```

- [ ] **Step 6: Push to origin**

```bash
git push origin main
```

---

## Self-Review Checklist

**Spec coverage:**
- ✅ AC#1 — `retrieve()` returns `list[RetrievedChunk]` — Task 6
- ✅ AC#2 — Results ordered by score descending — Qdrant default + integration test
- ✅ AC#3 — Out-of-scope chunks excluded — `MatchAny(any=scopes)` filter, test in Task 6
- ✅ AC#4 — Repeated query returns cached results — cache hit test in Task 6
- ✅ AC#5 — `top_k` limits results — `limit=top_k` test in Task 6
- ✅ AC#6 — `pytest tests/unit/test_retriever.py -v` passes — Task 6
- ✅ Content gap fix — Task 2 (adds `content` field, re-indexes, updates integration test)
- ✅ Integration test — Task 7

**No placeholders:** All steps have complete code. No TBDs.

**Type consistency:** `RetrievedChunk` defined in Task 3, used identically in Tasks 6 and 7. `cache_get`/`cache_set` defined in Task 5, used identically in Task 6. `get_qdrant()` defined in Task 4, used identically in Task 6.
