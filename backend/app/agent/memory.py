"""Conversation memory using LangGraph async Redis checkpointer."""
from langgraph.checkpoint.redis.aio import AsyncRedisSaver

from app.config import get_settings

# Module-level singleton — constructed once and shared across all requests.
# asetup() is called during application lifespan startup (see app/main.py).
_saver: AsyncRedisSaver | None = None


def get_memory() -> AsyncRedisSaver:
    """Return the shared async Redis checkpointer for conversation history persistence."""
    if _saver is None:
        raise RuntimeError("Memory saver not initialised. Call init_memory() at startup.")
    return _saver


async def init_memory() -> None:
    """Initialise the AsyncRedisSaver singleton. Must be called once at application startup."""
    global _saver  # noqa: PLW0603 — intentional module-level singleton
    _saver = AsyncRedisSaver(redis_url=get_settings().redis_url)
    await _saver.asetup()
