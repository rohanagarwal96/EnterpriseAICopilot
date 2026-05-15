"""Conversation memory — Redis checkpointer with in-memory fallback for local dev."""
import structlog

try:
    from langgraph.checkpoint.redis.aio import AsyncRedisSaver as _RedisSaver
    _REDIS_AVAILABLE = True
except ImportError:  # langgraph-checkpoint-redis not installed
    _REDIS_AVAILABLE = False

from langgraph.checkpoint.memory import MemorySaver

from app.config import get_settings

logger = structlog.get_logger()

_saver: _RedisSaver | MemorySaver | None = None  # type: ignore[name-defined]


def get_memory() -> _RedisSaver | MemorySaver:  # type: ignore[name-defined]
    """Return the shared checkpointer (Redis in prod, in-memory for local dev)."""
    if _saver is None:
        raise RuntimeError("Memory saver not initialised. Call init_memory() at startup.")
    return _saver


async def init_memory() -> None:
    """Initialise the memory singleton at application startup."""
    global _saver  # noqa: PLW0603 — intentional module-level singleton
    if _REDIS_AVAILABLE:
        from langgraph.checkpoint.redis.aio import AsyncRedisSaver
        _saver = AsyncRedisSaver(redis_url=get_settings().redis_url)
        await _saver.asetup()
        logger.info("memory_init", backend="redis")
    else:
        _saver = MemorySaver()
        logger.warning("memory_init", backend="in_memory",
                       reason="langgraph-checkpoint-redis not installed")
