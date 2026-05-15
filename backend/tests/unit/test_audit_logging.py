"""Tests for SPEC-19: Audit Logging — callback handler and PII scrubber."""
from collections.abc import Generator
from unittest.mock import MagicMock

import pytest


@pytest.fixture(autouse=True)
def clear_audit_log() -> Generator[None, None, None]:
    """Reset in-memory audit log before and after each test."""
    from app.api.middleware.audit import _audit_log

    _audit_log.clear()
    yield
    _audit_log.clear()


# ---------------------------------------------------------------------------
# scrub_pii tests
# ---------------------------------------------------------------------------

def test_scrub_pii_redacts_email_address() -> None:
    from app.api.middleware.audit import scrub_pii

    result = scrub_pii("Contact user@example.com for support")
    assert "[REDACTED_EMAIL]" in result
    assert "user@example.com" not in result


def test_scrub_pii_redacts_bearer_token() -> None:
    from app.api.middleware.audit import scrub_pii

    result = scrub_pii("Authorization: Bearer abc123token==")
    assert "[REDACTED_TOKEN]" in result
    assert "abc123token" not in result


def test_scrub_pii_leaves_safe_text_unchanged() -> None:
    from app.api.middleware.audit import scrub_pii

    text = "The document has 42 pages and was created in 2024."
    assert scrub_pii(text) == text


def test_audit_log_maxlen_respected() -> None:
    from app.api.middleware.audit import AuditEvent, _audit_log

    for i in range(150):
        _audit_log.append(
            AuditEvent(
                timestamp="2026-01-01T00:00:00+00:00",
                session_id=f"s{i}",
                user_id="u1",
                event_type="llm_call",
            )
        )
    assert len(_audit_log) == 100


# ---------------------------------------------------------------------------
# AuditCallbackHandler tests
# ---------------------------------------------------------------------------

def test_on_llm_start_does_not_append_to_audit_log() -> None:
    from app.api.middleware.audit import AuditCallbackHandler, _audit_log

    handler = AuditCallbackHandler(session_id="s1", user_id="u1")
    handler.on_llm_start({}, ["sensitive prompt text that must never be logged"])
    assert len(_audit_log) == 0


def test_on_llm_end_logs_token_counts_and_event_type() -> None:
    from app.api.middleware.audit import AuditCallbackHandler, _audit_log

    handler = AuditCallbackHandler(session_id="s1", user_id="u1", mode="code")
    handler.on_llm_start({}, ["some prompt"])
    mock_response = MagicMock()
    mock_response.llm_output = {
        "token_usage": {"prompt_tokens": 10, "completion_tokens": 5}
    }
    handler.on_llm_end(mock_response)

    assert len(_audit_log) == 1
    event = _audit_log[0]
    assert event.input_tokens == 10
    assert event.output_tokens == 5
    assert event.event_type == "llm_call"
    assert event.spec_context == "code"
    assert event.session_id == "s1"
    assert event.user_id == "u1"


def test_on_tool_start_logs_tool_name() -> None:
    from app.api.middleware.audit import AuditCallbackHandler, _audit_log

    handler = AuditCallbackHandler(session_id="s1", user_id="u1")
    handler.on_tool_start({"name": "search_codebase"}, "some input string")

    assert len(_audit_log) == 1
    event = _audit_log[0]
    assert event.tool_name == "search_codebase"
    assert event.event_type == "tool_invoke"


def test_on_tool_end_appends_result_event_without_output_content() -> None:
    from app.api.middleware.audit import AuditCallbackHandler, _audit_log

    handler = AuditCallbackHandler(session_id="s1", user_id="u1")
    handler.on_tool_end("sensitive output data user@secret.com Bearer token123")

    assert len(_audit_log) == 1
    event = _audit_log[0]
    assert event.event_type == "tool_result"
    # Output content must NOT appear in any logged field
    for field_value in event.model_dump().values():
        if isinstance(field_value, str):
            assert "sensitive output" not in field_value
            assert "user@secret.com" not in field_value
