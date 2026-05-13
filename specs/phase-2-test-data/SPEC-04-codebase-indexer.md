# SPEC-04: Paperless-ngx Codebase Indexer

## Goal
Build a script that clones the paperless-ngx repository, parses and chunks its
source files, generates embeddings, and upserts them into Qdrant with rich
metadata. After this spec runs, the vector DB contains a searchable index of
the entire paperless-ngx codebase ready for RAG retrieval.

## Dependencies
- SPEC-01 (repo structure)
- SPEC-02 (Qdrant running locally)
- SPEC-03 (embeddings module)

## Scope
- Clone paperless-ngx into `data/paperless-ngx/` (gitignored)
- Parse `.py`, `.ts`, `.tsx`, `.js`, `.md`, `.html` files
- Chunk source files using a code-aware strategy (by function/class boundary for Python, fixed-size with overlap for others)
- Generate embeddings via `get_embeddings()` from SPEC-03
- Upsert chunks into Qdrant collection `codebase` with metadata
- Content hash check — skip chunks already indexed with the same hash
- CLI progress reporting via `rich`
- Incremental re-index: only process files changed since last run
- `embeddings/index_codebase.py` is the entry point

## Out of Scope
- Confluence or Jira indexing (SPEC-05, SPEC-06)
- Celery background job scheduling (SPEC-20)
- Webhook-triggered re-indexing (SPEC-20)
- Permission metadata tagging (SPEC-17)

## Acceptance Criteria
1. `python embeddings/index_codebase.py --repo-path data/paperless-ngx` completes without error
2. After running, Qdrant collection `codebase` contains > 1000 points
3. Each point has metadata fields: `file_path`, `language`, `chunk_type`, `content_hash`, `source`
4. Re-running the script with no file changes results in 0 new upserts (hash check works)
5. Modifying one file and re-running results in only that file's chunks being re-indexed
6. `python embeddings/index_codebase.py --help` prints usage information
7. Unit tests pass without a real Qdrant instance (mocked)

## Technical Design

### Chunking Strategy

**Python files** — use `ast` module to split by top-level function and class definitions.
Each function or class becomes one chunk. If a function exceeds 400 tokens, split further
by logical blocks (try/except, for loops) with 50-token overlap.

**TypeScript/JavaScript files** — fixed-size chunks of 300 tokens with 50-token overlap.
Use `tiktoken` for token counting.

**Markdown files** — split by heading (`##`) boundaries.

**Other files** — fixed 300-token chunks, 50-token overlap.

### Metadata Schema (per Qdrant point)
```json
{
  "file_path": "src/paperless/consumer.py",
  "relative_path": "src/paperless/consumer.py",
  "language": "python",
  "chunk_type": "function | class | block | section",
  "chunk_name": "DocumentConsumer.try_consume_file",
  "content_hash": "sha256-hex",
  "source": "paperless-ngx",
  "repo_commit": "abc123",
  "line_start": 42,
  "line_end": 89,
  "scope": "codebase:read"
}
```

The `scope` field is always `codebase:read` for codebase chunks. It is used
by SPEC-17 permission filtering.

### Qdrant Collection Setup
```python
from qdrant_client.models import Distance, VectorParams

client.recreate_collection(
    collection_name="codebase",
    vectors_config=VectorParams(size=1536, distance=Distance.COSINE),
)
```
Vector size 1536 matches `text-embedding-3-small`. If using `nomic-embed-text`
(768 dimensions), update this value accordingly.

### Hash-based deduplication
```python
import hashlib

def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()
```

Before upserting, query Qdrant for existing points with the same `file_path`.
Compare stored `content_hash` values to new ones. Only upsert changed or new chunks.
Delete stale chunks (file was modified, old chunks no longer valid).

### CLI interface
```
python embeddings/index_codebase.py [OPTIONS]

Options:
  --repo-path PATH    Path to cloned paperless-ngx repo [required]
  --collection TEXT   Qdrant collection name [default: codebase]
  --qdrant-url TEXT   Qdrant URL [default: from env]
  --full-reindex      Force re-index of all files, ignoring hash cache
  --dry-run           Parse and chunk without writing to Qdrant
```

## Test Plan

`tests/unit/test_indexer_chunking.py`:
- Assert Python AST chunker splits a sample `.py` file into expected chunks
- Assert Markdown chunker splits on `##` headings
- Assert fixed-size chunker respects token limit with overlap
- Assert `content_hash` is deterministic for the same input

`tests/unit/test_indexer_dedup.py`:
- Assert that chunks with matching hashes are skipped
- Assert that changed chunks trigger an upsert + delete of old chunk

`tests/integration/test_indexer_e2e.py` (requires Qdrant running):
- Clone a small subset of paperless-ngx (or use a fixture directory)
- Run indexer against it
- Assert collection has expected number of points
- Assert metadata fields are present on sampled points
- Run again — assert 0 new upserts

## Files Created / Modified
```
embeddings/
├── index_codebase.py          (new — CLI entry point)
├── chunkers/
│   ├── __init__.py
│   ├── python_chunker.py      (AST-based)
│   ├── ts_chunker.py          (fixed-size)
│   └── markdown_chunker.py    (heading-based)
├── qdrant_client.py           (new — Qdrant helper wrapper)
└── utils.py                   (new — content_hash, token_count)
tests/
├── unit/
│   ├── test_indexer_chunking.py
│   └── test_indexer_dedup.py
└── integration/
    └── test_indexer_e2e.py
.gitignore                     (updated — add data/)
```
