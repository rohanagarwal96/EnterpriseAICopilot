# SPEC-14 Automated Documentation Generation — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the `/api/docs/generate` 501 stub with a working endpoint that uses the LangGraph ReAct agent in `mode="docs"` to produce docstrings, Markdown pages, or Confluence storage HTML for any paperless-ngx file, symbol, or inline source snippet.

**Architecture:** `DocGenerationRequest` carries the target (file_path+symbol or source_code) and format. The route calls `build_doc_prompt` to assemble the agent message, calls `agent.ainvoke` (non-streaming), extracts the last `AIMessage.content`, and converts to Confluence HTML post-agent if requested. `DOC_GENERATION_PROMPT` in `prompts.py` replaces the SPEC-13 placeholder.

**Tech Stack:** FastAPI, Pydantic v2 `model_validator`, LangGraph `create_react_agent` / `ainvoke`, `langchain_core.messages.AIMessage`, `md2cf` + `mistune` for Confluence conversion, pytest with `AsyncMock`.

---

## File Map

| Action | Path | Responsibility |
|--------|------|----------------|
| Create | `backend/app/models/docs.py` | `DocGenerationRequest` with model_validator |
| Modify | `backend/app/agent/prompts.py` | Replace placeholder `DOC_GENERATION_PROMPT` |
| Create | `backend/app/agent/doc_prompt.py` | `build_doc_prompt` + `_format_instructions` |
| Modify | `backend/requirements.txt` | Add `md2cf`, `mistune` |
| Create | `backend/app/utils/__init__.py` | Empty package marker |
| Create | `backend/app/utils/md_to_confluence.py` | Confluence converter (dup of data-import/) |
| Modify | `backend/app/api/routes/docs_gen.py` | Replace 501 stub with real endpoint |
| Create | `backend/tests/unit/test_doc_generation.py` | 15 unit tests (built incrementally) |
| Create | `backend/tests/integration/test_doc_generation_e2e.py` | 2 integration tests |

---

## Task 1: Create the spec branch

**Files:** none (git only)

- [ ] **Step 1: Create branch from main**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
git checkout main
git pull origin main
git checkout -b spec/14-doc-generation
```

Expected: `Switched to a new branch 'spec/14-doc-generation'`

---

## Task 2: DocGenerationRequest model (TDD)

**Files:**
- Create: `backend/app/models/docs.py`
- Create: `backend/tests/unit/test_doc_generation.py`

- [ ] **Step 1: Write failing tests**

Create `backend/tests/unit/test_doc_generation.py`:

```python
"""Tests for SPEC-14: Automated Documentation Generation."""
from collections.abc import AsyncGenerator

import pytest
from pydantic import ValidationError


# ---------------------------------------------------------------------------
# DocGenerationRequest model tests
# ---------------------------------------------------------------------------

def test_doc_generation_request_raises_without_file_or_source() -> None:
    from app.models.docs import DocGenerationRequest

    with pytest.raises(ValidationError):
        DocGenerationRequest(session_id="s1")


def test_doc_generation_request_valid_with_source_code_only() -> None:
    from app.models.docs import DocGenerationRequest

    req = DocGenerationRequest(source_code="def foo(): pass", session_id="s1")
    assert req.source_code == "def foo(): pass"
    assert req.format == "docstring"


def test_doc_generation_request_valid_with_file_path_only() -> None:
    from app.models.docs import DocGenerationRequest

    req = DocGenerationRequest(file_path="src/foo.py", session_id="s1")
    assert req.file_path == "src/foo.py"
    assert req.symbol is None
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
cd backend
pytest tests/unit/test_doc_generation.py -v
```

Expected: `ImportError: cannot import name 'DocGenerationRequest' from 'app.models.docs'`

- [ ] **Step 3: Implement DocGenerationRequest**

Create `backend/app/models/docs.py`:

```python
"""Pydantic models for the documentation generation endpoint."""
from typing import Literal

from pydantic import BaseModel, model_validator


class DocGenerationRequest(BaseModel):
    """Request body for POST /api/docs/generate."""

    file_path: str | None = None
    symbol: str | None = None
    source_code: str | None = None
    format: Literal["docstring", "markdown", "confluence"] = "docstring"
    session_id: str

    @model_validator(mode="after")
    def requires_file_path_or_source_code(self) -> "DocGenerationRequest":
        if not self.file_path and not self.source_code:
            raise ValueError("Provide file_path or source_code")
        return self
