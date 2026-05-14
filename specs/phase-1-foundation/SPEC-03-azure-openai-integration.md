# SPEC-03: Azure OpenAI Integration

## Goal
Create the foundational Azure OpenAI wrapper that all LLM and embedding calls
route through. This spec produces a reusable, tested module that subsequent
specs import — it is never called directly from routes or business logic.

## Dependencies
- SPEC-01 (repo structure, `.env.example`)
- SPEC-02 (local environment running)

## Scope
- `backend/app/config.py` — pydantic-settings `Settings` class covering all env vars
- `backend/app/llm.py` — singleton `AzureChatOpenAI` instance factory
- `backend/app/embeddings.py` — singleton `AzureOpenAIEmbeddings` instance factory
- Token usage tracking helper (logs input/output token counts via structlog)
- Retry logic with exponential backoff on rate limit errors (429)
- Unit tests with mocked Azure responses
- Integration smoke test that makes one real call to verify credentials

## Out of Scope
- LangChain agent (SPEC-08)
- Vector DB (SPEC-09)
- Streaming (implemented in SPEC-08 alongside the agent)

## Acceptance Criteria
1. `from app.llm import get_llm` imports without error
2. `from app.embeddings import get_embeddings` imports without error
3. `get_llm()` returns an `AzureChatOpenAI` instance configured from env
4. `get_embeddings()` returns an `AzureOpenAIEmbeddings` instance configured from env
5. Calling `get_llm()` multiple times returns the same singleton instance
6. Unit tests pass with mocked credentials (no real API call required)
7. `pytest tests/integration/test_azure_openai.py -v` passes with real credentials set in `.env`
8. A missing required env variable raises a clear `ValidationError` at startup, not at call time
9. `mypy app/` passes with no errors on this module

## Technical Design

### backend/app/config.py
```python
from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # Azure OpenAI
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

    # Atlassian
    atlassian_domain: str
    atlassian_email: str
    atlassian_api_token: str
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
    return Settings()
```

### backend/app/llm.py
```python
from functools import lru_cache
from langchain_openai import AzureChatOpenAI
from app.config import get_settings

@lru_cache
def get_llm(streaming: bool = False) -> AzureChatOpenAI:
    """Return a cached AzureChatOpenAI instance."""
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

### backend/app/embeddings.py
```python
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

### Retry strategy
LangChain's `AzureChatOpenAI` accepts `max_retries`. Set to 3 with default
exponential backoff. Do not implement custom retry logic — LangChain handles it.

### Token tracking
Add a LangChain callback in `backend/app/callbacks.py`:
```python
from langchain.callbacks.base import BaseCallbackHandler

class TokenTrackingCallback(BaseCallbackHandler):
    def on_llm_end(self, response, **kwargs):
        usage = response.llm_output.get("token_usage", {})
        structlog.get_logger().info(
            "llm_token_usage",
            prompt_tokens=usage.get("prompt_tokens", 0),
            completion_tokens=usage.get("completion_tokens", 0),
        )
```

## Test Plan

`tests/unit/test_config.py`:
- Assert `Settings` raises `ValidationError` when `AZURE_OPENAI_ENDPOINT` is missing
- Assert `get_settings()` returns the same object on repeated calls (lru_cache)

`tests/unit/test_llm.py`:
- Mock `AzureChatOpenAI` constructor; assert `get_llm()` passes correct params
- Assert `get_llm()` is idempotent (same instance returned twice)

`tests/unit/test_embeddings.py`:
- Mock `AzureOpenAIEmbeddings`; assert `get_embeddings()` passes correct params

`tests/integration/test_azure_openai.py` (requires real `.env`):
- Assert `get_llm().invoke([HumanMessage("ping")])` returns a non-empty response
- Assert `get_embeddings().embed_query("test")` returns a list of floats
- Mark with `@pytest.mark.integration` so they are excluded from standard `pytest` runs

## Files Created / Modified
```
backend/
├── app/
│   ├── config.py          (new)
│   ├── llm.py             (new)
│   ├── embeddings.py      (new)
│   └── callbacks.py       (new)
├── requirements.txt       (updated — langchain-openai, pydantic-settings, python-dotenv)
└── tests/
    ├── unit/
    │   ├── test_config.py
    │   ├── test_llm.py
    │   └── test_embeddings.py
    └── integration/
        └── test_azure_openai.py
```
