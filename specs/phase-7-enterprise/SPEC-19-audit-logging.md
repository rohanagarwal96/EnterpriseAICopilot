# SPEC-19: Audit Logging

## Goal
Implement comprehensive audit logging of every LLM call and tool invocation
using a LangChain callback handler. Every agent turn produces a structured log
trail that includes who asked what, which tools were called, token counts, and
latency — without logging raw prompt or completion content.

## Dependencies
- SPEC-08 (agent core — callback system)
- SPEC-16 (UserContext — user_id available)

## Scope
- `backend/app/api/middleware/audit.py` — LangChain `BaseCallbackHandler` implementation
- Audit log schema as defined in `CLAUDE.md`
- Log sink: `structlog` to stdout (JSON) — easily redirected to Azure Monitor in production
- PII scrubbing: redact email addresses and tokens from logged fields
- Wire audit callback into `build_agent()` for all agent invocations
- `GET /api/admin/audit-log` endpoint returning recent log entries (last 100, in-memory for dev)

## Out of Scope
- Azure Monitor integration (production concern)
- Long-term log storage or querying
- Log rotation

## Acceptance Criteria
1. Every `/api/chat` call produces at least two log entries: `llm_call` start and end
2. Every tool invocation produces `tool_invoke` and `tool_result` log entries
3. Log entries contain all fields from the schema in `CLAUDE.md`
4. Raw prompt/completion text is NOT present in any log entry
5. Email addresses in tool outputs are redacted to `[REDACTED_EMAIL]`
6. `GET /api/admin/audit-log` returns the last 100 events
7. `pytest tests/unit/test_audit_logging.py -v` passes

## Technical Design

### Audit Log Schema (from CLAUDE.md)
```python
from pydantic import BaseModel
from datetime import datetime

class AuditEvent(BaseModel):
    timestamp: str                  # ISO-8601
    session_id: str
    user_id: str
    event_type: str                 # llm_call | tool_invoke | tool_result | error
    spec_context: str = ""          # e.g. "code_suggestion"
    tool_name: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0
    model: str = "gpt-4o"
    error: str | None = None
```

### Audit Callback Handler
```python
import time, structlog
from langchain.callbacks.base import BaseCallbackHandler
from app.api.middleware.audit import AuditEvent, scrub_pii

class AuditCallbackHandler(BaseCallbackHandler):
    def __init__(self, session_id: str, user_id: str):
        self.session_id = session_id
        self.user_id = user_id
        self._llm_start_time: float = 0

    def on_llm_start(self, serialized, prompts, **kwargs):
        self._llm_start_time = time.time()
        # Do NOT log prompt content

    def on_llm_end(self, response, **kwargs):
        usage = response.llm_output.get("token_usage", {})
        event = AuditEvent(
            timestamp=datetime.utcnow().isoformat(),
            session_id=self.session_id,
            user_id=self.user_id,
            event_type="llm_call",
            input_tokens=usage.get("prompt_tokens", 0),
            output_tokens=usage.get("completion_tokens", 0),
            latency_ms=round((time.time() - self._llm_start_time) * 1000, 2),
        )
        structlog.get_logger().info("audit", **event.model_dump())
        _in_memory_log.append(event)

    def on_tool_start(self, serialized, input_str, **kwargs):
        event = AuditEvent(
            timestamp=datetime.utcnow().isoformat(),
            session_id=self.session_id,
            user_id=self.user_id,
            event_type="tool_invoke",
            tool_name=serialized.get("name"),
            # input_str intentionally not logged
        )
        structlog.get_logger().info("audit", **event.model_dump())

    def on_tool_end(self, output, **kwargs):
        scrubbed_output = scrub_pii(str(output))
        # Log only metadata, not the output content
        structlog.get_logger().info("audit", event_type="tool_result",
            session_id=self.session_id, user_id=self.user_id)
```

### PII Scrubbing (audit.py)
```python
import re

EMAIL_PATTERN = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
TOKEN_PATTERN = re.compile(r'Bearer\s+[A-Za-z0-9\-._~+/]+=*')

def scrub_pii(text: str) -> str:
    text = EMAIL_PATTERN.sub("[REDACTED_EMAIL]", text)
    text = TOKEN_PATTERN.sub("Bearer [REDACTED_TOKEN]", text)
    return text
```

### In-Memory Log Store (dev only)
```python
from collections import deque
_in_memory_log: deque[AuditEvent] = deque(maxlen=100)
```

### Admin Endpoint
```python
@router.get("/admin/audit-log")
async def get_audit_log(user: UserContext = CurrentUser):
    return {"events": [e.model_dump() for e in _in_memory_log]}
```

### Wiring into build_agent()
```python
def build_agent(session_id, user_token, user_scopes, mode="default"):
    audit_cb = AuditCallbackHandler(
        session_id=session_id,
        user_id=_decode_user_id(user_token),
    )
    return create_react_agent(
        model=get_llm(streaming=True),
        tools=get_tools(user_token, user_scopes),
        checkpointer=get_memory(),
        callbacks=[audit_cb],           # ← new
    )
```

## Test Plan

`tests/unit/test_audit_logging.py`:
- Assert `on_llm_end` logs correct token counts (mocked response)
- Assert `on_tool_start` logs correct tool name
- Assert prompt content is NOT present in any logged field
- Assert `scrub_pii` redacts email addresses
- Assert `scrub_pii` redacts Bearer tokens
- Assert in-memory log respects `maxlen=100`

`tests/unit/test_audit_endpoint.py`:
- Assert `/api/admin/audit-log` returns list of events
- Assert endpoint requires auth

## Files Created / Modified
```
backend/
├── app/
│   ├── api/
│   │   ├── middleware/
│   │   │   └── audit.py            (new — callback handler + PII scrubber)
│   │   └── routes/
│   │       └── admin.py            (new — audit log endpoint)
│   └── agent/
│       └── core.py                 (updated — audit callback wired in)
└── tests/
    └── unit/
        ├── test_audit_logging.py   (new)
        └── test_audit_endpoint.py  (new)
```