```

- [ ] **Step 4: Run tests — verify they pass**

```bash
pytest tests/unit/test_doc_generation.py -v
```

Expected: `3 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/app/models/docs.py backend/tests/unit/test_doc_generation.py
git commit -m "[SPEC-14] add DocGenerationRequest model with file_path/source_code validator

- Literal format enum: docstring/markdown/confluence (default docstring)
- model_validator raises ValueError if both file_path and source_code are absent
- Pydantic returns 422 automatically when validation fails
- 3 unit tests passing"
```

---

## Task 3: DOC_GENERATION_PROMPT + build_doc_prompt helper (TDD)

**Files:**
- Modify: `backend/app/agent/prompts.py`
- Create: `backend/app/agent/doc_prompt.py`
- Modify: `backend/tests/unit/test_doc_generation.py` (append tests)

- [ ] **Step 1: Append failing prompt tests**

Add to the bottom of `backend/tests/unit/test_doc_generation.py`:

```python
# ---------------------------------------------------------------------------
# DOC_GENERATION_PROMPT + build_doc_prompt tests
# ---------------------------------------------------------------------------

def test_doc_generation_prompt_instructs_get_file() -> None:
    from app.agent.prompts import DOC_GENERATION_PROMPT

    assert "get_file" in DOC_GENERATION_PROMPT


def test_build_doc_prompt_includes_file_path_and_symbol() -> None:
    from app.agent.doc_prompt import build_doc_prompt
    from app.models.docs import DocGenerationRequest

    req = DocGenerationRequest(
        file_path="src/paperless/consumer.py",
        symbol="DocumentConsumer",
        session_id="s1",
    )
    result = build_doc_prompt(req)
    assert "src/paperless/consumer.py" in result
    assert "DocumentConsumer" in result


def test_build_doc_prompt_includes_source_code_block() -> None:
    from app.agent.doc_prompt import build_doc_prompt
    from app.models.docs import DocGenerationRequest

    req = DocGenerationRequest(
        source_code="def consume(doc): return doc.process()",
        session_id="s1",
    )
    result = build_doc_prompt(req)
    assert "def consume(doc): return doc.process()" in result
    assert "```" in result


def test_build_doc_prompt_docstring_format_instructs_triple_quotes() -> None:
    from app.agent.doc_prompt import build_doc_prompt
    from app.models.docs import DocGenerationRequest

    req = DocGenerationRequest(
        source_code="def foo(): pass",
        format="docstring",
        session_id="s1",
    )
    result = build_doc_prompt(req)
    assert "triple-quotes" in result.lower() or '"""' in result


def test_build_doc_prompt_markdown_format_instructs_sections() -> None:
    from app.agent.doc_prompt import build_doc_prompt
    from app.models.docs import DocGenerationRequest

    req = DocGenerationRequest(
        source_code="def foo(): pass",
        format="markdown",
        session_id="s1",
    )
    result = build_doc_prompt(req)
    assert "## Parameters" in result
```

- [ ] **Step 2: Run the new tests — verify they fail**

```bash
pytest tests/unit/test_doc_generation.py \
    ::test_doc_generation_prompt_instructs_get_file \
    ::test_build_doc_prompt_includes_file_path_and_symbol \
    -v
```

Expected: `test_doc_generation_prompt_instructs_get_file` fails because `DOC_GENERATION_PROMPT` is currently `DEFAULT_PROMPT` (no "get_file" text); `test_build_doc_prompt_*` fail with `ImportError: cannot import name 'build_doc_prompt'`

- [ ] **Step 3: Update DOC_GENERATION_PROMPT in prompts.py**

In `backend/app/agent/prompts.py`, replace the placeholder line:

Old:
```python
# Placeholders — replaced by SPEC-14 and SPEC-15 respectively
DOC_GENERATION_PROMPT = DEFAULT_PROMPT
NL_QUERY_PROMPT = DEFAULT_PROMPT
```

New:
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

# Placeholder — replaced by SPEC-15
NL_QUERY_PROMPT = DEFAULT_PROMPT
```

