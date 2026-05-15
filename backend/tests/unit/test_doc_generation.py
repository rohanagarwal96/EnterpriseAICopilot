"""Tests for SPEC-14: Automated Documentation Generation."""
from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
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


def test_build_doc_prompt_confluence_format_instructs_markdown_output() -> None:
    from app.agent.doc_prompt import build_doc_prompt
    from app.models.docs import DocGenerationRequest

    req = DocGenerationRequest(
        source_code="def foo(): pass",
        format="confluence",
        session_id="s1",
    )
    result = build_doc_prompt(req)
    assert "Markdown" in result or "confluence" in result.lower()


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


# ---------------------------------------------------------------------------
# POST /api/docs/generate route tests
# ---------------------------------------------------------------------------


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:  # type: ignore[misc]
    from app.api.middleware.auth import get_current_user
    from app.main import app
    from app.models.auth import UserContext

    async def _stub_user() -> UserContext:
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

    with patch("app.api.routes.docs_gen.build_agent", return_value=(mock_agent, MagicMock())):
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
        patch("app.api.routes.docs_gen.build_agent", return_value=(mock_agent, MagicMock())),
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
        "app.api.routes.docs_gen.build_agent", return_value=(mock_agent, MagicMock())
    ) as mock_build:
        response = await client.post(
            "/api/docs/generate",
            json={"file_path": "src/foo.py", "session_id": "s2"},
        )

    assert response.status_code == 200
    _, kwargs = mock_build.call_args
    assert kwargs["mode"] == "docs"
