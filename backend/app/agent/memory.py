"""Conversation memory — Redis checkpointer with in-memory fallback for local dev."""
import structlog

try:
    from langgraph.checkpoint.redis.aio import AsyncRedisSaver
    _REDIS_AVAILABLE = True
except ImportError:  # langgraph-checkpoint-redis not installed
    AsyncRedisSaver = None  # type: ignore[assignment,misc]
    _REDIS_AVAILABLE = False

from langgraph.checkpoint.memory import MemorySaver

from app.config import get_settings

logger = structlog.get_logger()

_saver: "AsyncRedisSaver | MemorySaver | None" = None  # type: ignore[valid-type]


def get_memory() -> "AsyncRedisSaver | MemorySaver":  # type: ignore[valid-type]
    """Return the shared checkpointer (Redis in prod, in-memory for local dev)."""
    if _saver is None:
        raise RuntimeError("Memory saver not initialised. Call init_memory() at startup.")
    return _saver  # type: ignore[return-value]


async def init_memory() -> None:
    """Initialise the memory singleton at application startup."""
    global _saver  # noqa: PLW0603 — intentional module-level singleton
    if _REDIS_AVAILABLE and AsyncRedisSaver is not None:
        _saver = AsyncRedisSaver(redis_url=get_settings().redis_url)
        await _saver.asetup()
        logger.info("memory_init", backend="redis")
    else:
        _saver = MemorySaver()
        logger.warning("memory_init", backend="in_memory",
                       reason="langgraph-checkpoint-redis not installed")
