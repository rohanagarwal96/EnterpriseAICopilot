"""Unit tests for backend/app/callbacks.py."""
from unittest.mock import patch

from langchain_core.outputs import LLMResult

from app.callbacks import TokenTrackingCallback


def test_on_llm_end_logs_prompt_and_completion_tokens() -> None:
    """on_llm_end logs the token counts from llm_output."""
    callback = TokenTrackingCallback()
    response = LLMResult(
        generations=[],
        llm_output={
            "token_usage": {
                "prompt_tokens": 10,
                "completion_tokens": 20,
            }
        },
    )

    with patch("app.callbacks.logger") as mock_logger:
        callback.on_llm_end(response)

    mock_logger.info.assert_called_once()
    call_args = mock_logger.info.call_args[0]
    # Format: logger.info("... prompt=%s completion=%s", prompt_count, completion_count)
    assert call_args[1] == 10
    assert call_args[2] == 20


def test_on_llm_end_handles_none_llm_output_gracefully() -> None:
    """on_llm_end does not raise when llm_output is None."""
    callback = TokenTrackingCallback()
    response = LLMResult(generations=[], llm_output=None)

    with patch("app.callbacks.logger") as mock_logger:
        callback.on_llm_end(response)

    mock_logger.info.assert_called_once()
    call_args = mock_logger.info.call_args[0]
    assert call_args[1] == 0
    assert call_args[2] == 0
