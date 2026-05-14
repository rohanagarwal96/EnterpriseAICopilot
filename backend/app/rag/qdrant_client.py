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
    """Create the Qdrant collection if it does not already exist.

    Args:
        name: The name of the collection to ensure exists.
        vector_size: The dimensionality of vectors in the collection. Defaults to 1536.
    """
    client = get_qdrant()
    existing = [c.name for c in (await client.get_collections()).collections]
    if name not in existing:
        await client.create_collection(
            collection_name=name,
            vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
        )
