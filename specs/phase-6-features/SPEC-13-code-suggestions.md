# SPEC-13: Context-Aware Code Suggestions

## Goal
Implement the code suggestion feature — the copilot's ability to suggest
relevant code completions, patterns, and implementations grounded in the
paperless-ngx codebase. This wires the RAG retriever and codebase MCP tool
into a dedicated agent flow and exposes it through the `/api/chat` endpoint
with a `mode: "code"` flag.

## Dependencies
- SPEC-08 (agent core)
- SPEC-09 (RAG retriever)
- SPEC-10 (codebase MCP server)
- SPEC-16, 17, 18 (auth and permission-scoped retrieval)

## Scope
- Code suggestion prompt template in `backend/app/agent/prompts.py`
- `mode: "code"` routing in the chat endpoint — selects code-specific system prompt and tools
- Context injection: relevant codebase chunks prepended to the agent's context window
- Structured output: suggestions formatted with file path attribution
- `POST /api/chat` updated to accept optional `context` field (current file content + cursor position)

## Out of Scope
- Inline editor UI (SPEC-23)
- Documentation generation (SPEC-14)
- NL database querying (SPEC-15)

## Acceptance Criteria
1. `POST /api/chat` with `{"message": "how does the document consumer work?", "mode": "code", "session_id": "..."}` returns a grounded response citing specific files
2. Response includes at least one file path attribution (e.g. `src/paperless/consumer.py:42`)
3. Passing `"context": {"current_file": "...", "cursor_line": 42}` influences which chunks are retrieved
4. The agent uses `search_codebase` tool before answering (verifiable via LangSmith trace)
5. Responses do not invent functions that don't exist in the indexed codebase
6. `pytest tests/unit/test_code_suggestions.py -v` passes

## Technical Design

### Code Suggestion System Prompt
```
You are a code suggestion assistant with access to the paperless-ngx codebase.

When asked about code:
1. ALWAYS call search_codebase first to find relevant implementations
2. Base your suggestions on actual code found in the codebase
3. Cite file paths and line numbers for every code reference
4. If the codebase doesn't contain relevant code, say so clearly

Format code suggestions as:
- Explanation of the pattern
- Code block with the suggestion
- Source: <file_path>:<line_start>-<line_end>
```

### Mode Routing
```python
# In app/agent/core.py
SYSTEM_PROMPTS = {
    "code": CODE_SUGGESTION_PROMPT,
    "docs": DOC_GENERATION_PROMPT,     # SPEC-14
    "query": NL_QUERY_PROMPT,          # SPEC-15
    "default": DEFAULT_PROMPT,
}

def build_agent(session_id, user_token, user_scopes, mode="default"):
    system_prompt = SYSTEM_PROMPTS.get(mode, SYSTEM_PROMPTS["default"])
    ...
```

### Context Injection
If `context.current_file` is provided in the request, prepend a summary to
the user message:
```python
if request.context and request.context.current_file:
    message = (
        f"[Current file: {request.context.current_file_path}, "
        f"line {request.context.cursor_line}]\n\n"
        f"{request.message}"
    )
```

This gives the agent (and retriever) context for more relevant chunk retrieval.

### Updated ChatRequest model
```python
class FileContext(BaseModel):
    current_file_path: str = ""
    current_file_content: str = ""   # truncated to 2000 chars
    cursor_line: int = 0

class ChatRequest(BaseModel):
    message: str
    session_id: str
    mode: Literal["default", "code", "docs", "query"] = "default"
    context: FileContext | None = None
```

## Test Plan

`tests/unit/test_code_suggestions.py`:
- Assert `mode: "code"` selects the code suggestion system prompt
- Assert file context is prepended to the user message
- Assert `search_codebase` is called when mode is "code" (mocked agent)
- Assert response includes file path attribution format

`tests/integration/test_code_suggestions_e2e.py`:
- Assert end-to-end query "how does OCR work in paperless" returns grounded response
- Assert cited files exist in the indexed codebase
- Mark `@pytest.mark.integration`

## Files Created / Modified
```
backend/
├── app/
│   ├── agent/
│   │   ├── core.py         (updated — mode routing, FileContext injection)
│   │   └── prompts.py      (updated — CODE_SUGGESTION_PROMPT added)
│   └── api/
│       └── routes/
│           └── chat.py     (updated — FileContext in ChatRequest, mode param)
└── tests/
    ├── unit/
    │   └── test_code_suggestions.py    (new)
    └── integration/
        └── test_code_suggestions_e2e.py (new)
```
