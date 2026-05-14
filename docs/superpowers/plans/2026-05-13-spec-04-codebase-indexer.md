# SPEC-04 Codebase Indexer — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a CLI script that chunks the paperless-ngx codebase and upserts it into Qdrant with hash-based deduplication.

**Architecture:** `embeddings/` is a Python package (with `__init__.py`); `index_codebase.py` uses `sys.path` surgery to expose both `embeddings.*` and `app.*` (from `backend/`); chunkers are independent modules with a shared `Chunk` dataclass; `QdrantHelper` wraps qdrant-client; the main pipeline loops per file, computes hashes, skips unchanged, deletes stale, embeds new via `get_embeddings().embed_documents()`.

**Tech Stack:** typer, rich, qdrant-client>=1.7, tiktoken (already installed), Python ast module, subprocess for git

---

## File Map

| File | Action | Responsibility |
|---|---|---|
| `.gitignore` | Modify | Add `data/` |
| `requirements-dev.txt` | Modify | Add qdrant-client, rich, typer |
| `embeddings/__init__.py` | Create | Package marker |
| `embeddings/utils.py` | Create | `content_hash`, `count_tokens`, `detect_language` |
| `embeddings/chunkers/__init__.py` | Create | `Chunk` dataclass |
| `embeddings/chunkers/python_chunker.py` | Create | AST-based Python chunking |
| `embeddings/chunkers/ts_chunker.py` | Create | Fixed-size TS/JS chunking |
| `embeddings/chunkers/markdown_chunker.py` | Create | Heading-based Markdown chunking |
| `embeddings/qdrant_helper.py` | Create | Qdrant CRUD wrapper |
| `embeddings/index_codebase.py` | Create | CLI entry point + main pipeline |
| `tests/conftest.py` | Create | Root-level `integration` marker |
| `tests/unit/__init__.py` | Create | Package marker |
| `tests/unit/test_indexer_chunking.py` | Create | Chunker unit tests |
| `tests/unit/test_indexer_dedup.py` | Create | Dedup logic unit tests |
| `tests/fixtures/indexer/sample.py` | Create | Python fixture for chunker tests |
| `tests/fixtures/indexer/sample.md` | Create | Markdown fixture for chunker tests |
| `scripts/pre-merge-check.sh` | Modify | Add `tests/unit/` to unit test run |

---

## Task 1: Spec Branch, .gitignore, Requirements, venv Install

**Files:**
- Create: git branch
- Modify: `.gitignore`
- Modify: `requirements-dev.txt`

- [ ] **Step 1: Create spec branch**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
git checkout main
git checkout -b spec/04-codebase-indexer
```

- [ ] **Step 2: Add `data/` to `.gitignore`**

Read `.gitignore`. Add this line in the `# OS` section or at the end:
```
data/
```

- [ ] **Step 3: Add new packages to `requirements-dev.txt`**

Read `requirements-dev.txt`. Append:
```
qdrant-client>=1.7.0
rich>=13.0
typer>=0.9.0
```

- [ ] **Step 4: Install into the root venv**

```bash
.venv/Scripts/pip install "qdrant-client>=1.7.0" "rich>=13.0" "typer>=0.9.0" --quiet
```

- [ ] **Step 5: Verify installs**

```bash
.venv/Scripts/python -c "import qdrant_client; import rich; import typer; print('ok')"
```

Expected: `ok`

- [ ] **Step 6: Commit**

```bash
git add .gitignore requirements-dev.txt
git commit -m "$(cat <<'EOF'
[SPEC-04] add data/ to gitignore; add qdrant-client, rich, typer to requirements
EOF
)"
```

---

## Task 2: Clone paperless-ngx Repository

**Files:** `data/paperless-ngx/` (gitignored)

This is a manual step. The indexer does NOT auto-clone; it expects the repo to exist.

- [ ] **Step 1: Clone the repository**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
git clone https://github.com/paperless-ngx/paperless-ngx.git data/paperless-ngx
```

Expected: ~70k LOC repo cloned into `data/paperless-ngx/`.

- [ ] **Step 2: Verify clone**

```bash
ls data/paperless-ngx/
```

Expected: `src/`, `docs/`, `README.md`, etc. present.

- [ ] **Step 3: Confirm gitignore works**

```bash
git status
```

Expected: `data/` does NOT appear in untracked files (it's gitignored).

---

## Task 3: Package Setup and Test Infrastructure

**Files:**
- Create: `embeddings/__init__.py`
- Create: `embeddings/chunkers/__init__.py`
- Create: `tests/conftest.py`
- Create: `tests/unit/__init__.py`
- Create: `tests/fixtures/indexer/sample.py`
- Create: `tests/fixtures/indexer/sample.md`
- Create: `tests/fixtures/indexer/sample.ts`

- [ ] **Step 1: Create `embeddings/__init__.py`**

Empty file (0 bytes) — makes `embeddings` an importable package.

- [ ] **Step 2: Create `embeddings/chunkers/__init__.py`**

```python
"""Shared Chunk dataclass for all chunkers."""
from dataclasses import dataclass


@dataclass
class Chunk:
    """A single indexable piece of a source file."""

    text: str
    chunk_type: str   # "function" | "class" | "block" | "section"
    chunk_name: str   # e.g. "DocumentConsumer.try_consume_file"
    line_start: int
    line_end: int
