"""Audit logging: AuditEvent schema, PII scrubbing, and LangChain callback handler."""
import re
import time
from collections import deque
from datetime import UTC, datetime

import structlog
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.outputs import LLMResult
from pydantic import BaseModel

EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)
TOKEN_PATTERN = re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*")


def scrub_pii(text: str) -> str:
    """Redact email addresses and Bearer tokens from a string.

    Args:
        text: Raw string that may contain PII.

    Returns:
        String with PII replaced by safe placeholders.
    """
    text = EMAIL_PATTERN.sub("[REDACTED_EMAIL]", text)
    text = TOKEN_PATTERN.sub("Bearer [REDACTED_TOKEN]", text)
    return text


class AuditEvent(BaseModel):
    """Structured audit log entry for one LLM or tool lifecycle event."""

    timestamp: str
    session_id: str
    user_id: str
    event_type: str
    spec_context: str = ""
    tool_name: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0
    model: str = "gpt-4o"
    error: str | None = None


_audit_log: deque[AuditEvent] = deque(maxlen=100)


class AuditCallbackHandler(BaseCallbackHandler):
    """LangChain callback handler that emits structured audit log events.

    Logs llm_call, tool_invoke, tool_result, and error events via structlog.
    Never logs raw prompt or completion content.
    """

    def __init__(
        self, session_id: str, user_id: str, mode: str = "default"
    ) -> None:
        super().__init__()
        self.session_id = session_id
        self.user_id = user_id
        self.spec_context = mode
        self._llm_start: float = 0.0
        self._logger = structlog.get_logger()

    def on_llm_start(
        self, serialized: dict[str, object], prompts: list[str], **kwargs: object
    ) -> None:
        """Record LLM start time — prompt content intentionally NOT logged."""
        self._llm_start = time.time()

    def on_llm_end(self, response: LLMResult, **kwargs: object) -> None:
        """Log an llm_call event with token counts and latency."""
        usage = (response.llm_output or {}).get("token_usage", {})
        event = AuditEvent(
            timestamp=datetime.now(UTC).isoformat(),
            session_id=self.session_id,
            user_id=self.user_id,
            event_type="llm_call",
            spec_context=self.spec_context,
            input_tokens=usage.get("prompt_tokens", 0),
            output_tokens=usage.get("completion_tokens", 0),
            latency_ms=round((time.time() - self._llm_start) * 1000, 2),
        )
        self._logger.info("audit", **event.model_dump())
        _audit_log.append(event)

    def on_tool_start(
        self,
        serialized: dict[str, object],
        input_str: str,
        **kwargs: object,
    ) -> None:
        """Log a tool_invoke event — tool input intentionally NOT logged."""
        name = serialized.get("name")
        event = AuditEvent(
            timestamp=datetime.now(UTC).isoformat(),
            session_id=self.session_id,
            user_id=self.user_id,
            event_type="tool_invoke",
            spec_context=self.spec_context,
            tool_name=str(name) if name is not None else None,
        )
        self._logger.info("audit", **event.model_dump())
        _audit_log.append(event)

    def on_tool_end(self, output: object, **kwargs: object) -> None:
        """Log a tool_result event — output content scrubbed and NOT logged."""
        _ = scrub_pii(str(output))  # scrub available for future use
        event = AuditEvent(
            timestamp=datetime.now(UTC).isoformat(),
            session_id=self.session_id,
            user_id=self.user_id,
            event_type="tool_result",
            spec_context=self.spec_context,
        )
        self._logger.info("audit", **event.model_dump())
        _audit_log.append(event)

    def on_chain_error(self, error: BaseException, **kwargs: object) -> None:
        """Log an error event with scrubbed error message."""
        event = AuditEvent(
            timestamp=datetime.now(UTC).isoformat(),
            session_id=self.session_id,
            user_id=self.user_id,
            event_type="error",
            spec_context=self.spec_context,
            error=scrub_pii(str(error)),
        )
        self._logger.info("audit", **event.model_dump())
        _audit_log.append(event)
