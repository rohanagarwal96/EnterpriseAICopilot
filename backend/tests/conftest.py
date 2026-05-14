"""Backend test suite configuration."""
import sys
import types
from unittest.mock import AsyncMock, MagicMock

import pytest


def _stub_missing_packages() -> None:
    """Stub optional/infrastructure packages that are not installed in the unit-test env.

    Rules:
    - Only stub a package when it is genuinely absent from sys.modules.
    - Never overwrite a package that is already installed.
    - Stubs are minimal: only the names actually imported by app code are provided.
    """
    # --- langgraph-checkpoint-redis (not pip-installed in dev) ---
    # Only the redis sub-packages are stubbed; the real langgraph.checkpoint
    # package is left untouched so langgraph internals continue to function.
    if "langgraph.checkpoint.redis" not in sys.modules:
        redis_mod = types.ModuleType("langgraph.checkpoint.redis")
        aio_mod = types.ModuleType("langgraph.checkpoint.redis.aio")

        async_redis_saver_mock = MagicMock(name="AsyncRedisSaver")
        async_redis_saver_mock.from_conn_string = MagicMock(return_value=MagicMock())
        aio_mod.AsyncRedisSaver = async_redis_saver_mock  # type: ignore[attr-defined]

        sys.modules["langgraph.checkpoint.redis"] = redis_mod
        sys.modules["langgraph.checkpoint.redis.aio"] = aio_mod

    # --- langchain-openai (not pip-installed in dev) ---
    # app/llm.py and app/embeddings.py import AzureChatOpenAI / AzureOpenAIEmbeddings
    # at module level. Tests in test_llm.py and test_embeddings.py also import these
    # names directly and use them as spec= arguments to MagicMock, which requires
    # them to be real classes (not Mock objects). Plain sentinel classes satisfy both
    # requirements: they work as spec= targets AND the per-test patches replace
    # them before any real constructor is called.
    if "langchain_openai" not in sys.modules:

        class AzureChatOpenAI:  # noqa: N801 — sentinel, not a real implementation
            """Sentinel class standing in for langchain_openai.AzureChatOpenAI."""

        class AzureOpenAIEmbeddings:  # noqa: N801 — sentinel, not a real implementation
            """Sentinel class standing in for langchain_openai.AzureOpenAIEmbeddings."""

        lo_mod = types.ModuleType("langchain_openai")
        lo_mod.AzureChatOpenAI = AzureChatOpenAI  # type: ignore[attr-defined]
        lo_mod.AzureOpenAIEmbeddings = AzureOpenAIEmbeddings  # type: ignore[attr-defined]
        sys.modules["langchain_openai"] = lo_mod


_stub_missing_packages()


@pytest.fixture(autouse=True)
def _auto_mock_init_memory(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent init_memory from trying to connect to Redis in unit tests.

    The lifespan handler in app/main.py calls init_memory() on startup.
    Tests that spin up an AsyncClient will trigger this, but unit tests
    should not require a real Redis connection.

    Skipped for tests in test_agent_memory.py which test init_memory directly.
    """
    if "test_agent_memory" in request.module.__name__:
        return  # let memory tests manage the singleton themselves

    import app.agent.memory as mem_module

    # Provide a no-op async init so the lifespan doesn't raise.
    monkeypatch.setattr(mem_module, "init_memory", AsyncMock())

    # Provide a real-looking saver singleton so get_memory() doesn't raise.
    if mem_module._saver is None:
        mem_module._saver = MagicMock(name="AsyncRedisSaver-stub")


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "integration: requires real Azure OpenAI credentials in .env",
    )
