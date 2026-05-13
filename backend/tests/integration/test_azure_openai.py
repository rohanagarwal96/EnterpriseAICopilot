"""Integration tests for Azure OpenAI LLM and embeddings.

Requires real Azure OpenAI credentials in the repo-root .env:
  AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY,
  AZURE_OPENAI_DEPLOYMENT_NAME, AZURE_OPENAI_EMBEDDING_DEPLOYMENT

Run: pytest backend/tests/integration/test_azure_openai.py -v -m integration
"""
import pytest
from langchain_core.messages import HumanMessage

from app.embeddings import get_embeddings
from app.llm import get_llm


@pytest.mark.integration
def test_llm_invoke_returns_non_empty_response() -> None:
    """Real API call: the LLM returns a non-empty string response."""
    llm = get_llm()
    response = llm.invoke([HumanMessage(content="Reply with a single word: ok")])
    assert response.content
    assert isinstance(response.content, str)
    assert len(response.content.strip()) > 0


@pytest.mark.integration
def test_embeddings_returns_float_list() -> None:
    """Real API call: embed_query returns a non-empty list of floats."""
    embedder = get_embeddings()
    result = embedder.embed_query("test embedding")
    assert isinstance(result, list)
    assert len(result) > 0
    assert all(isinstance(x, float) for x in result)
