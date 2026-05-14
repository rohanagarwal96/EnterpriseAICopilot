# SPEC-03 Azure OpenAI Integration — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create `config.py`, `llm.py`, `embeddings.py`, and `callbacks.py` in `backend/app/` as the foundational Azure OpenAI wrapper that all subsequent specs import from.

**Architecture:** pydantic-settings `Settings` class loaded once via `@lru_cache`; LLM and embeddings singletons constructed from settings via `@lru_cache`; `TokenTrackingCallback` logs token usage via stdlib `logging` (structlog wired in SPEC-07); all modules strictly typed with full annotations.

**Tech Stack:** pydantic-settings v2, langchain-openai, langchain, langchain-core, pytest with `unittest.mock`

---

## File Map

| File | Action | Responsibility |
|---|---|---|
| `backend/app/config.py` | Create | pydantic-settings Settings class + get_settings() factory |
| `backend/app/llm.py` | Create | AzureChatOpenAI singleton factory |
| `backend/app/embeddings.py` | Create | AzureOpenAIEmbeddings singleton factory |
| `backend/app/callbacks.py` | Create | TokenTrackingCallback — logs token counts |
| `backend/requirements.txt` | Modify | Add langchain-openai, langchain, langchain-core |
| `backend/tests/conftest.py` | Create | Register 'integration' marker for backend suite |
| `backend/tests/unit/__init__.py` | Create | Package marker |
| `backend/tests/unit/test_config.py` | Create | 5 unit tests for Settings + get_settings() |
| `backend/tests/unit/test_llm.py` | Create | 3 unit tests for get_llm() |
| `backend/tests/unit/test_embeddings.py` | Create | 2 unit tests for get_embeddings() |
| `backend/tests/unit/test_callbacks.py` | Create | 2 unit tests for TokenTrackingCallback |
| `backend/tests/integration/__init__.py` | Create | Package marker |
| `backend/tests/integration/test_azure_openai.py` | Create | 2 real-API smoke tests |

---

## Task 1: Create Spec Branch

**Files:** none (git operations only)

- [ ] **Step 1: Ensure on main, clean state**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
git checkout main
git status
```

Expected: `On branch main`, nothing to commit.

- [ ] **Step 2: Create spec branch**

```bash
git checkout -b spec/03-azure-openai-integration
git branch
```

Expected: `* spec/03-azure-openai-integration`

---

## Task 2: Install Python Packages

**Files:**
- Modify: `backend/requirements.txt`

- [ ] **Step 1: Add langchain packages to `backend/requirements.txt`**

The file currently contains fastapi, uvicorn, pydantic, pydantic-settings and test tools. Add three lines after the existing content:

```
langchain-openai>=0.1.0
langchain>=0.2.0
langchain-core>=0.2.0
```

- [ ] **Step 2: Install into the root venv**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
.venv/Scripts/pip install langchain-openai langchain langchain-core --quiet
```

Expected: installs without error.

- [ ] **Step 3: Verify imports work**

```bash
.venv/Scripts/python -c "from langchain_openai import AzureChatOpenAI, AzureOpenAIEmbeddings; from langchain.callbacks.base import BaseCallbackHandler; from langchain_core.outputs import LLMResult; print('ok')"
```

Expected: `ok`

- [ ] **Step 4: Commit**

```bash
git add backend/requirements.txt
git commit -m "$(cat <<'EOF'
[SPEC-03] add langchain-openai, langchain, langchain-core to requirements

- langchain-openai: AzureChatOpenAI and AzureOpenAIEmbeddings
- langchain: BaseCallbackHandler
- langchain-core: LLMResult for typed callback annotations
EOF
)"
```

---

## Task 3: Setup Test Infrastructure

**Files:**
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/unit/__init__.py`
- Create: `backend/tests/integration/__init__.py`

- [ ] **Step 1: Create `backend/tests/conftest.py`**

```python
"""Backend test suite configuration."""
import pytest


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "integration: requires real Azure OpenAI credentials in .env",
    )
```

- [ ] **Step 2: Create `backend/tests/unit/__init__.py`**

Empty file (0 bytes).

- [ ] **Step 3: Create `backend/tests/integration/__init__.py`**

Empty file (0 bytes).

- [ ] **Step 4: Verify pytest discovers the new directories**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
.venv/Scripts/python -m pytest backend/tests/ --collect-only -q 2>&1 | head -10
```

