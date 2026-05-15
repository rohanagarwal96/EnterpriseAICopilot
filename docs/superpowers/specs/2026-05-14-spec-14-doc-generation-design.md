# SPEC-14 Design: Automated Documentation Generation

**Date:** 2026-05-14
**Spec:** SPEC-14
**Status:** Approved

---

## Goal

Expose a dedicated `POST /api/docs/generate` endpoint that uses the LangGraph
ReAct agent in `mode="docs"` to produce structured docstrings, Markdown pages,
or Confluence storage format HTML for a given file, symbol, or inline source
snippet from the paperless-ngx codebase.

---

## Approach

Approach A: `agent.ainvoke` + extract last AI message. The route calls the full
ReAct agent (so it can call `get_file` and `search_codebase`), then extracts the
final `AIMessage.content` as the documentation string. Confluence format
conversion happens post-agent in the route handler — the agent always produces
Markdown.

---

## Data Model (`backend/app/models/docs.py` — new)

```python
class DocGenerationRequest(BaseModel):
    file_path: str | None = None      # relative path in paperless-ngx repo
    symbol: str | None = None         # class/function name to document
    source_code: str | None = None    # direct source input (alternative to file_path)
    format: Literal["docstring", "markdown", "confluence"] = "docstring"
    session_id: str

    @model_validator(mode="after")
    def requires_file_path_or_source_code(self) -> "DocGenerationRequest":
        if not self.file_path and not self.source_code:
            raise ValueError("Provide file_path or source_code")
        return self
```

Validation is in the model (not the route), so an invalid request returns 422
automatically before any application code runs.

---

## Prompt Layer

### `backend/app/agent/prompts.py` — update `DOC_GENERATION_PROMPT`

Replace the current placeholder `DOC_GENERATION_PROMPT = DEFAULT_PROMPT` with:

```python
DOC_GENERATION_PROMPT = """You are a technical documentation writer with access \
to the paperless-ngx codebase.

When generating documentation:
1. If a file_path is provided, call get_file first to fetch the source
2. Use search_codebase to find callers and related code when relevant
3. Document every parameter with its type and purpose
4. Document return values and raised exceptions
5. Include a brief usage example for non-trivial functions
6. Output ONLY the documentation — no explanation or preamble

Format rules are specified in the user message.
"""
```

### `backend/app/agent/doc_prompt.py` — new helper

Builds the user-facing message the agent receives:

```python
from app.models.docs import DocGenerationRequest


def build_doc_prompt(request: DocGenerationRequest) -> str:
    parts = [f"Generate {request.format} documentation."]
    if request.file_path:
        parts.append(f"File: {request.file_path}")
    if request.symbol:
        parts.append(
            f"Symbol: {request.symbol} (document only this class/function)"
        )
    if request.source_code:
        parts.append(f"Source code:\n```\n{request.source_code}\n```")
    parts.append(_format_instructions(request.format))
    return "\n".join(parts)


def _format_instructions(fmt: str) -> str:
    if fmt == "docstring":
        return "Wrap output in triple-quotes. Follow Google docstring style."
    if fmt == "markdown":
        return (
            "Output a Markdown page with "
            "## Parameters, ## Returns, ## Example sections."
        )
    # confluence: agent produces Markdown; route converts it
    return "Output Markdown — it will be converted to Confluence storage format automatically."
```

The agent always produces Markdown for `confluence` format; the route converts
it after `ainvoke` returns. This keeps the agent ignorant of Confluence syntax.

---

## Endpoint (`backend/app/api/routes/docs_gen.py` — replaces 501 stub)

