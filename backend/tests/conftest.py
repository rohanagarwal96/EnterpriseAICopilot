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
    - Never stub packages needed by integration tests (marked @pytest.mark.integration).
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

    # --- langchain-openai (IS pip-installed and needed for integration tests) ---
    # DO NOT stub this package. It is installed via requirements.txt and required
    # for integration tests marked @pytest.mark.integration to work with real Azure
    # OpenAI credentials. Unit tests that need mocked versions use monkeypatch/MagicMock
    # fixtures per-test.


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


@pytest.fixture(autouse=True)
def _auto_mock_response_cache(
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Prevent response_cache_get/set from touching Redis in unit tests.

    Patches the names as imported into app.api.routes.chat so that tests which
    do not explicitly mock the cache functions still see a no-op cache miss.

    Tests that use their own patch() context manager for response_cache_get
    will shadow this fixture within their test body (patch runs inside the
    monkeypatch baseline).

    Skipped for integration tests so they can exercise the real Redis path.
    """
    if request.node.get_closest_marker("integration"):
        return

    try:
        import app.api.routes.chat as chat_module

        monkeypatch.setattr(chat_module, "response_cache_get", AsyncMock(return_value=None))
        monkeypatch.setattr(chat_module, "response_cache_set", AsyncMock())
    except (ImportError, AttributeError):
        # Module not yet loaded or attribute not present — skip silently.
        pass

    try:
        import app.api.routes.nl_query as nl_query_module

        monkeypatch.setattr(nl_query_module, "response_cache_get", AsyncMock(return_value=None))
        monkeypatch.setattr(nl_query_module, "response_cache_set", AsyncMock())
    except (ImportError, AttributeError):
        # Module not yet loaded or attribute not present — skip silently.
        pass


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "integration: requires real Azure OpenAI credentials in .env",
    )
