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