- [ ] **Step 4: Create doc_prompt.py**

Create `backend/app/agent/doc_prompt.py`:

```python
"""Helper to build the documentation generation agent prompt."""
from app.models.docs import DocGenerationRequest


def build_doc_prompt(request: DocGenerationRequest) -> str:
    """Build the user message for the documentation generation agent.

    Args:
        request: The documentation generation request.

    Returns:
        A formatted prompt string ready to be used as a HumanMessage.
    """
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
        return 'Wrap output in triple-quotes ("""). Follow Google docstring style.'
    if fmt == "markdown":
        return (
            "Output a Markdown page with "
            "## Parameters, ## Returns, ## Example sections."
        )
    return (
        "Output Markdown — it will be converted to Confluence storage format automatically."
    )
```

- [ ] **Step 5: Run all unit tests — verify new tests pass and no regressions**

```bash
pytest tests/unit/ -v
```

Expected: all existing tests pass + 5 new prompt/helper tests pass

- [ ] **Step 6: Commit**

```bash
git add backend/app/agent/prompts.py backend/app/agent/doc_prompt.py \
        backend/tests/unit/test_doc_generation.py
git commit -m "[SPEC-14] add DOC_GENERATION_PROMPT and build_doc_prompt helper

- DOC_GENERATION_PROMPT: instructs get_file first, search_codebase for context
- build_doc_prompt: assembles agent message from file_path/symbol/source_code
- _format_instructions: returns format-specific output rules
- 5 new tests passing"
```

---

## Task 4: Confluence converter utility (TDD)

**Files:**
- Modify: `backend/requirements.txt`
- Create: `backend/app/utils/__init__.py`
- Create: `backend/app/utils/md_to_confluence.py`
- Modify: `backend/tests/unit/test_doc_generation.py` (append tests)

- [ ] **Step 1: Add md2cf and mistune to requirements.txt**

Add to the end of `backend/requirements.txt`:

```
md2cf>=2.4.0
mistune>=2.0.0
```

- [ ] **Step 2: Install the new dependencies**

```bash
cd backend
pip install "md2cf>=2.4.0" "mistune>=2.0.0"
```

Expected: both packages install without error

- [ ] **Step 3: Append failing converter tests**

Add to the bottom of `backend/tests/unit/test_doc_generation.py`:

```python
# ---------------------------------------------------------------------------
# Confluence converter tests
# ---------------------------------------------------------------------------

def test_md_to_confluence_converts_heading() -> None:
    from app.utils.md_to_confluence import convert

    result = convert("# Hello World")
    assert "Hello World" in result
    assert "<" in result  # Confluence storage format contains XML/HTML tags


def test_md_to_confluence_returns_empty_string_for_empty_input() -> None:
    from app.utils.md_to_confluence import convert

    result = convert("")
    assert result == ""
```

- [ ] **Step 4: Run the new tests — verify they fail**

```bash
pytest tests/unit/test_doc_generation.py \
    ::test_md_to_confluence_converts_heading \
    ::test_md_to_confluence_returns_empty_string_for_empty_input \
    -v
```

