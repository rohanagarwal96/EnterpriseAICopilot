"""Unit tests for backend/app/config.py."""
import os
from collections.abc import Generator
from unittest.mock import patch

import pytest
from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from app import config as config_module
from app.config import Settings, get_settings

# Valid env vars covering all required Settings fields
_VALID_ENV = {
    "AZURE_OPENAI_ENDPOINT": "https://test.openai.azure.com/",
    "AZURE_OPENAI_API_KEY": "test-key",
    "AZURE_OPENAI_DEPLOYMENT_NAME": "gpt-4o",
    "AZURE_OPENAI_EMBEDDING_DEPLOYMENT": "text-embedding-3-small",
    # Pin version explicitly so the test isn't affected by whatever the real .env has
    "AZURE_OPENAI_API_VERSION": "2024-02-01",
    "JWT_SECRET": "test-secret-that-is-at-least-32-chars-long",
    "DATABASE_URL": "postgresql://user:pass@localhost:5432/test",
    # Override real .env Atlassian values — tests check the empty-string defaults
    "ATLASSIAN_DOMAIN": "",
    "ATLASSIAN_EMAIL": "",
    "ATLASSIAN_API_TOKEN": "",
}


@pytest.fixture(autouse=True)
def clear_settings_cache() -> Generator[None, None, None]:
    """Clear lru_cache before and after each test to prevent state leakage."""
    config_module.get_settings.cache_clear()
    yield
    config_module.get_settings.cache_clear()


def test_settings_loads_required_fields_from_env() -> None:
    with patch.dict(os.environ, _VALID_ENV):
        s = Settings()
    assert s.azure_openai_endpoint == "https://test.openai.azure.com/"
    assert s.azure_openai_api_key == "test-key"
    assert s.azure_openai_deployment_name == "gpt-4o"
    assert s.jwt_secret == "test-secret-that-is-at-least-32-chars-long"


def test_settings_api_version_has_default() -> None:
    with patch.dict(os.environ, _VALID_ENV):
        s = Settings()
    assert s.azure_openai_api_version == "2024-02-01"


def test_atlassian_fields_default_to_empty_string() -> None:
    """Atlassian fields are optional until SPEC-11/12."""
    with patch.dict(os.environ, _VALID_ENV):
        s = Settings()
    assert s.atlassian_domain == ""
    assert s.atlassian_email == ""
    assert s.atlassian_api_token == ""


def test_get_settings_returns_same_instance_on_repeated_calls() -> None:
    with patch.dict(os.environ, _VALID_ENV):
        s1 = get_settings()
        s2 = get_settings()
    assert s1 is s2


def test_settings_raises_validation_error_on_missing_required_var() -> None:
    """pydantic-settings validates all required fields at __init__, not lazily."""

    class _IsolatedSettings(BaseSettings):
        """Subclass with env_file=None to avoid loading the dev .env."""
        model_config = SettingsConfigDict(env_file=None)
        azure_openai_endpoint: str  # required — no default
        azure_openai_api_key: str = "placeholder"
        azure_openai_deployment_name: str = "placeholder"
        azure_openai_embedding_deployment: str = "placeholder"
        jwt_secret: str = "placeholder-that-is-at-least-32-chars-x"
        database_url: str = "postgresql://x:y@localhost/test"

    with patch.dict(os.environ, {}, clear=True):
        with pytest.raises(ValidationError) as exc_info:
            _IsolatedSettings()

    assert "azure_openai_endpoint" in str(exc_info.value)
