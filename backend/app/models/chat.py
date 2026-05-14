"""Pydantic models for the chat endpoint."""
from pydantic import BaseModel


class ChatRequest(BaseModel):
    """Request body for POST /api/chat."""

    message: str
    session_id: str