Expected: `ImportError: cannot import name 'convert' from 'app.utils.md_to_confluence'` (file doesn't exist yet)

- [ ] **Step 5: Create the utils package and converter**

Create `backend/app/utils/__init__.py` (empty file).

Create `backend/app/utils/md_to_confluence.py`:

```python
"""Convert Markdown to Confluence storage format using md2cf."""
import mistune
from md2cf.confluence_renderer import ConfluenceRenderer

_renderer = ConfluenceRenderer()
_md = mistune.Markdown(renderer=_renderer)


def convert(markdown_text: str) -> str:
    """Return Confluence storage format HTML from a Markdown string.

    Args:
        markdown_text: A string containing Markdown-formatted content.

    Returns:
        A string containing Confluence storage format XML/HTML suitable
        for use with the Confluence REST API ``storage`` representation.
    """
    _renderer.reinit()
    return _md(markdown_text) or ""
```

- [ ] **Step 6: Run all unit tests — verify new tests pass**

```bash
pytest tests/unit/ -v
```

Expected: all existing tests pass + 2 new converter tests pass

- [ ] **Step 7: Commit**

```bash
git add backend/requirements.txt backend/app/utils/__init__.py \
        backend/app/utils/md_to_confluence.py \
        backend/tests/unit/test_doc_generation.py
git commit -m "[SPEC-14] add Confluence converter utility + md2cf dependency

- app/utils/md_to_confluence.py: ConfluenceRenderer wrapper (duplicated from data-import/)
- requirements.txt: md2cf>=2.4.0, mistune>=2.0.0
- 2 converter tests passing"
```

---

## Task 5: Docs endpoint — replace 501 stub (TDD)

**Files:**
- Modify: `backend/app/api/routes/docs_gen.py`
- Modify: `backend/tests/unit/test_doc_generation.py` (append route tests)

- [ ] **Step 1: Add httpx import to top of test file**

Open `backend/tests/unit/test_doc_generation.py` and add this import after the `from collections.abc import AsyncGenerator` line at the top:

```python
from httpx import ASGITransport, AsyncClient
```

The top of the file should now read:

```python
"""Tests for SPEC-14: Automated Documentation Generation."""
from collections.abc import AsyncGenerator

from httpx import ASGITransport, AsyncClient

import pytest
from pydantic import ValidationError
```

- [ ] **Step 2: Append failing route tests**

Add to the bottom of `backend/tests/unit/test_doc_generation.py`:

```python
# ---------------------------------------------------------------------------
# POST /api/docs/generate route tests
# ---------------------------------------------------------------------------


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:  # type: ignore[misc]
    from app.api.middleware.auth import get_current_user
    from app.main import app
    from app.models.auth import UserContext

    def _stub_user() -> UserContext:
        return UserContext(
            user_id="test-user",
            scopes=["codebase:read", "confluence:read", "jira:read"],
            raw_token="test-token",
        )

    app.dependency_overrides[get_current_user] = _stub_user
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.pop(get_current_user, None)


async def test_docs_generate_returns_documentation(client: AsyncClient) -> None:
    from unittest.mock import AsyncMock, MagicMock, patch

    from langchain_core.messages import AIMessage

    mock_agent = MagicMock()
    mock_agent.ainvoke = AsyncMock(
        return_value={"messages": [AIMessage(content='"""Sample docstring."""')]}
    )

    with patch("app.api.routes.docs_gen.build_agent", return_value=mock_agent):
        response = await client.post(
            "/api/docs/generate",
            json={"file_path": "src/foo.py", "session_id": "s1"},
        )

    assert response.status_code == 200
    assert response.json()["documentation"] == '"""Sample docstring."""'


async def test_docs_generate_missing_file_and_source_returns_422(
    client: AsyncClient,
) -> None:
    response = await client.post(
        "/api/docs/generate",
        json={"session_id": "s1"},
    )
    assert response.status_code == 422


async def test_docs_generate_without_auth_returns_401() -> None:
    from app.main import app

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as unauthenticated:
        response = await unauthenticated.post(
            "/api/docs/generate",
            json={"file_path": "src/foo.py", "session_id": "s1"},
        )
    assert response.status_code == 401


async def test_docs_generate_confluence_format_converts_markdown(
    client: AsyncClient,
) -> None:
    from unittest.mock import AsyncMock, MagicMock, patch

    from langchain_core.messages import AIMessage

    mock_agent = MagicMock()
    mock_agent.ainvoke = AsyncMock(
        return_value={"messages": [AIMessage(content="# Title\n\nBody.")]}
    )

    with (
        patch("app.api.routes.docs_gen.build_agent", return_value=mock_agent),
        patch(
            "app.api.routes.docs_gen.md_to_confluence",
            return_value="<h1>Title</h1>",
        ) as mock_convert,
    ):
        response = await client.post(
            "/api/docs/generate",
            json={
                "file_path": "src/foo.py",
                "session_id": "s1",
                "format": "confluence",
            },
        )

    mock_convert.assert_called_once_with("# Title\n\nBody.")
    assert response.json()["documentation"] == "<h1>Title</h1>"


async def test_docs_generate_uses_docs_mode(client: AsyncClient) -> None:
    from unittest.mock import AsyncMock, MagicMock, patch

    from langchain_core.messages import AIMessage

    mock_agent = MagicMock()
    mock_agent.ainvoke = AsyncMock(
        return_value={"messages": [AIMessage(content="docs output")]}
    )

    with patch(
        "app.api.routes.docs_gen.build_agent", return_value=mock_agent
    ) as mock_build:
        await client.post(
            "/api/docs/generate",
            json={"file_path": "src/foo.py", "session_id": "s2"},
        )

    _, kwargs = mock_build.call_args
    assert kwargs["mode"] == "docs"
```

- [ ] **Step 3: Run the new tests — verify they fail**

```bash
pytest tests/unit/test_doc_generation.py -k "test_docs_generate" -v
```

Expected: tests fail because `docs_gen.py` still returns a 501 stub

- [ ] **Step 4: Replace the 501 stub in docs_gen.py**

Replace `backend/app/api/routes/docs_gen.py` entirely:

```python
"""Documentation generation endpoint."""
from fastapi import APIRouter
from langchain_core.messages import AIMessage, HumanMessage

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
        (
            m.content
            for m in reversed(result["messages"])
            if isinstance(m, AIMessage)
        ),
        "",
    )
    if request.format == "confluence":
        documentation = md_to_confluence(documentation)
    return {"documentation": documentation}
```

- [ ] **Step 5: Run all unit tests — verify all pass**

```bash
pytest tests/unit/ -v
```

Expected: all existing tests pass + 5 new route tests pass.
Total in `test_doc_generation.py` should be 15 tests: 3 model + 5 prompt/helper + 2 converter + 5 route.

- [ ] **Step 6: Commit**

```bash
git add backend/app/api/routes/docs_gen.py \
        backend/tests/unit/test_doc_generation.py
git commit -m "[SPEC-14] replace 501 stub with working docs generation endpoint

- agent.ainvoke in mode=docs; extract last AIMessage.content
- Confluence conversion post-ainvoke (agent always produces Markdown)
- Auth enforced via CurrentUser dependency (401 without token)
- 422 for missing file_path and source_code (Pydantic model_validator)
- 5 new route tests passing; all existing tests unaffected"
```

---

## Task 6: Integration tests

**Files:**
- Create: `backend/tests/integration/test_doc_generation_e2e.py`

- [ ] **Step 1: Create integration test file**

Create `backend/tests/integration/test_doc_generation_e2e.py`:

```python
"""Integration tests for SPEC-14: Automated Documentation Generation.

Prerequisites:
  - Real Azure OpenAI credentials in .env

Run: cd backend && pytest tests/integration/test_doc_generation_e2e.py -v -m integration
"""
import pytest


@pytest.mark.integration
async def test_docstring_generation_contains_docstring_structure() -> None:
    """Docstring generation for a known source snippet includes Args or Returns."""
    from langchain_core.messages import AIMessage, HumanMessage

    from app.agent.core import build_agent
    from app.agent.doc_prompt import build_doc_prompt
    from app.models.docs import DocGenerationRequest

    request = DocGenerationRequest(
        source_code=(
            "def run_consumer(document_path: str, mime_type: str) -> dict:\n"
            "    \"\"\"Run the document consumer.\"\"\"\n"
            "    return {}\n"
        ),
        format="docstring",
        session_id="integration-doc-test-1",
    )
    agent = build_agent(
        request.session_id,
        user_token="integration-test-token",
        user_scopes=["codebase:read"],
        mode="docs",
    )
    config = {"configurable": {"thread_id": request.session_id}}
    result = await agent.ainvoke(
        {"messages": [HumanMessage(content=build_doc_prompt(request))]},
        config=config,
    )
    documentation = next(
        (
            m.content
            for m in reversed(result["messages"])
            if isinstance(m, AIMessage)
        ),
        "",
    )
    assert (
        "Args" in documentation
        or "Returns" in documentation
        or '"""' in documentation
    ), f"Expected docstring structure, got: {documentation[:200]}"


@pytest.mark.integration
async def test_generated_documentation_references_symbol_name() -> None:
    """Generated docs mention the symbol name from the request."""
    from langchain_core.messages import AIMessage, HumanMessage

    from app.agent.core import build_agent
    from app.agent.doc_prompt import build_doc_prompt
    from app.models.docs import DocGenerationRequest

    request = DocGenerationRequest(
        source_code=(
            "class DocumentConsumer:\n"
            "    def consume(self, path: str) -> None:\n"
            "        pass\n"
        ),
        symbol="DocumentConsumer",
        format="docstring",
        session_id="integration-doc-test-2",
    )
    agent = build_agent(
        request.session_id,
        user_token="integration-test-token",
        user_scopes=["codebase:read"],
        mode="docs",
    )
    config = {"configurable": {"thread_id": request.session_id}}
    result = await agent.ainvoke(
        {"messages": [HumanMessage(content=build_doc_prompt(request))]},
        config=config,
    )
    documentation = next(
        (
            m.content
            for m in reversed(result["messages"])
            if isinstance(m, AIMessage)
        ),
        "",
    )
    assert "DocumentConsumer" in documentation, (
        f"Expected 'DocumentConsumer' in output, got: {documentation[:200]}"
    )
```

- [ ] **Step 2: Verify integration tests are not collected in unit run**

```bash
pytest tests/unit/ --collect-only -q 2>&1 | grep "test_doc_generation_e2e" || echo "Not in unit run — correct"
```

Expected: `Not in unit run — correct`

- [ ] **Step 3: Commit**

```bash
git add backend/tests/integration/test_doc_generation_e2e.py
git commit -m "[SPEC-14] add integration tests for documentation generation

- test_docstring_generation_contains_docstring_structure: checks Args/Returns/triple-quotes
- test_generated_documentation_references_symbol_name: checks symbol appears in output
- Both @pytest.mark.integration; skipped in unit runs"
```

---

## Task 7: Pre-merge check + merge + README

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Run the full backend unit test suite**

```bash
cd backend
pytest tests/unit/ -v --cov=app --cov-report=term-missing
```

Expected: all tests pass (0 failures), coverage > 70% for new code in:
- `backend/app/models/docs.py`
- `backend/app/agent/doc_prompt.py`
- `backend/app/agent/prompts.py`
- `backend/app/utils/md_to_confluence.py`
- `backend/app/api/routes/docs_gen.py`

- [ ] **Step 2: Run the pre-merge check**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
bash scripts/pre-merge-check.sh
```

Expected: exit 0. Fix any failures before continuing.

- [ ] **Step 3: Merge spec branch to main**

```bash
git checkout main
git merge spec/14-doc-generation
```

- [ ] **Step 4: Update README.md — mark SPEC-14 complete**

In `README.md`, change the SPEC-14 row from:
```
| SPEC-14 | Automated Documentation Generation | spec/14-doc-generation | ⏳ Not Started |
```
to:
```
| SPEC-14 | Automated Documentation Generation | spec/14-doc-generation | ✅ Complete |
```

- [ ] **Step 5: Append changelog entry**

Add to the bottom of the Changelog section in `README.md`:

```markdown
### SPEC-14 — Automated Documentation Generation (merged: 2026-05-14)
- Added DocGenerationRequest model (file_path+symbol or source_code, format enum, model_validator)
- Added DOC_GENERATION_PROMPT (instructs get_file first, search_codebase for related code)
- Added build_doc_prompt helper + _format_instructions (docstring/markdown/confluence rules)
- Added backend/app/utils/md_to_confluence.py (Confluence storage format converter)
- Replaced /api/docs/generate 501 stub: ainvoke in mode=docs, extract last AIMessage, convert if confluence
- Tests: 15 unit tests + 2 integration tests
```

- [ ] **Step 6: Commit README**

```bash
git add README.md
git commit -m "[SPEC-14] update README: mark complete, add changelog entry"
```

- [ ] **Step 7: Smoke test — verify acceptance criteria**

```bash
TOKEN="<your-dev-token>"
curl -s -X POST http://localhost:8000/api/docs/generate \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "source_code": "def consume(path: str, mime: str) -> dict:\n    return {}",
    "symbol": "consume",
    "format": "docstring",
    "session_id": "smoke-doc-1"
  }' | python -m json.tool
```

Expected: JSON response `{"documentation": "\"\"\"...Args:...Returns:...\"\"\""}`

Also verify auth check:
```bash
curl -s -X POST http://localhost:8000/api/docs/generate \
  -H "Content-Type: application/json" \
  -d '{"source_code": "def foo(): pass", "session_id": "s1"}' | python -m json.tool
```

Expected: `{"detail": {"error": "missing_token", ...}}` with status 401
