"""Tests for agent memory module."""
from collections.abc import Generator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


@pytest.fixture(autouse=True)
def reset_memory_singleton() -> Generator[None, None, None]:
    """Reset the module-level _saver singleton before each test."""
    import app.agent.memory as mem_module
    original = mem_module._saver
    mem_module._saver = None
    yield
    mem_module._saver = original


@pytest.mark.asyncio
async def test_init_memory_calls_from_constructor_with_redis_url() -> None:
    with (
        patch("app.agent.memory.AsyncRedisSaver") as mock_cls,
        patch("app.agent.memory.get_settings") as mock_settings,
    ):
        mock_settings.return_value.redis_url = "redis://localhost:6379/0"
        mock_saver = MagicMock()
        mock_saver.asetup = AsyncMock()
        mock_cls.return_value = mock_saver

        from app.agent.memory import init_memory
        await init_memory()

    mock_cls.assert_called_once_with(redis_url="redis://localhost:6379/0")
    mock_saver.asetup.assert_awaited_once()


@pytest.mark.asyncio
async def test_init_memory_uses_settings_redis_url() -> None:
    with (
        patch("app.agent.memory.AsyncRedisSaver") as mock_cls,
        patch("app.agent.memory.get_settings") as mock_settings,
    ):
        mock_settings.return_value.redis_url = "redis://custom-host:6380/1"
        mock_saver = MagicMock()
        mock_saver.asetup = AsyncMock()
        mock_cls.return_value = mock_saver

        from app.agent.memory import init_memory
        await init_memory()

    mock_cls.assert_called_once_with(redis_url="redis://custom-host:6380/1")


def test_get_memory_returns_singleton_after_init() -> None:
    import app.agent.memory as mem_module
    fake_saver = MagicMock()
    mem_module._saver = fake_saver

    from app.agent.memory import get_memory
    result = get_memory()

    assert result is fake_saver


def test_get_memory_raises_before_init() -> None:
    import app.agent.memory as mem_module
    mem_module._saver = None

    from app.agent.memory import get_memory
    with pytest.raises(RuntimeError, match="not initialised"):
        get_memory()
