"""Integration test configuration."""
import pytest


@pytest.fixture(autouse=True)
def reset_cache_redis_singleton() -> None:
    """Reset the module-level _redis singleton before each integration test.

    The redis.asyncio.Redis client binds to an event loop at creation time.
    pytest-asyncio creates a fresh event loop per test on Windows (ProactorEventLoop),
    so the singleton must be discarded between tests to avoid 'Event loop is closed'.
    """
    import app.rag.cache as cache_module
    cache_module._redis = None
    yield
    cache_module._redis = None
