from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = Path(__file__).parent.parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    jwt_secret: str
    jwt_algorithm: str = "HS256"

    qdrant_url: str = "http://localhost:6333"

    azure_openai_endpoint: str
    azure_openai_api_key: str
    azure_openai_embedding_deployment: str
    azure_openai_api_version: str = "2024-02-01"

    paperless_repo_path: str = "/data/paperless-ngx"


@lru_cache
def get_settings() -> Settings:
    return Settings()