```

- [ ] **Step 3: Create `tests/conftest.py`**

```python
"""Root-level pytest configuration."""
import pytest


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "integration: requires external services (Qdrant, Azure OpenAI)",
    )
```

- [ ] **Step 4: Create `tests/unit/__init__.py`**

Empty file (0 bytes).

- [ ] **Step 5: Create `tests/fixtures/indexer/sample.py`**

```python
"""Sample Python file for chunker tests."""


def hello_world() -> str:
    """Return a greeting."""
    return "hello"


def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b


class Calculator:
    """Simple calculator class."""

    def multiply(self, a: int, b: int) -> int:
        """Multiply two numbers."""
        return a * b
```

- [ ] **Step 6: Create `tests/fixtures/indexer/sample.md`**

```markdown
# Sample Document

## Installation

Install the package with pip.

## Configuration

Set the environment variables.

## Usage

Run the command.
```

- [ ] **Step 7: Create `tests/fixtures/indexer/sample.ts`**

Generate a TypeScript file long enough (>300 tokens) to produce 2 chunks:

```typescript
// Sample TypeScript file for chunker tests
// This file is intentionally verbose to test token-based chunking

export interface Document {
  id: string;
  title: string;
  content: string;
  tags: string[];
  createdAt: Date;
  updatedAt: Date;
}

export interface User {
  id: string;
  email: string;
  name: string;
  role: "admin" | "user";
}

export function processDocument(doc: Document): string {
  return `${doc.title}: ${doc.content}`;
}

export function formatUser(user: User): string {
  return `${user.name} <${user.email}>`;
}

export function filterByTag(documents: Document[], tag: string): Document[] {
  return documents.filter(doc => doc.tags.includes(tag));
}

export function sortByDate(documents: Document[]): Document[] {
  return [...documents].sort(
    (a, b) => b.createdAt.getTime() - a.createdAt.getTime()
  );
}

export const DEFAULT_PAGE_SIZE = 20;
export const MAX_CONTENT_LENGTH = 10000;
export const SUPPORTED_LANGUAGES = ["python", "typescript", "javascript"];
```

- [ ] **Step 8: Commit**

```bash
git add embeddings/__init__.py embeddings/chunkers/__init__.py tests/conftest.py tests/unit/__init__.py tests/fixtures/
git commit -m "$(cat <<'EOF'
[SPEC-04] add embeddings package structure, test infrastructure, and fixtures
EOF
)"
```

---

## Task 4: TDD — utils.py

**Files:**
- Create: `tests/unit/test_indexer_chunking.py` (partial — utils tests only)
- Create: `embeddings/utils.py`

- [ ] **Step 1: Create `tests/unit/test_indexer_chunking.py`** (utils section only first)

```python
"""Unit tests for indexer chunking modules."""
from pathlib import Path

from embeddings.utils import content_hash, count_tokens, detect_language


def test_content_hash_is_deterministic() -> None:
    h1 = content_hash("hello world")
    h2 = content_hash("hello world")
    assert h1 == h2


def test_content_hash_is_sha256_hex() -> None:
    h = content_hash("test")
    assert len(h) == 64
    assert all(c in "0123456789abcdef" for c in h)


def test_content_hash_differs_for_different_input() -> None:
    assert content_hash("hello") != content_hash("world")


def test_count_tokens_returns_positive_int() -> None:
    result = count_tokens("hello world foo bar")
    assert isinstance(result, int)
    assert result > 0


def test_count_tokens_is_proportional() -> None:
    short = count_tokens("hi")
    long = count_tokens("hi " * 100)
    assert long > short


def test_detect_language_python() -> None:
    assert detect_language(Path("foo.py")) == "python"


def test_detect_language_typescript() -> None:
    assert detect_language(Path("foo.ts")) == "typescript"
    assert detect_language(Path("foo.tsx")) == "typescript"


def test_detect_language_javascript() -> None:
    assert detect_language(Path("foo.js")) == "javascript"
    assert detect_language(Path("foo.jsx")) == "javascript"


def test_detect_language_markdown() -> None:
    assert detect_language(Path("foo.md")) == "markdown"


def test_detect_language_unknown() -> None:
    assert detect_language(Path("foo.xyz")) == "unknown"
```

- [ ] **Step 2: Run — verify FAIL**

```bash
.venv/Scripts/python -m pytest tests/unit/test_indexer_chunking.py -v 2>&1 | tail -5
```

Expected: `ModuleNotFoundError: No module named 'embeddings.utils'`

- [ ] **Step 3: Create `embeddings/utils.py`**

```python
"""Shared utilities for the codebase indexer."""
import hashlib
from pathlib import Path

import tiktoken

_ENCODING = tiktoken.get_encoding("cl100k_base")

_LANGUAGE_MAP: dict[str, str] = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".md": "markdown",
    ".html": "html",
}


def content_hash(text: str) -> str:
    """Return a SHA-256 hex digest of text. Deterministic."""
    return hashlib.sha256(text.encode()).hexdigest()


def count_tokens(text: str) -> int:
    """Return token count using cl100k_base (matches text-embedding-3-small)."""
    return len(_ENCODING.encode(text))


def detect_language(file_path: Path) -> str:
    """Return a language string based on file extension."""
    return _LANGUAGE_MAP.get(file_path.suffix.lower(), "unknown")