Expected: no errors; shows `test_placeholder.py::test_placeholder`.

- [ ] **Step 5: Commit**

```bash
git add backend/tests/conftest.py backend/tests/unit/__init__.py backend/tests/integration/__init__.py
git commit -m "$(cat <<'EOF'
[SPEC-03] add backend test infrastructure: conftest, unit/, integration/ dirs

- conftest.py registers 'integration' marker for backend suite
- unit/ and integration/ subdirectories ready for tests
EOF
)"
```

---

## Task 4: TDD — config.py

**Files:**
- Create: `backend/tests/unit/test_config.py`
- Create: `backend/app/config.py`

- [ ] **Step 1: Create `backend/tests/unit/test_config.py`**

```python
"""Unit tests for backend/app/config.py."""
import os
from typing import Generator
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
    "JWT_SECRET": "test-secret-that-is-at-least-32-chars-long",
    "DATABASE_URL": "postgresql://user:pass@localhost:5432/test",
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
```

- [ ] **Step 2: Run tests — verify FAIL (config.py does not exist yet)**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
.venv/Scripts/python -m pytest backend/tests/unit/test_config.py -v 2>&1 | tail -10
```

Expected: `ERROR` or `ModuleNotFoundError: No module named 'app.config'`

- [ ] **Step 3: Create `backend/app/config.py`**

```python
"""Application settings loaded from environment variables and .env file."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration for the Enterprise AI Copilot backend.

    Required fields have no default; pydantic raises ValidationError at
    construction time if they are missing from the environment or .env file.
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # Azure OpenAI — required, no defaults
    azure_openai_endpoint: str
    azure_openai_api_key: str
    azure_openai_deployment_name: str
    azure_openai_api_version: str = "2024-02-01"
    azure_openai_embedding_deployment: str

    # JWT Auth
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    jwt_test_user_id: str = "dev-user-001"
    jwt_test_user_scopes: str = "codebase:read,confluence:read,jira:read"

    # Atlassian — defaulted to "" until SPEC-11/12 validates presence
    atlassian_domain: str = ""
    atlassian_email: str = ""
    atlassian_api_token: str = ""
    jira_project_key: str = "SCRUM"
    confluence_space_key: str = "SCRUM"

    # Infrastructure
    qdrant_url: str = "http://localhost:6333"
    redis_url: str = "redis://localhost:6379/0"
    database_url: str

    # MCP servers
    mcp_codebase_url: str = "http://mcp-codebase:8001"
    mcp_confluence_url: str = "http://mcp-confluence:8002"
    mcp_jira_url: str = "http://mcp-jira:8003"

    # Feature flags
    langsmith_tracing: bool = False
    langsmith_api_key: str = ""
    enable_query_cache: bool = True
    embedding_cache_ttl_seconds: int = 86400


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance. Evaluated once per process lifetime."""
    return Settings()
```

- [ ] **Step 4: Run tests — verify all 5 PASS**

```bash
.venv/Scripts/python -m pytest backend/tests/unit/test_config.py -v
```

Expected:
```
PASSED test_settings_loads_required_fields_from_env
PASSED test_settings_api_version_has_default
PASSED test_atlassian_fields_default_to_empty_string
PASSED test_get_settings_returns_same_instance_on_repeated_calls
PASSED test_settings_raises_validation_error_on_missing_required_var
5 passed
```

- [ ] **Step 5: Commit**

```bash
git add backend/app/config.py backend/tests/unit/test_config.py
git commit -m "$(cat <<'EOF'
[SPEC-03] add app/config.py with pydantic-settings Settings class

- Settings loads all env vars from .env and environment
- Required fields: azure_openai_*, jwt_secret, database_url
- Atlassian fields default to "" until SPEC-11/12
- get_settings() cached via @lru_cache
- 5 unit tests passing
EOF
)"
```

---

## Task 5: TDD — llm.py

**Files:**
- Create: `backend/tests/unit/test_llm.py`
- Create: `backend/app/llm.py`

- [ ] **Step 1: Create `backend/tests/unit/test_llm.py`**

```python
"""Unit tests for backend/app/llm.py."""
from typing import Generator
from unittest.mock import MagicMock, patch

import pytest
from langchain_openai import AzureChatOpenAI

from app import llm as llm_module
from app.config import Settings


