# SPEC-19 Design: Audit Logging

**Date:** 2026-05-15
**Spec:** SPEC-19
**Status:** Approved

---

## Goal

Log every LLM call and tool invocation as structured JSON via structlog, with PII
scrubbing, without logging raw prompt or completion content. Expose the last 100
events through `GET /api/admin/audit-log`.

---

## Approach

Approach A: `build_agent` creates `AuditCallbackHandler` and returns
`(agent, audit_cb)`. Each route merges `callbacks=[audit_cb]` into its
`RunnableConfig` before calling `ainvoke` / `astream_events`. `user_id` is
added as a parameter to `build_agent`; all call sites already have
`UserContext.user_id`.

---

## `audit.py` — new (`backend/app/api/middleware/audit.py`)

### PII Scrubbing

```python
import re

EMAIL_PATTERN = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
TOKEN_PATTERN = re.compile(r'Bearer\s+[A-Za-z0-9\-._~+/]+=*')

def scrub_pii(text: str) -> str:
    """Redact email addresses and Bearer tokens from a string."""
    text = EMAIL_PATTERN.sub("[REDACTED_EMAIL]", text)
    text = TOKEN_PATTERN.sub("Bearer [REDACTED_TOKEN]", text)
    return text
```

### AuditEvent Schema

```python
from collections import deque
from datetime import UTC, datetime
from pydantic import BaseModel

class AuditEvent(BaseModel):
    timestamp: str           # ISO-8601
    session_id: str
    user_id: str
    event_type: str          # llm_call | tool_invoke | tool_result | error
    spec_context: str = ""   # populated from agent mode
    tool_name: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0
    model: str = "gpt-4o"
    error: str | None = None

_audit_log: deque[AuditEvent] = deque(maxlen=100)
```

### AuditCallbackHandler

```python
import time
import structlog
from langchain_core.callbacks import BaseCallbackHandler

class AuditCallbackHandler(BaseCallbackHandler):
    def __init__(self, session_id: str, user_id: str, mode: str = "default") -> None:
        super().__init__()
        self.session_id = session_id
        self.user_id = user_id
        self.spec_context = mode
        self._llm_start: float = 0.0
        self._logger = structlog.get_logger()

    def on_llm_start(self, serialized, prompts, **kwargs) -> None:
        self._llm_start = time.time()
        # prompts intentionally NOT logged

    def on_llm_end(self, response, **kwargs) -> None:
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

    def on_tool_start(self, serialized, input_str, **kwargs) -> None:
        event = AuditEvent(
            timestamp=datetime.now(UTC).isoformat(),
            session_id=self.session_id,
            user_id=self.user_id,
            event_type="tool_invoke",
            spec_context=self.spec_context,
            tool_name=serialized.get("name"),
            # input_str intentionally NOT logged
        )
        self._logger.info("audit", **event.model_dump())
        _audit_log.append(event)

    def on_tool_end(self, output, **kwargs) -> None:
        # Scrub PII from output but log only event metadata — never the content
        _ = scrub_pii(str(output))
        event = AuditEvent(
            timestamp=datetime.now(UTC).isoformat(),
            session_id=self.session_id,
            user_id=self.user_id,
            event_type="tool_result",
            spec_context=self.spec_context,
            tool_name=kwargs.get("name"),
        )
        self._logger.info("audit", **event.model_dump())
        _audit_log.append(event)

    def on_chain_error(self, error, **kwargs) -> None:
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
```

---

## `core.py` changes — `build_agent` returns tuple