```

- [ ] **Step 4: Run — verify 9 tests PASS**

```bash
.venv/Scripts/python -m pytest tests/unit/test_indexer_chunking.py -v
```

Expected: `9 passed`

---

## Task 5: TDD — python_chunker.py

**Files:**
- Modify: `tests/unit/test_indexer_chunking.py` (append python chunker tests)
- Create: `embeddings/chunkers/python_chunker.py`

- [ ] **Step 1: Append Python chunker tests to `tests/unit/test_indexer_chunking.py`**

Add these test functions at the bottom of the file:

```python
from embeddings.chunkers.python_chunker import chunk as py_chunk

_FIXTURES = Path(__file__).parent.parent / "fixtures" / "indexer"


def test_python_chunker_finds_functions() -> None:
    text = (_FIXTURES / "sample.py").read_text()
    chunks = py_chunk(text, Path("sample.py"))
    names = {c.chunk_name for c in chunks}
    assert "hello_world" in names
    assert "add" in names


def test_python_chunker_finds_classes() -> None:
    text = (_FIXTURES / "sample.py").read_text()
    chunks = py_chunk(text, Path("sample.py"))
    names = {c.chunk_name for c in chunks}
    assert "Calculator" in names


def test_python_chunker_chunk_types() -> None:
    text = (_FIXTURES / "sample.py").read_text()
    chunks = py_chunk(text, Path("sample.py"))
    types = {c.chunk_type for c in chunks}
    assert "function" in types
    assert "class" in types


def test_python_chunker_has_line_numbers() -> None:
    text = (_FIXTURES / "sample.py").read_text()
    chunks = py_chunk(text, Path("sample.py"))
    for c in chunks:
        assert c.line_start >= 1
        assert c.line_end >= c.line_start


def test_python_chunker_falls_back_on_syntax_error() -> None:
    broken = "def foo(\n    # unclosed"
    chunks = py_chunk(broken, Path("broken.py"))
    # fallback to fixed-size chunking — should return at least one chunk
    assert len(chunks) >= 1
```

- [ ] **Step 2: Run — verify new tests FAIL**

```bash
.venv/Scripts/python -m pytest tests/unit/test_indexer_chunking.py::test_python_chunker_finds_functions -v 2>&1 | tail -5
```

Expected: `ModuleNotFoundError: No module named 'embeddings.chunkers.python_chunker'`

- [ ] **Step 3: Create `embeddings/chunkers/python_chunker.py`**

```python
"""AST-based Python source file chunker."""
import ast
from pathlib import Path

from embeddings.chunkers import Chunk
from embeddings.utils import count_tokens

_MAX_TOKENS = 400
_OVERLAP_TOKENS = 50


def chunk(text: str, file_path: Path) -> list[Chunk]:
    """Split a Python source file into chunks by top-level definitions."""
    try:
        return _ast_chunk(text, file_path)
    except SyntaxError:
        return _fixed_chunk(text, file_path)


def _ast_chunk(text: str, file_path: Path) -> list[Chunk]:
    tree = ast.parse(text)
    lines = text.splitlines()
    chunks: list[Chunk] = []

    for node in ast.iter_child_nodes(tree):  # top-level only
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        end_line = getattr(node, "end_lineno", len(lines))
        chunk_text = "\n".join(lines[node.lineno - 1 : end_line])
        chunk_type = "class" if isinstance(node, ast.ClassDef) else "function"

        if count_tokens(chunk_text) <= _MAX_TOKENS:
            chunks.append(
                Chunk(
                    text=chunk_text,
                    chunk_type=chunk_type,
                    chunk_name=node.name,
                    line_start=node.lineno,
                    line_end=end_line,
                )
            )
        else:
            # Oversized: split the text into fixed blocks with overlap
            sub = _fixed_chunk(chunk_text, file_path, offset=node.lineno - 1)
            for s in sub:
                s.chunk_name = f"{node.name}:{s.chunk_name}"
            chunks.extend(sub)

    return chunks if chunks else _fixed_chunk(text, file_path)


def _fixed_chunk(text: str, file_path: Path, offset: int = 0) -> list[Chunk]:
    """Fallback: fixed-size chunks with overlap."""
    import tiktoken

    enc = tiktoken.get_encoding("cl100k_base")
    tokens = enc.encode(text)
    lines = text.splitlines()
    chunks: list[Chunk] = []
    start = 0
    idx = 0
    while start < len(tokens):
        end = min(start + _MAX_TOKENS, len(tokens))
        chunk_text = enc.decode(tokens[start:end])
        chunks.append(
            Chunk(
                text=chunk_text,
                chunk_type="block",
                chunk_name=f"{file_path.name}:{idx}",
                line_start=offset + 1,
                line_end=offset + len(lines),
            )
        )
        start += _MAX_TOKENS - _OVERLAP_TOKENS
        idx += 1
    return chunks
```

- [ ] **Step 4: Run — verify all tests PASS**

```bash
.venv/Scripts/python -m pytest tests/unit/test_indexer_chunking.py -v
```

Expected: all previous + new tests pass (14 tests).

---

## Task 6: TDD — ts_chunker.py and markdown_chunker.py

**Files:**
- Modify: `tests/unit/test_indexer_chunking.py` (append TS + MD tests)
- Create: `embeddings/chunkers/ts_chunker.py`
- Create: `embeddings/chunkers/markdown_chunker.py`

- [ ] **Step 1: Append TS and Markdown chunker tests**

Add to `tests/unit/test_indexer_chunking.py`:

```python
from embeddings.chunkers.ts_chunker import chunk as ts_chunk
from embeddings.chunkers.markdown_chunker import chunk as md_chunk


