"""Integration tests for SPEC-13: Context-Aware Code Suggestions.

Prerequisites:
  - Qdrant running with 'codebase' collection indexed (SPEC-04/09)
  - Real Azure OpenAI credentials in .env

Run: cd backend && pytest tests/integration/test_code_suggestions_e2e.py -v -m integration
"""
import re

import pytest


@pytest.mark.integration
async def test_ocr_query_returns_chunks_with_python_file_paths() -> None:
    """RAG retrieval for an OCR query returns chunks citing .py source files."""
    from app.rag.retriever import retrieve

    chunks = await retrieve(
        "how does OCR processing work in paperless-ngx",
        scopes=["codebase:read"],
    )
    assert len(chunks) >= 1, "Expected at least one chunk for OCR query"
    file_paths = [c.file_path for c in chunks]
    assert any(re.search(r"\.py$", fp) for fp in file_paths), (
        f"No .py file paths found in retrieved chunks: {file_paths}"
    )


@pytest.mark.integration
async def test_codebase_chunks_reference_paperless_source_paths() -> None:
    """File paths in retrieved chunks follow the paperless-ngx source structure."""
    from app.rag.retriever import retrieve

    chunks = await retrieve(
        "document consumer pipeline",
        scopes=["codebase:read"],
    )
    assert len(chunks) >= 1, "Expected at least one chunk for consumer query"
    file_paths = [c.file_path for c in chunks]
    assert any("paperless" in fp or "consumer" in fp for fp in file_paths), (
        f"No paperless source paths found in chunks: {file_paths}"
    )
