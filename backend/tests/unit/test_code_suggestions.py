"""Tests for SPEC-13: Context-Aware Code Suggestions."""
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# FileContext + ChatRequest model tests
# ---------------------------------------------------------------------------

def test_file_context_truncates_content_at_2000_chars() -> None:
    from app.models.chat import FileContext

    ctx = FileContext(current_file_content="x" * 3000)
    assert len(ctx.current_file_content) == 2000


def test_file_context_preserves_content_under_limit() -> None:
    from app.models.chat import FileContext

    ctx = FileContext(current_file_content="short content")
    assert ctx.current_file_content == "short content"


def test_chat_request_accepts_mode_code() -> None:
    from app.models.chat import ChatRequest

    req = ChatRequest(message="hi", session_id="s1", mode="code")
    assert req.mode == "code"


def test_chat_request_mode_defaults_to_default() -> None:
    from app.models.chat import ChatRequest

    req = ChatRequest(message="hi", session_id="s1")
    assert req.mode == "default"


def test_chat_request_accepts_file_context() -> None:
    from app.models.chat import ChatRequest, FileContext

    ctx = FileContext(current_file_path="src/paperless/consumer.py", cursor_line=42)
    req = ChatRequest(message="hi", session_id="s1", context=ctx)
    assert req.context is not None
    assert req.context.current_file_path == "src/paperless/consumer.py"
    assert req.context.cursor_line == 42