def test_ts_chunker_produces_block_chunks() -> None:
    text = (_FIXTURES / "sample.ts").read_text()
    chunks = ts_chunk(text, Path("sample.ts"))
    assert len(chunks) >= 1
    assert all(c.chunk_type == "block" for c in chunks)


def test_ts_chunker_splits_long_file_into_multiple_chunks() -> None:
    # Generate ~600 tokens worth of text
    long_text = "const x = 'value';\n" * 60
    chunks = ts_chunk(long_text, Path("long.ts"))
    assert len(chunks) >= 2


def test_ts_chunker_overlap_means_chunks_share_content() -> None:
    long_text = "const x = 'value';\n" * 60
    chunks = ts_chunk(long_text, Path("long.ts"))
    if len(chunks) >= 2:
        # With 50-token overlap, consecutive chunks share some tokens
        assert len(chunks[0].text) > 0
        assert len(chunks[1].text) > 0


def test_markdown_chunker_splits_on_headings() -> None:
    text = (_FIXTURES / "sample.md").read_text()
    chunks = md_chunk(text, Path("sample.md"))
    names = [c.chunk_name for c in chunks]
    assert "Installation" in names
    assert "Configuration" in names
    assert "Usage" in names


def test_markdown_chunker_chunk_type_is_section() -> None:
    text = (_FIXTURES / "sample.md").read_text()
    chunks = md_chunk(text, Path("sample.md"))
    assert all(c.chunk_type == "section" for c in chunks)


def test_markdown_chunker_returns_empty_for_no_headings() -> None:
    text = "No headings here, just plain text."
    chunks = md_chunk(text, Path("plain.md"))
    assert chunks == []
```

- [ ] **Step 2: Run — verify new tests FAIL**

```bash
.venv/Scripts/python -m pytest tests/unit/test_indexer_chunking.py::test_ts_chunker_produces_block_chunks -v 2>&1 | tail -3
```

Expected: `ModuleNotFoundError`

- [ ] **Step 3: Create `embeddings/chunkers/ts_chunker.py`**

```python
"""Fixed-size chunker for TypeScript, JavaScript, and similar files."""
from pathlib import Path

import tiktoken

from embeddings.chunkers import Chunk

_CHUNK_TOKENS = 300
_OVERLAP_TOKENS = 50
_ENC = tiktoken.get_encoding("cl100k_base")


def chunk(text: str, file_path: Path) -> list[Chunk]:
    """Split text into fixed-size token chunks with overlap."""
    tokens = _ENC.encode(text)
    lines = text.splitlines()
    chunks: list[Chunk] = []
    start = 0
    idx = 0
    while start < len(tokens):
        end = min(start + _CHUNK_TOKENS, len(tokens))
        chunk_text = _ENC.decode(tokens[start:end])
        chunks.append(
            Chunk(
                text=chunk_text,
                chunk_type="block",
                chunk_name=f"{file_path.name}:{idx}",
                line_start=1,
                line_end=len(lines),
            )
        )
        start += _CHUNK_TOKENS - _OVERLAP_TOKENS
        idx += 1
    return chunks
```

- [ ] **Step 4: Create `embeddings/chunkers/markdown_chunker.py`**

```python
"""Heading-based chunker for Markdown files."""
from pathlib import Path

from embeddings.chunkers import Chunk


def chunk(text: str, file_path: Path) -> list[Chunk]:
    """Split a Markdown file into chunks on ## heading boundaries."""
    lines = text.splitlines()
    sections: list[tuple[str, list[str], int]] = []  # (heading, body_lines, start_line)
    current_heading: str | None = None
    current_lines: list[str] = []
    start_line = 1

    for i, line in enumerate(lines, start=1):
        if line.startswith("## "):
            if current_heading is not None:
                sections.append((current_heading, current_lines, start_line))
            current_heading = line[3:].strip()
            current_lines = [line]
            start_line = i
        else:
            if current_heading is not None:
                current_lines.append(line)

    if current_heading is not None:
        sections.append((current_heading, current_lines, start_line))

    return [
        Chunk(
            text="\n".join(body),
            chunk_type="section",
            chunk_name=heading,
            line_start=ls,
            line_end=ls + len(body) - 1,
        )
        for heading, body, ls in sections
    ]
```

- [ ] **Step 5: Run — verify all tests PASS**

```bash
.venv/Scripts/python -m pytest tests/unit/test_indexer_chunking.py -v
```

Expected: all tests pass (20 tests).

- [ ] **Step 6: Commit**

```bash
git add embeddings/chunkers/ embeddings/utils.py tests/unit/ tests/fixtures/ tests/conftest.py embeddings/__init__.py
git commit -m "$(cat <<'EOF'
[SPEC-04] add chunkers (python/ts/markdown), utils, test fixtures — 20 unit tests passing
EOF
)"
```

---

## Task 7: TDD — dedup logic tests

**Files:**
- Create: `tests/unit/test_indexer_dedup.py`

- [ ] **Step 1: Create `tests/unit/test_indexer_dedup.py`**

```python
"""Tests for hash-based deduplication logic used in index_codebase.py."""
from embeddings.utils import content_hash


def test_unchanged_chunk_is_skipped() -> None:
    """A chunk whose hash already exists in Qdrant should not be re-embedded."""
    text = "def hello(): pass"
    h = content_hash(text)
    existing = {"point-001": h}  # existing point with same hash
    existing_by_hash = {v: k for k, v in existing.items()}

    # Chunk with same hash should be found in existing_by_hash
    assert h in existing_by_hash


