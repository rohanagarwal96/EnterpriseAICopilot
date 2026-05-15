"""Application settings loaded from environment variables and .env file."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve .env relative to this file so Settings works regardless of CWD.
# Path: backend/app/config.py -> backend/app/ -> backend/ -> repo-root -> .env
_ENV_FILE = Path(__file__).parent.parent.parent / ".env"


class Settings(BaseSettings):
    """All configuration for the Enterprise AI Copilot backend.

    Required fields have no default; pydantic raises ValidationError at
    construction time if they are missing from the environment or .env file.
    """

    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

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
    # Covers CRA (3000), Vite default (5173) and Vite fallback (5174).
    # Override via CORS_ORIGINS env var in production.
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:5174",
    ]

    # Infrastructure
    qdrant_url: str = "http://localhost:6333"
    redis_url: str = "redis://localhost:6379/0"
    database_url: str
    codebase_path: str = "data/paperless-ngx"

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