@pytest.fixture(autouse=True)
def clear_llm_cache() -> Generator[None, None, None]:
    """Prevent lru_cache from leaking state between tests."""
    llm_module.get_llm.cache_clear()
    yield
    llm_module.get_llm.cache_clear()


@pytest.fixture
def mock_settings() -> Settings:
    """A Settings instance built from known values, not from .env."""
    import os
    from unittest.mock import patch as mock_patch
    env = {
        "AZURE_OPENAI_ENDPOINT": "https://test.openai.azure.com/",
        "AZURE_OPENAI_API_KEY": "test-key",
        "AZURE_OPENAI_DEPLOYMENT_NAME": "gpt-4o",
        "AZURE_OPENAI_EMBEDDING_DEPLOYMENT": "text-embedding-3-small",
        "JWT_SECRET": "test-secret-that-is-at-least-32-chars-long",
        "DATABASE_URL": "postgresql://user:pass@localhost:5432/test",
    }
    with mock_patch.dict(os.environ, env):
        return Settings()


def test_get_llm_returns_azure_chat_openai(mock_settings: Settings) -> None:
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
```

- [ ] **Step 2: Run tests — verify FAIL**

```bash
.venv/Scripts/python -m pytest backend/tests/unit/test_llm.py -v 2>&1 | tail -5
```

Expected: `ModuleNotFoundError: No module named 'app.llm'`

- [ ] **Step 3: Create `backend/app/llm.py`**

```python
"""AzureChatOpenAI singleton factory."""
from functools import lru_cache

from langchain_openai import AzureChatOpenAI

from app.config import get_settings


@lru_cache
def get_llm(streaming: bool = False) -> AzureChatOpenAI:
    """Return a cached AzureChatOpenAI instance.

    streaming=True and streaming=False are cached as separate singletons.
    max_retries=3 uses LangChain's built-in exponential backoff for 429 errors.
    """
    s = get_settings()
    return AzureChatOpenAI(
        azure_endpoint=s.azure_openai_endpoint,
        azure_deployment=s.azure_openai_deployment_name,
        openai_api_version=s.azure_openai_api_version,
        openai_api_key=s.azure_openai_api_key,
        streaming=streaming,
        temperature=0,
        max_retries=3,
    )
```

- [ ] **Step 4: Run tests — verify all 3 PASS**

```bash
.venv/Scripts/python -m pytest backend/tests/unit/test_llm.py -v
```

Expected: `3 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/app/llm.py backend/tests/unit/test_llm.py
git commit -m "$(cat <<'EOF'
[SPEC-03] add app/llm.py with AzureChatOpenAI singleton factory

- get_llm(streaming=False) cached via @lru_cache
- max_retries=3 delegates 429 backoff to LangChain
- 3 unit tests passing (constructor params, singleton identity)
EOF
)"
```

---

## Task 6: TDD — embeddings.py

**Files:**
- Create: `backend/tests/unit/test_embeddings.py`
- Create: `backend/app/embeddings.py`

- [ ] **Step 1: Create `backend/tests/unit/test_embeddings.py`**

```python
"""Unit tests for backend/app/embeddings.py."""
from typing import Generator
from unittest.mock import MagicMock, patch
import os

import pytest
from langchain_openai import AzureOpenAIEmbeddings

from app import embeddings as embeddings_module
from app.config import Settings


@pytest.fixture(autouse=True)
def clear_embeddings_cache() -> Generator[None, None, None]:
    embeddings_module.get_embeddings.cache_clear()
    yield
    embeddings_module.get_embeddings.cache_clear()