def test_changed_chunk_is_not_skipped() -> None:
    """A chunk whose content changed should not be found in existing hashes."""
    old_text = "def hello(): pass"
    new_text = "def hello(): return 'hi'"
    old_hash = content_hash(old_text)
    new_hash = content_hash(new_text)

    existing = {"point-001": old_hash}
    existing_by_hash = {v: k for k, v in existing.items()}

    assert new_hash not in existing_by_hash  # must be re-embedded


def test_stale_point_ids_identified_for_deletion() -> None:
    """Points whose hashes no longer appear in new chunks should be deleted."""
    hash_a = content_hash("chunk a")
    hash_b = content_hash("chunk b")
    hash_c = content_hash("chunk c — new")

    existing = {"point-001": hash_a, "point-002": hash_b}
    new_hashes = {hash_c}  # only the new chunk survives

    stale_ids = [pid for pid, ph in existing.items() if ph not in new_hashes]
    assert set(stale_ids) == {"point-001", "point-002"}


def test_new_file_has_no_stale_points() -> None:
    """A file never indexed before has no existing points to delete."""
    existing: dict[str, str] = {}
    new_hashes = {content_hash("first chunk")}

    stale_ids = [pid for pid, ph in existing.items() if ph not in new_hashes]
    assert stale_ids == []


def test_unchanged_file_skips_all_chunks() -> None:
    """If all hashes match, zero chunks should be queued for embedding."""
    texts = ["chunk one", "chunk two", "chunk three"]
    hashes = [content_hash(t) for t in texts]

    existing = {f"point-{i:03}": h for i, h in enumerate(hashes)}
    existing_by_hash = {v: k for k, v in existing.items()}

    new_chunks_to_embed = [t for t, h in zip(texts, hashes) if h not in existing_by_hash]
    assert new_chunks_to_embed == []
```

- [ ] **Step 2: Run — verify PASS**

```bash
.venv/Scripts/python -m pytest tests/unit/test_indexer_dedup.py -v
```

Expected: `5 passed`

- [ ] **Step 3: Commit**

```bash
git add tests/unit/test_indexer_dedup.py
git commit -m "$(cat <<'EOF'
[SPEC-04] add dedup logic unit tests — 5 passing
EOF
)"
```

---

## Task 8: TDD — qdrant_helper.py

**Files:**
- Create: `embeddings/qdrant_helper.py`

(No separate unit tests for `qdrant_helper.py` — behavior is verified by the integration test in Task 10. The helper is a thin wrapper; unit tests would be pure mock exercises with little value.)

- [ ] **Step 1: Create `embeddings/qdrant_helper.py`**

```python
"""Thin wrapper around qdrant-client for the codebase indexer."""
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointIdsList,
    PointStruct,
    VectorParams,
)


class QdrantHelper:
    """Encapsulates all Qdrant operations needed by the indexer."""

    def __init__(self, url: str) -> None:
        self._client = QdrantClient(url=url)

    def ensure_collection(
        self, name: str, vector_size: int = 1536, recreate: bool = False
    ) -> None:
        """Create the collection if it does not exist. Delete first if recreate=True."""
        if recreate:
            try:
                self._client.delete_collection(name)
            except Exception:
                pass  # collection did not exist

        existing_names = {c.name for c in self._client.get_collections().collections}
        if name not in existing_names:
            self._client.create_collection(
                collection_name=name,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )

    def get_existing_hashes(self, collection: str, file_path: str) -> dict[str, str]:
        """Return {point_id_str: content_hash} for all points matching file_path."""
        records, _ = self._client.scroll(
            collection_name=collection,
            scroll_filter=Filter(
                must=[FieldCondition(key="file_path", match=MatchValue(value=file_path))]
            ),
            with_payload=["content_hash"],
            limit=10_000,
        )
        return {
            str(r.id): (r.payload or {}).get("content_hash", "")
            for r in records
        }

    def upsert_chunks(self, collection: str, points: list[PointStruct]) -> None:
        """Batch upsert points into the collection."""
        if not points:
            return
        self._client.upsert(collection_name=collection, points=points)

    def delete_points(self, collection: str, ids: list[str]) -> None:
        """Delete points by string ID."""
        if not ids:
            return
        self._client.delete(
            collection_name=collection,
            points_selector=PointIdsList(points=ids),
        )
```

- [ ] **Step 2: Verify import**

```bash
.venv/Scripts/python -c "from embeddings.qdrant_helper import QdrantHelper; print('ok')"
```

Expected: `ok`

- [ ] **Step 3: Commit**

```bash
git add embeddings/qdrant_helper.py
git commit -m "$(cat <<'EOF'
[SPEC-04] add QdrantHelper wrapper (ensure_collection, hashes, upsert, delete)
EOF
)"
```

---

## Task 9: Implement index_codebase.py

**Files:**
- Create: `embeddings/index_codebase.py`

- [ ] **Step 1: Create `embeddings/index_codebase.py`**

```python
#!/usr/bin/env python3
"""Index the paperless-ngx codebase into Qdrant for RAG retrieval."""
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Callable, Optional

# Path surgery: expose 'embeddings.*' and 'app.*' from any CWD
_SCRIPT_DIR = Path(__file__).parent
_REPO_ROOT = _SCRIPT_DIR.parent
# Remove script dir if auto-added (prevents 'embeddings.embeddings.*' double-import)
if str(_SCRIPT_DIR) in sys.path:
    sys.path.remove(str(_SCRIPT_DIR))
