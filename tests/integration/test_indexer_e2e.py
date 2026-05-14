"""Integration tests for the codebase indexer pipeline.

Requires: Qdrant running (docker compose up -d qdrant)
Run: pytest tests/integration/test_indexer_e2e.py -v -m integration
"""
import os
from pathlib import Path
from unittest.mock import patch

import pytest
from qdrant_client import QdrantClient

_FIXTURES = Path(__file__).parent.parent / "fixtures" / "indexer"
_QDRANT_URL = os.environ.get("QDRANT_URL", "http://localhost:6333")
_TEST_COLLECTION = "test_codebase_indexer"
_VECTOR_SIZE = 1536


@pytest.fixture(autouse=True)
def clean_test_collection() -> None:
    """Delete the test collection before and after each test."""
    client = QdrantClient(url=_QDRANT_URL)
    try:
        client.delete_collection(_TEST_COLLECTION)
    except Exception:  # collection may not exist yet
        pass
    yield
    try:
        client.delete_collection(_TEST_COLLECTION)
    except Exception:  # collection may not exist yet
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

    required_fields = {"file_path", "language", "chunk_type", "content_hash", "source", "content"}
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