@pytest.fixture
def mock_settings() -> Settings:
    env = {
        "AZURE_OPENAI_ENDPOINT": "https://test.openai.azure.com/",
        "AZURE_OPENAI_API_KEY": "test-key",
        "AZURE_OPENAI_DEPLOYMENT_NAME": "gpt-4o",
        "AZURE_OPENAI_EMBEDDING_DEPLOYMENT": "text-embedding-3-small",
        "JWT_SECRET": "test-secret-that-is-at-least-32-chars-long",
        "DATABASE_URL": "postgresql://user:pass@localhost:5432/test",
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
    with patch("app.embeddings.get_settings", return_value=mock_settings):
        with patch("app.embeddings.AzureOpenAIEmbeddings", return_value=MagicMock(spec=AzureOpenAIEmbeddings)):
            from app.embeddings import get_embeddings
            e1 = get_embeddings()
            e2 = get_embeddings()
    assert e1 is e2
```

- [ ] **Step 2: Run tests — verify FAIL**

```bash
.venv/Scripts/python -m pytest backend/tests/unit/test_embeddings.py -v 2>&1 | tail -5
```

Expected: `ModuleNotFoundError: No module named 'app.embeddings'`

- [ ] **Step 3: Create `backend/app/embeddings.py`**

```python
"""AzureOpenAIEmbeddings singleton factory."""
from functools import lru_cache

from langchain_openai import AzureOpenAIEmbeddings

from app.config import get_settings


@lru_cache
def get_embeddings() -> AzureOpenAIEmbeddings:
    """Return a cached AzureOpenAIEmbeddings instance."""
    s = get_settings()
    return AzureOpenAIEmbeddings(
        azure_endpoint=s.azure_openai_endpoint,
        azure_deployment=s.azure_openai_embedding_deployment,
        openai_api_version=s.azure_openai_api_version,
        openai_api_key=s.azure_openai_api_key,
    )
```

- [ ] **Step 4: Run tests — verify all 2 PASS**

```bash
.venv/Scripts/python -m pytest backend/tests/unit/test_embeddings.py -v
```

Expected: `2 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/app/embeddings.py backend/tests/unit/test_embeddings.py
git commit -m "$(cat <<'EOF'
[SPEC-03] add app/embeddings.py with AzureOpenAIEmbeddings singleton factory

- get_embeddings() cached via @lru_cache
- 2 unit tests passing (constructor params, singleton identity)
EOF
)"
```

---

## Task 7: TDD — callbacks.py

**Files:**
- Create: `backend/tests/unit/test_callbacks.py`
- Create: `backend/app/callbacks.py`

- [ ] **Step 1: Create `backend/tests/unit/test_callbacks.py`**

```python
"""Unit tests for backend/app/callbacks.py."""
from unittest.mock import patch

from langchain_core.outputs import LLMResult

from app.callbacks import TokenTrackingCallback


def test_on_llm_end_logs_prompt_and_completion_tokens() -> None:
    """on_llm_end logs the token counts from llm_output."""
    callback = TokenTrackingCallback()
    response = LLMResult(
        generations=[],
        llm_output={
            "token_usage": {
                "prompt_tokens": 10,
                "completion_tokens": 20,
            }
        },
    )

    with patch("app.callbacks.logger") as mock_logger:
        callback.on_llm_end(response)

    mock_logger.info.assert_called_once()
    call_args = mock_logger.info.call_args[0]
    # Format: logger.info("... prompt=%s completion=%s", prompt_count, completion_count)
    assert call_args[1] == 10
    assert call_args[2] == 20


def test_on_llm_end_handles_none_llm_output_gracefully() -> None:
    """on_llm_end does not raise when llm_output is None."""
    callback = TokenTrackingCallback()
    response = LLMResult(generations=[], llm_output=None)

    with patch("app.callbacks.logger") as mock_logger:
        callback.on_llm_end(response)

    mock_logger.info.assert_called_once()
    # Tokens default to 0 when llm_output is None
    call_args = mock_logger.info.call_args[0]
    assert call_args[1] == 0
    assert call_args[2] == 0
```

- [ ] **Step 2: Run tests — verify FAIL**

```bash
.venv/Scripts/python -m pytest backend/tests/unit/test_callbacks.py -v 2>&1 | tail -5
```

Expected: `ModuleNotFoundError: No module named 'app.callbacks'`

- [ ] **Step 3: Create `backend/app/callbacks.py`**

```python
"""LangChain callback handlers."""
import logging
from typing import Any

from langchain.callbacks.base import BaseCallbackHandler
from langchain_core.outputs import LLMResult

logger = logging.getLogger(__name__)


class TokenTrackingCallback(BaseCallbackHandler):
    """Log LLM token usage after each call.

    Replace logger with structlog in SPEC-07.
    Usage: llm.invoke(messages, config={"callbacks": [TokenTrackingCallback()]})
    """

    def on_llm_end(self, response: LLMResult, **kwargs: Any) -> None:
        """Log prompt and completion token counts from the LLM response."""
        usage = (response.llm_output or {}).get("token_usage", {})
        logger.info(
            "llm_token_usage prompt=%s completion=%s",
            usage.get("prompt_tokens", 0),
            usage.get("completion_tokens", 0),
        )