```python
from app.api.middleware.audit import AuditCallbackHandler

def build_agent(
    session_id: str,
    user_token: str,
    user_scopes: list[str],
    mode: str = "default",
    user_id: str = "",
) -> tuple[CompiledStateGraph, AuditCallbackHandler]:  # type: ignore[type-arg]
    """Build agent + audit callback for the given session and user."""
    system_prompt = SYSTEM_PROMPTS.get(mode, DEFAULT_PROMPT)
    tools = get_tools(user_token=user_token, user_scopes=user_scopes)
    if mode == "query":
        tools = tools + get_sql_tools()
    audit_cb = AuditCallbackHandler(
        session_id=session_id, user_id=user_id, mode=mode
    )
    agent = create_react_agent(
        model=get_llm(streaming=True),
        tools=tools,
        checkpointer=get_memory(),
        prompt=system_prompt,
    )
    return agent, audit_cb
```

`user_id` defaults to `""` so existing tests compile unchanged.

---

## Route Changes

All three routes destructure the tuple and add `callbacks` to `RunnableConfig`:

```python
# chat.py
agent, audit_cb = build_agent(
    request.session_id, user_token=user.raw_token,
    user_scopes=user.scopes, mode=request.mode, user_id=user.user_id,
)
config: RunnableConfig = {
    "configurable": {"thread_id": request.session_id},
    "callbacks": [audit_cb],
}

# docs_gen.py and nl_query.py — same pattern
agent, audit_cb = build_agent(..., user_id=user.user_id)
config = {"configurable": {"thread_id": request.session_id}, "callbacks": [audit_cb]}
```

---

## Admin Endpoint — new (`backend/app/api/routes/admin.py`)

```python
from fastapi import APIRouter
from app.api.deps import CurrentUser
from app.api.middleware.audit import _audit_log
from app.models.auth import UserContext

router = APIRouter(tags=["admin"])

@router.get("/admin/audit-log")
async def get_audit_log(user: UserContext = CurrentUser) -> dict:
    """Return last 100 audit events (dev only — in-memory store)."""
    return {"events": [e.model_dump() for e in _audit_log]}
```

Register in `main.py`:
```python
from app.api.routes import admin
app.include_router(admin.router, prefix="/api")
```

---

## Testing

### `tests/unit/test_audit_logging.py` — 8 tests

| # | Assertion |
|---|-----------|
| 1 | `on_llm_end` logs correct `input_tokens` and `output_tokens` from mocked response |
| 2 | `on_llm_end` appends `event_type="llm_call"` to `_audit_log` |
| 3 | `on_tool_start` logs correct `tool_name` |
| 4 | `on_tool_end` appends `event_type="tool_result"` (not the output content) |
| 5 | `on_llm_start` does NOT append anything to `_audit_log` (prompts are never logged) |
| 6 | `scrub_pii` replaces email addresses with `[REDACTED_EMAIL]` |
| 7 | `scrub_pii` replaces Bearer tokens with `Bearer [REDACTED_TOKEN]` |
| 8 | `_audit_log` never exceeds 100 entries when 150 events are appended |

### `tests/unit/test_audit_endpoint.py` — 2 tests

| # | Assertion |
|---|-----------|
| 1 | `GET /api/admin/audit-log` returns `{"events": [...]}` with a seeded event |
| 2 | `GET /api/admin/audit-log` without auth returns 401 |

---

## Files Created / Modified

```
backend/
├── app/
│   ├── api/
│   │   ├── middleware/
│   │   │   └── audit.py            new — AuditEvent, AuditCallbackHandler,
│   │   │                                   scrub_pii, _audit_log
│   │   └── routes/
│   │       ├── admin.py            new — GET /api/admin/audit-log
│   │       ├── chat.py             modified — destructure tuple, add callbacks
│   │       ├── docs_gen.py         modified — destructure tuple, add callbacks
│   │       └── nl_query.py         modified — destructure tuple, add callbacks
│   ├── agent/
│   │   └── core.py                 modified — user_id param, return tuple
│   └── main.py                     modified — register admin router
└── tests/unit/
    ├── test_audit_logging.py       new — 8 tests
    └── test_audit_endpoint.py      new — 2 tests
```

---

## Out of Scope

- Azure Monitor integration (production)
- Long-term log storage or querying
- Log rotation
- Role-based access control for audit-log endpoint
