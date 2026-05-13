"""LangChain callback handlers."""
import logging
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.outputs import LLMResult

logger = logging.getLogger(__name__)


class TokenTrackingCallback(BaseCallbackHandler):
    """Log LLM token usage after each call.

    Replace logger with structlog in SPEC-07.
    Usage: llm.invoke(messages, config={"callbacks": [TokenTrackingCallback()]})
    """

    def on_llm_end(self, response: LLMResult, **kwargs: Any) -> None:
        """Log prompt and completion token counts from the LLM response."""
        usage = (response.llm_output or {}).get("token_usage", {})
        logger.info(
            "llm_token_usage prompt=%s completion=%s",
            usage.get("prompt_tokens", 0),
            usage.get("completion_tokens", 0),
        )