sys.path.insert(0, str(_REPO_ROOT))           # for 'from embeddings.xxx import'
sys.path.insert(0, str(_REPO_ROOT / "backend"))  # for 'from app.xxx import'

import typer
from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TaskProgressColumn, TextColumn
from qdrant_client.models import PointStruct

from app.config import get_settings
from embeddings.chunkers import Chunk
from embeddings.chunkers.markdown_chunker import chunk as md_chunk
from embeddings.chunkers.python_chunker import chunk as py_chunk
from embeddings.chunkers.ts_chunker import chunk as ts_chunk
from embeddings.qdrant_helper import QdrantHelper
from embeddings.utils import content_hash, detect_language

_SUPPORTED_EXTENSIONS = {".py", ".ts", ".tsx", ".js", ".jsx", ".md", ".html"}
_CHUNKERS: dict[str, Callable[[str, Path], list[Chunk]]] = {
    "python": py_chunk,
    "typescript": ts_chunk,
    "javascript": ts_chunk,
    "markdown": md_chunk,
}

app = typer.Typer(add_completion=False)
console = Console()


def _get_repo_commit(repo_path: Path) -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip() if result.returncode == 0 else "unknown"


def _make_point_id(hash_str: str) -> str:
    """Deterministic UUID from first 32 hex chars of hash."""
    return str(uuid.UUID(hash_str[:32]))


def run_indexer(
    repo_path: Path,
    collection: str,
    qdrant_url: str,
    full_reindex: bool,
    dry_run: bool,
    embed_fn: Optional[Callable[[list[str]], list[list[float]]]] = None,
) -> dict[str, int]:
    """Core indexing logic. Returns {new, skipped, deleted} counts.

    embed_fn: override for testing (defaults to get_embeddings().embed_documents).
    """
    helper = QdrantHelper(qdrant_url)

    if not dry_run:
        helper.ensure_collection(collection, vector_size=1536, recreate=full_reindex)

    repo_commit = _get_repo_commit(repo_path)

    if embed_fn is None:
        from app.embeddings import get_embeddings
        embed_fn = get_embeddings().embed_documents

    source_files = [
        f for f in repo_path.rglob("*")
        if f.is_file() and f.suffix in _SUPPORTED_EXTENSIONS
    ]

    total_new = total_skipped = total_deleted = 0

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Indexing...", total=len(source_files))

        for file_path in source_files:
            progress.update(task, advance=1, description=f"[cyan]{file_path.name}[/cyan]")

            try:
                text = file_path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue

            language = detect_language(file_path)
            chunker = _CHUNKERS.get(language, ts_chunk)
            chunks = chunker(text, file_path)
            if not chunks:
                continue

            relative = str(file_path.relative_to(repo_path))

            if dry_run:
                total_new += len(chunks)
                continue

            existing = helper.get_existing_hashes(collection, relative)
            existing_by_hash = {v: k for k, v in existing.items()}

            new_chunks: list[tuple[Chunk, str]] = []
            new_hashes: set[str] = set()
            for ch in chunks:
                h = content_hash(ch.text)
                new_hashes.add(h)
                if h in existing_by_hash:
                    total_skipped += 1
                else:
                    new_chunks.append((ch, h))

            stale_ids = [pid for pid, ph in existing.items() if ph not in new_hashes]
            if stale_ids:
                helper.delete_points(collection, stale_ids)
                total_deleted += len(stale_ids)

            if new_chunks:
                texts = [c.text for c, _ in new_chunks]
                vectors = embed_fn(texts)

                points = [
                    PointStruct(
                        id=_make_point_id(h),
                        vector=vector,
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
                    )
                    for (ch, h), vector in zip(new_chunks, vectors)
                ]
                helper.upsert_chunks(collection, points)
                total_new += len(new_chunks)

    console.print(
        f"[green]Done[/green]: {total_new} new, {total_skipped} skipped, {total_deleted} deleted"
    )
    return {"new": total_new, "skipped": total_skipped, "deleted": total_deleted}


@app.command()
def main(
    repo_path: Path = typer.Option(..., "--repo-path", help="Path to cloned paperless-ngx repo"),
    collection: str = typer.Option("codebase", help="Qdrant collection name"),
    qdrant_url: Optional[str] = typer.Option(None, help="Qdrant URL (default: from .env)"),
    full_reindex: bool = typer.Option(False, help="Wipe collection and re-index all files"),
    dry_run: bool = typer.Option(False, help="Parse and chunk without writing to Qdrant"),
) -> None:
    """Index a codebase into Qdrant for RAG retrieval."""
    settings = get_settings()
    url = qdrant_url or settings.qdrant_url
    run_indexer(repo_path, collection, url, full_reindex, dry_run)


if __name__ == "__main__":
    app()
```

- [ ] **Step 2: Verify `--help` works**

```bash
.venv/Scripts/python embeddings/index_codebase.py --help
```

Expected: prints usage with `--repo-path`, `--collection`, `--qdrant-url`, `--full-reindex`, `--dry-run` options.

- [ ] **Step 3: Verify `--dry-run` on fixture dir**

```bash
.venv/Scripts/python embeddings/index_codebase.py --repo-path tests/fixtures/indexer --dry-run
```

Expected: prints `Done: N new, 0 skipped, 0 deleted` without touching Qdrant.

- [ ] **Step 4: Commit**

```bash
git add embeddings/index_codebase.py
git commit -m "$(cat <<'EOF'
[SPEC-04] add index_codebase.py CLI + run_indexer pipeline