```python
"""Documentation generation endpoint."""
from langchain_core.messages import AIMessage, HumanMessage
from fastapi import APIRouter
from app.agent.core import build_agent
from app.agent.doc_prompt import build_doc_prompt
from app.api.deps import CurrentUser
from app.models.auth import UserContext
from app.models.docs import DocGenerationRequest
from app.utils.md_to_confluence import convert as md_to_confluence

router = APIRouter(tags=["docs"])


@router.post("/docs/generate")
async def generate_docs(
    request: DocGenerationRequest,
    user: UserContext = CurrentUser,
) -> dict[str, str]:
    """Generate documentation for a file, symbol, or inline source."""
    agent = build_agent(
        request.session_id,
        user_token=user.raw_token,
        user_scopes=user.scopes,
        mode="docs",
    )
    config = {"configurable": {"thread_id": request.session_id}}
    result = await agent.ainvoke(
        {"messages": [HumanMessage(content=build_doc_prompt(request))]},
        config=config,
    )
    documentation = next(
        (m.content for m in reversed(result["messages"]) if isinstance(m, AIMessage)),
        "",
    )
    if request.format == "confluence":
        documentation = md_to_confluence(documentation)
    return {"documentation": documentation}
```

---

## Confluence Converter Utility (`backend/app/utils/md_to_confluence.py` — new)

Duplicated from `data-import/md_to_confluence.py`. The two services are
independent; duplication is correct here.

```python
"""Convert Markdown to Confluence storage format using md2cf."""
import mistune
from md2cf.confluence_renderer import ConfluenceRenderer

_renderer = ConfluenceRenderer()
_md = mistune.Markdown(renderer=_renderer)


def convert(markdown_text: str) -> str:
    """Return Confluence storage format HTML from a Markdown string."""
    _renderer.reinit()
    return _md(markdown_text) or ""
```

`md2cf` and `mistune` must be added to `backend/requirements.txt`.
`backend/app/utils/__init__.py` must be created (empty).

---

## Testing

### Unit (`tests/unit/test_doc_generation.py`) — 10 tests, all mocked

| # | Assertion |
|---|-----------|
| 1 | `DocGenerationRequest` with no `file_path` and no `source_code` raises `ValidationError` |
| 2 | `DocGenerationRequest` with `source_code` only is valid |
| 3 | `DocGenerationRequest` with `file_path` only is valid |
| 4 | `build_doc_prompt` includes file path and symbol in output when both provided |
| 5 | `build_doc_prompt` includes `source_code` block when `source_code` provided |
| 6 | `build_doc_prompt` includes Google docstring instruction for `format="docstring"` |
| 7 | `build_doc_prompt` includes `## Parameters` instruction for `format="markdown"` |
| 8 | `POST /api/docs/generate` with valid request returns `{"documentation": ...}` (mocked agent) |
| 9 | `POST /api/docs/generate` without auth returns 401 |
| 10 | `confluence` format response passes through `md_to_confluence` converter (mocked) |

### Integration (`tests/integration/test_doc_generation_e2e.py`) — 2 tests, `@pytest.mark.integration`

| # | Assertion |
|---|-----------|
| 1 | Generate docstring for a known paperless-ngx function; output contains `Args:` or `Returns:` |
| 2 | Generated output references the symbol name provided |

---

## Files Created / Modified

```
backend/
├── app/
│   ├── agent/
│   │   ├── prompts.py          modified — DOC_GENERATION_PROMPT replaced
│   │   └── doc_prompt.py       new — build_doc_prompt + _format_instructions
│   ├── api/routes/
│   │   └── docs_gen.py         modified — replaces 501 stub
│   ├── models/
│   │   └── docs.py             new — DocGenerationRequest
│   └── utils/
│       ├── __init__.py         new — empty
│       └── md_to_confluence.py new — converter (duplicated from data-import/)
├── requirements.txt            modified — add md2cf, mistune
└── tests/
    ├── unit/
    │   └── test_doc_generation.py      new — 10 unit tests
    └── integration/
        └── test_doc_generation_e2e.py  new — 2 integration tests
```

---

## Out of Scope

- Writing generated docs back to Confluence (future feature)
- Streaming the documentation response
- Symbol extraction via AST (LLM finds the symbol in the full file)
- Code suggestion (SPEC-13)
- NL querying (SPEC-15)