```

- [ ] **Step 4: Run tests — verify all 2 PASS**

```bash
.venv/Scripts/python -m pytest backend/tests/unit/test_callbacks.py -v
```

Expected: `2 passed`

- [ ] **Step 5: Run all unit tests together**

```bash
.venv/Scripts/python -m pytest backend/tests/unit/ -v
```

Expected: `12 passed` (5 config + 3 llm + 2 embeddings + 2 callbacks)

- [ ] **Step 6: Commit**

```bash
git add backend/app/callbacks.py backend/tests/unit/test_callbacks.py
git commit -m "$(cat <<'EOF'
[SPEC-03] add app/callbacks.py with TokenTrackingCallback

- on_llm_end logs prompt and completion token counts via stdlib logging
- fully typed: response: LLMResult, **kwargs: Any
- structlog wired in SPEC-07
- 2 unit tests passing
EOF
)"
```

---

## Task 8: Integration Test — Real API Call

**Files:**
- Create: `backend/tests/integration/test_azure_openai.py`

Prerequisites: `.env` must have valid Azure OpenAI credentials set.

- [ ] **Step 1: Create `backend/tests/integration/test_azure_openai.py`**

```python
"""Integration tests for Azure OpenAI LLM and embeddings.

Requires real Azure OpenAI credentials in .env:
  AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY,
  AZURE_OPENAI_DEPLOYMENT_NAME, AZURE_OPENAI_EMBEDDING_DEPLOYMENT

Run: pytest backend/tests/integration/test_azure_openai.py -v -m integration
"""
import pytest
from langchain_core.messages import HumanMessage

from app.embeddings import get_embeddings
from app.llm import get_llm


@pytest.mark.integration
def test_llm_invoke_returns_non_empty_response() -> None:
    """Real API call: the LLM returns a non-empty string response."""
    llm = get_llm()
    response = llm.invoke([HumanMessage(content="Reply with a single word: ok")])
    assert response.content
    assert isinstance(response.content, str)
    assert len(response.content.strip()) > 0


@pytest.mark.integration
def test_embeddings_returns_float_list() -> None:
    """Real API call: embed_query returns a non-empty list of floats."""
    embedder = get_embeddings()
    result = embedder.embed_query("test embedding")
    assert isinstance(result, list)
    assert len(result) > 0
    assert all(isinstance(x, float) for x in result)
```

- [ ] **Step 2: Run integration tests against the real API**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
.venv/Scripts/python -m pytest backend/tests/integration/test_azure_openai.py -v -m integration
```

Expected:
```
PASSED backend/tests/integration/test_azure_openai.py::test_llm_invoke_returns_non_empty_response
PASSED backend/tests/integration/test_azure_openai.py::test_embeddings_returns_float_list
2 passed
```

If either test fails with an auth error, verify `.env` has correct `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_DEPLOYMENT_NAME`, `AZURE_OPENAI_EMBEDDING_DEPLOYMENT`.

- [ ] **Step 3: Commit**

```bash
git add backend/tests/integration/test_azure_openai.py
git commit -m "$(cat <<'EOF'
[SPEC-03] add integration smoke tests for Azure OpenAI LLM and embeddings

- test_llm_invoke_returns_non_empty_response: real API call via get_llm()
- test_embeddings_returns_float_list: real API call via get_embeddings()
- both tagged @pytest.mark.integration
- 2 tests passing with real credentials
EOF
)"
```

---

## Task 9: mypy Check and pre-merge-check.sh

- [ ] **Step 1: Run mypy on the new modules**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
.venv/Scripts/python -m mypy backend/app/config.py backend/app/llm.py backend/app/embeddings.py backend/app/callbacks.py --strict
```

Expected: `Success: no issues found in 4 source files`

If mypy reports errors about LangChain types (e.g., missing stubs), install type stubs or add inline ignores only for third-party boundary issues. All project code must be fully typed.

Common fix if `langchain` stubs missing:
```bash
.venv/Scripts/pip install types-langchain 2>/dev/null || true
# Or add to pyproject.toml:
# [mypy-langchain.*]
# ignore_missing_imports = true
```

- [ ] **Step 2: Run full mypy from backend/ (as pre-merge-check.sh does)**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
(cd backend && ../.venv/Scripts/python -m mypy app/)
```