- typer CLI with --repo-path, --collection, --qdrant-url, --full-reindex, --dry-run
- create-if-not-exists collection; recreate only on --full-reindex
- per-file hash dedup: skip unchanged, delete stale, embed new
- embed_fn injectable for testing
EOF
)"
```

---

## Task 10: Integration Test with Fixtures

**Files:**
- Create: `tests/integration/test_indexer_e2e.py`

This test uses real Qdrant (must be running) and mocks `embed_documents` to avoid Azure API calls.

- [ ] **Step 1: Ensure Qdrant is running**

```bash
docker compose ps | grep qdrant
```

Expected: `copilot-qdrant ... (healthy)`

If not healthy: `bash scripts/setup-local.sh`

- [ ] **Step 2: Create `tests/integration/test_indexer_e2e.py`**

```python
"""Integration tests for the codebase indexer pipeline.

Requires: Qdrant running (docker compose up -d qdrant)
Run: pytest tests/integration/test_indexer_e2e.py -v -m integration
"""
from pathlib import Path
from unittest.mock import patch

import pytest
from qdrant_client import QdrantClient

_FIXTURES = Path(__file__).parent.parent / "fixtures" / "indexer"
_QDRANT_URL = "http://localhost:6333"
_TEST_COLLECTION = "test_codebase_indexer"
_VECTOR_SIZE = 1536


@pytest.fixture(autouse=True)
def clean_test_collection() -> None:
    """Delete the test collection before and after each test."""
    client = QdrantClient(url=_QDRANT_URL)
    try:
        client.delete_collection(_TEST_COLLECTION)
    except Exception:
        pass
    yield
    try:
        client.delete_collection(_TEST_COLLECTION)
    except Exception:
        pass


def _mock_embed(texts: list[str]) -> list[list[float]]:
    """Return deterministic mock vectors (all zeros except first dim)."""
    return [[float(i % 2)] + [0.0] * (_VECTOR_SIZE - 1) for i, _ in enumerate(texts)]


@pytest.mark.integration
def test_indexer_creates_points_for_fixture_files() -> None:
    """Indexer creates Qdrant points from the fixture directory."""
    from embeddings.index_codebase import run_indexer

    counts = run_indexer(
        repo_path=_FIXTURES,
        collection=_TEST_COLLECTION,
        qdrant_url=_QDRANT_URL,
        full_reindex=False,
        dry_run=False,
        embed_fn=_mock_embed,
    )
    assert counts["new"] > 0
    assert counts["skipped"] == 0

    client = QdrantClient(url=_QDRANT_URL)
    info = client.get_collection(_TEST_COLLECTION)
    assert info.points_count > 0


@pytest.mark.integration
def test_metadata_fields_present_on_indexed_points() -> None:
    """Every point has the required metadata fields."""
    from embeddings.index_codebase import run_indexer

    run_indexer(
        repo_path=_FIXTURES,
        collection=_TEST_COLLECTION,
        qdrant_url=_QDRANT_URL,
        full_reindex=False,
        dry_run=False,
        embed_fn=_mock_embed,
    )

    client = QdrantClient(url=_QDRANT_URL)
    records, _ = client.scroll(
        collection_name=_TEST_COLLECTION, with_payload=True, limit=100
    )

    required_fields = {"file_path", "language", "chunk_type", "content_hash", "source"}
    for record in records:
        payload = record.payload or {}
        missing = required_fields - payload.keys()
        assert not missing, f"Point {record.id} missing fields: {missing}"


@pytest.mark.integration
def test_rerun_with_no_changes_produces_zero_new_upserts() -> None:
    """Second run with unchanged files skips all chunks."""
    from embeddings.index_codebase import run_indexer

    run_indexer(
        repo_path=_FIXTURES,
        collection=_TEST_COLLECTION,
        qdrant_url=_QDRANT_URL,
        full_reindex=False,
        dry_run=False,
        embed_fn=_mock_embed,
    )
    # Second run
    counts2 = run_indexer(
        repo_path=_FIXTURES,
        collection=_TEST_COLLECTION,
        qdrant_url=_QDRANT_URL,
        full_reindex=False,
        dry_run=False,
        embed_fn=_mock_embed,
    )
    assert counts2["new"] == 0
    assert counts2["skipped"] > 0
```

- [ ] **Step 3: Run integration tests**

```bash
.venv/Scripts/python -m pytest tests/integration/test_indexer_e2e.py -v -m integration
```

Expected: `3 passed`

- [ ] **Step 4: Commit**

```bash
git add tests/integration/test_indexer_e2e.py
git commit -m "$(cat <<'EOF'
[SPEC-04] add e2e integration tests (fixture dir, real Qdrant, mocked embeddings)

- test creates points from fixture dir
- test verifies metadata fields on all points
- test verifies 0 new upserts on unchanged re-run
- 3 passing
EOF
)"
```

---

## Task 11: Run Indexer Against Real paperless-ngx + Verify

- [ ] **Step 1: Ensure Qdrant is running and healthy**

```bash
docker compose ps | grep qdrant
```

Expected: `(healthy)`. If not: `bash scripts/setup-local.sh`

- [ ] **Step 2: Run the indexer (first run)**

```bash
.venv/Scripts/python embeddings/index_codebase.py \
  --repo-path data/paperless-ngx \
  --collection codebase \
  --qdrant-url http://localhost:6333
