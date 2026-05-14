"""Conversation memory using LangGraph async Redis checkpointer."""
from langgraph.checkpoint.redis.aio import AsyncRedisSaver

from app.config import get_settings


def get_memory() -> AsyncRedisSaver:
    """Return an async Redis checkpointer for conversation history persistence."""
    return AsyncRedisSaver.from_conn_string(get_settings().redis_url)
