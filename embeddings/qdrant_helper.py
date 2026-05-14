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
