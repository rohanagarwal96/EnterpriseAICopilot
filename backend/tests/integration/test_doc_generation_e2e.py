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
