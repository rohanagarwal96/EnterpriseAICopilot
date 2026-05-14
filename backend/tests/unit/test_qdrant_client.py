"""Tests for the AsyncQdrantClient singleton and ensure_collection helper."""
import os
from collections.abc import Generator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app import config as config_module


@pytest.fixture(autouse=True)
def clear_qdrant_cache() -> Generator[None, None, None]:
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


@pytest.fixture(autouse=True)
def clear_settings_cache() -> Generator[None, None, None]:
    """Clear the lru_cache on get_settings before and after each test."""
    config_module.get_settings.cache_clear()
    yield
    config_module.get_settings.cache_clear()


@pytest.fixture
def mock_env() -> Generator[None, None, None]:
    """Set up minimal environment variables for Settings."""
    env = {
        "AZURE_OPENAI_ENDPOINT": "https://test.openai.azure.com/",
        "AZURE_OPENAI_API_KEY": "test-key",
        "AZURE_OPENAI_DEPLOYMENT_NAME": "gpt-4o",
        "AZURE_OPENAI_EMBEDDING_DEPLOYMENT": "text-embedding-3-small",
        "AZURE_OPENAI_API_VERSION": "2024-02-01",
        "JWT_SECRET": "test-secret-that-is-at-least-32-chars-long",
        "DATABASE_URL": "postgresql://user:pass@localhost:5432/test",
        "ATLASSIAN_DOMAIN": "",
        "ATLASSIAN_EMAIL": "",
        "ATLASSIAN_API_TOKEN": "",
    }
    with patch.dict(os.environ, env):
        yield


def test_get_qdrant_constructs_client_with_settings_url(mock_env: None) -> None:
    """Test that get_qdrant constructs AsyncQdrantClient with qdrant_url from settings."""
    with patch("app.rag.qdrant_client.AsyncQdrantClient") as mock_cls:
        from app.rag.qdrant_client import get_qdrant

        client = get_qdrant()
    mock_cls.assert_called_once_with(url="http://localhost:6333")
    assert client is mock_cls.return_value


def test_get_qdrant_returns_same_instance_on_repeated_calls(mock_env: None) -> None:
    """Test that get_qdrant returns the same instance (lru_cache works)."""
    with patch("app.rag.qdrant_client.AsyncQdrantClient"):
        from app.rag.qdrant_client import get_qdrant

        a = get_qdrant()
        b = get_qdrant()
    assert a is b


@pytest.mark.asyncio
async def test_ensure_collection_creates_when_not_existing(mock_env: None) -> None:
    """Test that ensure_collection creates collection when it doesn't exist."""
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
async def test_ensure_collection_skips_creation_when_already_exists(mock_env: None) -> None:
    """Test that ensure_collection skips creation when collection already exists."""
    existing_col = MagicMock()
    existing_col.name = "my_collection"
    mock_client = AsyncMock()
    mock_client.get_collections.return_value = MagicMock(collections=[existing_col])
    with patch("app.rag.qdrant_client.get_qdrant", return_value=mock_client):
        from app.rag.qdrant_client import ensure_collection

        await ensure_collection("my_collection")
    mock_client.create_collection.assert_not_awaited()
