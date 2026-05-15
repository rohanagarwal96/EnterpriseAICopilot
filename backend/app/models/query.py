"""Pydantic models for the NL database query endpoint."""
from pydantic import BaseModel


class QueryRequest(BaseModel):
    """Request body for POST /api/query."""

    question: str
    session_id: str
