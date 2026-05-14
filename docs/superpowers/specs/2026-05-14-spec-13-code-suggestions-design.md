# SPEC-13 Design: Context-Aware Code Suggestions

**Date:** 2026-05-14
**Spec:** SPEC-13
**Status:** Approved

---

## Goal

Wire the RAG retriever and codebase MCP tools into a dedicated code-suggestion
agent flow, exposed through `POST /api/chat` with `mode: "code"`. When a user
provides their current file context, both the LLM prompt and the RAG retrieval
query are enriched with that content.

---

## Approach

Mode A: mode param on `build_agent`. The chat route passes `request.mode`; the
agent selects the system prompt from a dict. HTTP layer stays ignorant of
prompt contents.

---

## Data Models (`backend/app/models/chat.py`)

```python
class FileContext(BaseModel):
    current_file_path: str = ""
    current_file_content: str = ""   # validated: truncated to 2000 chars
    cursor_line: int = 0

    @field_validator("current_file_content")
    @classmethod
    def truncate_content(cls, v: str) -> str:
        return v[:2000]

class ChatRequest(BaseModel):
    message: str
    session_id: str
    mode: Literal["default", "code", "docs", "query"] = "default"
    context: FileContext | None = None
```

Truncation is enforced at the model boundary — no route or agent code carries
the responsibility.

---

## Prompt Layer (`backend/app/agent/prompts.py`)

`SYSTEM_PROMPT` renamed to `DEFAULT_PROMPT`. Three new constants:

```python
CODE_SUGGESTION_PROMPT = """You are a code suggestion assistant with access \
to the paperless-ngx codebase.

When asked about code:
1. ALWAYS call search_codebase first to find relevant implementations
2. Base your suggestions on actual code found in the codebase
3. Cite file paths and line numbers for every code reference
4. If the codebase doesn't contain relevant code, say so clearly

Format code suggestions as:
- Explanation of the pattern
- Code block with the suggestion
- Source: <file_path>:<line_start>-<line_end>
"""

# Placeholders — replaced by SPEC-14 and SPEC-15 respectively
DOC_GENERATION_PROMPT = DEFAULT_PROMPT
NL_QUERY_PROMPT = DEFAULT_PROMPT
```

---

## Agent Core (`backend/app/agent/core.py`)

```python
SYSTEM_PROMPTS = {
    "default": DEFAULT_PROMPT,
    "code":    CODE_SUGGESTION_PROMPT,
    "docs":    DOC_GENERATION_PROMPT,
    "query":   NL_QUERY_PROMPT,
}

def build_agent(
    session_id: str,
    user_token: str,
    user_scopes: list[str],
    mode: str = "default",
) -> CompiledStateGraph:
    system_prompt = SYSTEM_PROMPTS.get(mode, DEFAULT_PROMPT)
    return create_react_agent(
        model=get_llm(streaming=True),
        tools=get_tools(user_token=user_token, user_scopes=user_scopes),
        checkpointer=get_memory(),
        prompt=system_prompt,
    )
```

Unknown `mode` values fall back to `DEFAULT_PROMPT`.

---

## Chat Route (`backend/app/api/routes/chat.py`)

Two new responsibilities before building the agent:

1. **Context injection** — when `context.current_file_path` is set, prepend a
   header (and optional fenced content block) to the user message sent to the LLM.
2. **Retrieval steering** — when `mode="code"` and `context.current_file_content`
   is set, call `retrieve()` with a combined query (`message + file_content`) to
   pre-warm the Redis cache before the agent calls `search_codebase`.

```python
message = request.message

if request.context and request.context.current_file_path:
    file_header = (
        f"[Current file: {request.context.current_file_path}, "
        f"line {request.context.cursor_line}]\n"
    )
    if request.context.current_file_content:
        file_header += f"```\n{request.context.current_file_content}\n```\n"
    message = file_header + "\n" + request.message

if request.mode == "code" and request.context and request.context.current_file_content:
    retrieval_query = f"{request.message}\n{request.context.current_file_content}"
    await retrieve(retrieval_query, scopes=user.scopes)
    # Pre-warms the backend RAG Redis cache (keyed by query+scopes).
    # Note: the agent's search_codebase tool routes through the MCP server
    # and queries Qdrant directly — it does NOT share this cache path.
    # This pre-warm benefits future direct-RAG calls, not the agent tool.
```

**Note:** Cache pre-warming is best-effort — the agent may query with different
terms. SPEC-20 (Embedding Cache) is the appropriate place to make this more
precise.

---

## Testing

### Unit (`tests/unit/test_code_suggestions.py`) — 7 tests, all mocked

| # | Assertion |
|---|-----------|
| 1 | `mode="code"` → `build_agent` receives `CODE_SUGGESTION_PROMPT` |
| 2 | `mode="default"` → `build_agent` receives `DEFAULT_PROMPT` (regression) |
| 3 | `FileContext` validator truncates `current_file_content` at exactly 2000 chars |
| 4 | `current_file_path` + `cursor_line` are prepended to the message |
| 5 | `current_file_content` appears as fenced block in the prepended header |
| 6 | Empty `FileContext` (no path) leaves message unchanged |
| 7 | `retrieve()` called when `mode="code"` + file content present; not called otherwise |

### Integration (`tests/integration/test_code_suggestions_e2e.py`) — 2 tests, `@pytest.mark.integration`

| # | Assertion |
|---|-----------|
| 1 | Query "how does OCR work in paperless" returns response with at least one file path pattern |
| 2 | Cited file paths exist in the indexed Qdrant collection |

---

## Files Created / Modified

```
backend/
├── app/
│   ├── agent/
│   │   ├── core.py         modified — mode param, SYSTEM_PROMPTS dict
│   │   └── prompts.py      modified — DEFAULT_PROMPT rename, 3 new constants
│   ├── api/routes/
│   │   └── chat.py         modified — context injection, retrieval steering
│   └── models/
│       └── chat.py         modified — FileContext + ChatRequest.mode/context
└── tests/
    ├── unit/
    │   └── test_code_suggestions.py    new
    └── integration/
        └── test_code_suggestions_e2e.py  new
```

---

## Out of Scope

- Inline editor UI (SPEC-23)
- Documentation generation (SPEC-14)
- NL database querying (SPEC-15)
- Making cache pre-warming precise (SPEC-20)
