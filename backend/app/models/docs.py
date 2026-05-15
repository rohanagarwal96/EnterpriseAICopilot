"""Pydantic models for the documentation generation endpoint."""
from typing import Literal

from pydantic import BaseModel, model_validator


class DocGenerationRequest(BaseModel):
    """Request body for POST /api/docs/generate."""

    file_path: str | None = None
    symbol: str | None = None
    source_code: str | None = None
    format: Literal["docstring", "markdown", "confluence"] = "docstring"
    session_id: str

    @model_validator(mode="after")
    def requires_file_path_or_source_code(self) -> "DocGenerationRequest":
        if not self.file_path and not self.source_code:
            raise ValueError("Provide file_path or source_code")
        return self
