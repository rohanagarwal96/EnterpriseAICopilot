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

    atlassian_domain: str
    atlassian_email: str
    atlassian_api_token: str
    confluence_space_key: str = "SCRUM"


@lru_cache
def get_settings() -> Settings:
    return Settings()
