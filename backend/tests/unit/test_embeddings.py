"""Unit tests for backend/app/embeddings.py."""
import os
from collections.abc import Generator
from unittest.mock import MagicMock, patch

import pytest
from langchain_openai import AzureOpenAIEmbeddings

from app import config as config_module
from app import embeddings as embeddings_module
from app.config import Settings


@pytest.fixture(autouse=True)
def clear_caches() -> Generator[None, None, None]:
    """Prevent lru_cache state from leaking between tests."""
    embeddings_module.get_embeddings.cache_clear()
    config_module.get_settings.cache_clear()
    yield
    embeddings_module.get_embeddings.cache_clear()
    config_module.get_settings.cache_clear()


@pytest.fixture
def mock_settings() -> Settings:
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
        return Settings()


def test_get_embeddings_passes_correct_params(mock_settings: Settings) -> None:
    with patch("app.embeddings.get_settings", return_value=mock_settings):
        with patch("app.embeddings.AzureOpenAIEmbeddings") as mock_cls:
            mock_cls.return_value = MagicMock(spec=AzureOpenAIEmbeddings)
            from app.embeddings import get_embeddings
            get_embeddings()
    mock_cls.assert_called_once_with(
        azure_endpoint="https://test.openai.azure.com/",
        azure_deployment="text-embedding-3-small",
        openai_api_version="2024-02-01",
        openai_api_key="test-key",
    )


def test_get_embeddings_returns_same_instance(mock_settings: Settings) -> None:
    mock_instance = MagicMock(spec=AzureOpenAIEmbeddings)
    with patch("app.embeddings.get_settings", return_value=mock_settings):
        with patch("app.embeddings.AzureOpenAIEmbeddings", return_value=mock_instance):
            from app.embeddings import get_embeddings
            e1 = get_embeddings()
            e2 = get_embeddings()
    assert e1 is e2
