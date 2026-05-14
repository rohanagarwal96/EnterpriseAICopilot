"""Tests for agent memory module."""
from unittest.mock import MagicMock, patch


def test_get_memory_calls_from_conn_string_with_redis_url() -> None:
    with (
        patch("app.agent.memory.AsyncRedisSaver") as mock_cls,
        patch("app.agent.memory.get_settings") as mock_settings,
    ):
        mock_settings.return_value.redis_url = "redis://localhost:6379/0"
        mock_saver = MagicMock()
        mock_cls.from_conn_string.return_value = mock_saver

        from app.agent.memory import get_memory
        result = get_memory()

    mock_cls.from_conn_string.assert_called_once_with("redis://localhost:6379/0")
    assert result is mock_saver


def test_get_memory_uses_settings_redis_url() -> None:
    with (
        patch("app.agent.memory.AsyncRedisSaver") as mock_cls,
        patch("app.agent.memory.get_settings") as mock_settings,
    ):
        mock_settings.return_value.redis_url = "redis://custom-host:6380/1"
        mock_cls.from_conn_string.return_value = MagicMock()

        from app.agent.memory import get_memory
        get_memory()

    mock_cls.from_conn_string.assert_called_once_with("redis://custom-host:6380/1")
