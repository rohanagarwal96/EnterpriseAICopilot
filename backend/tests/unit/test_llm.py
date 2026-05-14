"""Unit tests for backend/app/llm.py."""
import os
from collections.abc import Generator
from unittest.mock import MagicMock, patch

import pytest
from langchain_openai import AzureChatOpenAI

from app import config as config_module
from app import llm as llm_module
from app.config import Settings


@pytest.fixture(autouse=True)
def clear_caches() -> Generator[None, None, None]:
    """Prevent lru_cache state from leaking between tests."""
    llm_module.get_llm.cache_clear()
    config_module.get_settings.cache_clear()
    yield
    llm_module.get_llm.cache_clear()
    config_module.get_settings.cache_clear()


@pytest.fixture
def mock_settings() -> Settings:
    """A Settings instance built from known test values, not from .env."""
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


def test_get_llm_returns_azure_chat_openai_instance(mock_settings: Settings) -> None:
    with patch("app.llm.get_settings", return_value=mock_settings):
        with patch("app.llm.AzureChatOpenAI") as mock_cls:
            mock_cls.return_value = MagicMock(spec=AzureChatOpenAI)
            from app.llm import get_llm
            result = get_llm()
    assert mock_cls.called
    assert result is mock_cls.return_value


def test_get_llm_passes_correct_params_to_constructor(mock_settings: Settings) -> None:
    with patch("app.llm.get_settings", return_value=mock_settings):
        with patch("app.llm.AzureChatOpenAI") as mock_cls:
            mock_cls.return_value = MagicMock(spec=AzureChatOpenAI)
            from app.llm import get_llm
            get_llm()
    mock_cls.assert_called_once_with(
        azure_endpoint="https://test.openai.azure.com/",
        azure_deployment="gpt-4o",
        openai_api_version="2024-02-01",
        openai_api_key="test-key",
        streaming=False,
        temperature=0,
        max_retries=3,
    )


def test_get_llm_returns_same_instance_on_repeated_calls(mock_settings: Settings) -> None:
    with patch("app.llm.get_settings", return_value=mock_settings):
        with patch("app.llm.AzureChatOpenAI", return_value=MagicMock(spec=AzureChatOpenAI)):
            from app.llm import get_llm
            llm1 = get_llm()
            llm2 = get_llm()
    assert llm1 is llm2