Expected: `Success: no issues found in N source files`

- [ ] **Step 3: Run the full pre-merge-check.sh**

```bash
bash scripts/pre-merge-check.sh
echo "Exit code: $?"
```

Expected: all backend lint/typecheck/tests pass, unit tests pass (12 passing), integration tests run if Docker is healthy, exit 0.

Note: the integration Azure tests do NOT run from `pre-merge-check.sh` because they're tagged `@pytest.mark.integration` and the script runs `pytest tests/integration/ -v -m integration` (Docker integration tests, not Azure tests). The Azure tests are in `backend/tests/integration/` and would need to be run separately.

- [ ] **Step 4: If mypy fails on langchain types, add to `backend/pyproject.toml`**

If `error: Skipping analyzing "langchain*": module is installed, but missing library stubs or py.typed marker`, add to `backend/pyproject.toml`:

```toml
[[tool.mypy.overrides]]
module = ["langchain.*", "langchain_openai.*", "langchain_core.*"]
ignore_missing_imports = true
```

Then re-run mypy.

---

## Task 10: Commit, Merge to Main, Update README

- [ ] **Step 1: Verify nothing unstaged**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
git status
```

Expected: `nothing to commit, working tree clean`

- [ ] **Step 2: Run pre-merge-check.sh one final time**

```bash
bash scripts/pre-merge-check.sh
echo "Exit code: $?"
```

Expected: exit 0.

- [ ] **Step 3: Checkout main and merge**

```bash
git checkout main
git merge spec/03-azure-openai-integration
```

Expected: fast-forward merge.

- [ ] **Step 4: Update README.md — change SPEC-03 from ⏳ Not Started to ✅ Complete**

In `README.md`, find:
```
| SPEC-03 | Azure OpenAI Integration | spec/03-azure-openai-integration | ⏳ Not Started |
```
Change to:
```
| SPEC-03 | Azure OpenAI Integration | spec/03-azure-openai-integration | ✅ Complete |
```

- [ ] **Step 5: Append to Changelog in README.md**

```markdown
### SPEC-03 — Azure OpenAI Integration (merged: 2026-05-13)
- Added backend/app/config.py: pydantic-settings Settings class + get_settings() cached factory
- Added backend/app/llm.py: get_llm() AzureChatOpenAI singleton with max_retries=3
- Added backend/app/embeddings.py: get_embeddings() AzureOpenAIEmbeddings singleton
- Added backend/app/callbacks.py: TokenTrackingCallback logs token usage via stdlib logging
- Added langchain-openai, langchain, langchain-core to backend/requirements.txt
- Tests: 12 unit (5 config + 3 llm + 2 embeddings + 2 callbacks) + 2 integration, all passing
```

- [ ] **Step 6: Commit README update to main**

```bash
git add README.md
git commit -m "$(cat <<'EOF'
[SPEC-03] mark complete in README after merge

- SPEC-03 status: ⏳ Not Started → ✅ Complete
- changelog entry added
EOF
)"
```

- [ ] **Step 7: Verify final git log**

```bash
git log --oneline -6
```

---

## Self-Review Checklist

- [x] **Spec coverage:** All 9 acceptance criteria addressed. Criterion 9 (mypy app/) covered in Task 9.
- [x] **Placeholder scan:** All code blocks are complete. No TBDs.
- [x] **Type consistency:** `LLMResult` used in callbacks.py and test_callbacks.py — same import. `Settings` constructor arguments match field names throughout. `get_settings()` return type is `Settings` everywhere.
- [x] **lru_cache isolation:** `autouse` fixtures clear lru_caches before/after each test in test_llm.py, test_embeddings.py, test_config.py.
- [x] **Atlassian fields:** Defaulted to empty string in config.py; test_config.py verifies this with `test_atlassian_fields_default_to_empty_string`.
- [x] **Mock strategy:** All unit tests use `patch("app.llm.get_settings", ...)` to mock settings — never calling real Azure API in unit tests.
- [x] **Integration test isolation:** Azure integration tests tagged `@pytest.mark.integration` and NOT run by `pre-merge-check.sh` (which runs Docker infra tests, not Azure tests). Run separately with explicit `-m integration` flag.
- [x] **mypy override for third-party stubs:** Task 9 includes fallback for missing langchain type stubs.
