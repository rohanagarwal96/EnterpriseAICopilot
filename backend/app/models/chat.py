"""Pydantic models for the chat endpoint."""
from typing import Literal

from pydantic import BaseModel, field_validator


class FileContext(BaseModel):
    """Optional editor context attached to a chat request."""

    current_file_path: str = ""
    current_file_content: str = ""
    cursor_line: int = 0

    @field_validator("current_file_content")
    @classmethod
    def truncate_content(cls, v: str) -> str:
        return v[:2000]


class ChatRequest(BaseModel):
    """Request body for POST /api/chat."""

    message: str
    session_id: str
    mode: Literal["default", "code", "docs", "query"] = "default"
    context: FileContext | None = None
    no_cache: bool = False