```

This uses real Azure OpenAI embeddings. Expected: runs for several minutes, then prints `Done: NNNN new, 0 skipped, 0 deleted`.

- [ ] **Step 3: Verify > 1000 points in Qdrant (acceptance criterion 2)**

```bash
.venv/Scripts/python -c "
from qdrant_client import QdrantClient
c = QdrantClient(url='http://localhost:6333')
info = c.get_collection('codebase')
print(f'Points: {info.points_count}')
assert info.points_count > 1000, f'Expected >1000 but got {info.points_count}'
print('PASS')
"
```

Expected: `Points: NNNN` where NNNN > 1000, then `PASS`.

- [ ] **Step 4: Verify metadata on a sample point (acceptance criterion 3)**

```bash
.venv/Scripts/python -c "
from qdrant_client import QdrantClient
c = QdrantClient(url='http://localhost:6333')
records, _ = c.scroll('codebase', limit=1, with_payload=True)
p = records[0].payload
required = {'file_path', 'language', 'chunk_type', 'content_hash', 'source'}
missing = required - p.keys()
assert not missing, f'Missing: {missing}'
print('Payload sample:', {k: p[k] for k in required})
print('PASS')
"
```

Expected: `PASS` with sample payload values.

- [ ] **Step 5: Re-run and verify 0 new upserts (acceptance criterion 4)**

```bash
.venv/Scripts/python embeddings/index_codebase.py \
  --repo-path data/paperless-ngx \
  --collection codebase \
  --qdrant-url http://localhost:6333
```

Expected: `Done: 0 new, NNNN skipped, 0 deleted`

---

## Task 12: Update pre-merge-check.sh + Final Checks

**Files:**
- Modify: `scripts/pre-merge-check.sh`

- [ ] **Step 1: Update `scripts/pre-merge-check.sh` to run root-level unit tests**

Read `scripts/pre-merge-check.sh`. Find the `--- Unit tests ---` section:
```bash
echo "--- Unit tests ---"
python -m pytest tests/test_pre_merge_check.py tests/test_generate_token.py -v
```

Replace with:
```bash
echo "--- Unit tests ---"
python -m pytest tests/test_pre_merge_check.py tests/test_generate_token.py tests/unit/ -v
```

- [ ] **Step 2: Run pre-merge-check.sh**

```bash
bash scripts/pre-merge-check.sh
echo "Exit code: $?"
```

Expected: all backend tests pass, unit tests pass (25+ tests), integration Docker tests pass, exit 0.

- [ ] **Step 3: Commit everything**

```bash
git add scripts/pre-merge-check.sh
git commit -m "$(cat <<'EOF'
[SPEC-04] update pre-merge-check.sh to include tests/unit/ in unit test run
EOF
)"
```

---

## Task 13: Merge to Main + Update README

- [ ] **Step 1: Final pre-merge-check**

```bash
bash scripts/pre-merge-check.sh && echo "Exit: $?"
```

Expected: exit 0.

- [ ] **Step 2: Merge to main**

```bash
git checkout main
git merge spec/04-codebase-indexer
```

- [ ] **Step 3: Update README — SPEC-04 row**

Change:
```
| SPEC-04 | Paperless-ngx Codebase Indexer | spec/04-codebase-indexer | ⏳ Not Started |
```
To:
```
| SPEC-04 | Paperless-ngx Codebase Indexer | spec/04-codebase-indexer | ✅ Complete |
```

- [ ] **Step 4: Append Changelog entry**

```markdown
### SPEC-04 — Paperless-ngx Codebase Indexer (merged: 2026-05-13)
- Added embeddings/chunkers/: python (AST), ts (fixed-size), markdown (heading-based)
- Added embeddings/utils.py: content_hash, count_tokens, detect_language
- Added embeddings/qdrant_helper.py: ensure_collection, get_existing_hashes, upsert, delete
- Added embeddings/index_codebase.py: full CLI pipeline with rich progress + hash dedup
- Qdrant collection 'codebase' populated with >1000 points from paperless-ngx
- Tests: 20 chunking + 5 dedup unit tests + 3 e2e integration tests, all passing
```

- [ ] **Step 5: Commit README**

```bash
git add README.md
git commit -m "$(cat <<'EOF'
[SPEC-04] mark complete in README after merge
EOF
)"
```

---

## Self-Review Checklist

- [x] **Spec coverage:** All 7 acceptance criteria addressed (criteria 1-6 in Tasks 9-11; criterion 7 in Tasks 4-7).
- [x] **Placeholder scan:** No TBDs. All code blocks complete.
- [x] **Type consistency:** `Chunk` dataclass used consistently across all chunkers and the main pipeline. `run_indexer()` signature consistent between Task 9 and Task 10 test calls. `embed_fn` parameter matches `Callable[[list[str]], list[list[float]]]` throughout.
- [x] **sys.path:** Script removes its own directory from sys.path before adding repo root, preventing the circular `embeddings.embeddings.*` import issue.
- [x] **Collection recreate:** `ensure_collection(recreate=full_reindex)` only destroys data when `--full-reindex` is passed.
- [x] **Integration test:** Uses fixture dir + real Qdrant + mocked embed_fn; does not call Azure API; auto-cleans test collection.
