from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


def _qdrant_hit(file_path: str, line_start: int, content: str) -> MagicMock:
    hit = MagicMock()
    hit.payload = {"file_path": file_path, "line_start": line_start, "content": content, "chunk_name": "fn"}
    hit.score = 0.9
    return hit


def _qdrant_response(hits: list) -> MagicMock:
    r = MagicMock()
    r.points = hits
    return r


@pytest.mark.asyncio
async def test_search_codebase_formats_file_and_line(tmp_path: Path) -> None:
    mock_embed = AsyncMock()
    mock_embed.aembed_query = AsyncMock(return_value=[0.1] * 1536)
    mock_qdrant = AsyncMock()
    mock_qdrant.query_points = AsyncMock(
        return_value=_qdrant_response(
            [_qdrant_hit("src/consumer.py", 42, "def consume(): pass")]
        )
    )
    with (
        patch("tools._get_embeddings", return_value=mock_embed),
        patch("tools._get_qdrant", return_value=mock_qdrant),
    ):
        from tools import search_codebase
        result = await search_codebase("document consumer")
    assert "[src/consumer.py:42]" in result
    assert "def consume(): pass" in result


@pytest.mark.asyncio
async def test_search_codebase_no_results_returns_message() -> None:
    mock_embed = AsyncMock()
    mock_embed.aembed_query = AsyncMock(return_value=[0.0] * 1536)
    mock_qdrant = AsyncMock()
    mock_qdrant.query_points = AsyncMock(return_value=_qdrant_response([]))
    with (
        patch("tools._get_embeddings", return_value=mock_embed),
        patch("tools._get_qdrant", return_value=mock_qdrant),
    ):
        from tools import search_codebase
        result = await search_codebase("nothing")
    assert "No results" in result


@pytest.mark.asyncio
async def test_get_file_returns_content(tmp_path: Path) -> None:
    (tmp_path / "hello.py").write_text("print('hi')")
    mock_settings = MagicMock()
    mock_settings.paperless_repo_path = str(tmp_path)
    with patch("tools.get_settings", return_value=mock_settings):
        from tools import get_file
        result = await get_file("hello.py")
    assert "print('hi')" in result


@pytest.mark.asyncio
async def test_get_file_rejects_path_traversal(tmp_path: Path) -> None:
    mock_settings = MagicMock()
    mock_settings.paperless_repo_path = str(tmp_path)
    with patch("tools.get_settings", return_value=mock_settings):
        from tools import get_file
        result = await get_file("../../etc/passwd")
    assert "Error" in result
    assert "traversal" in result.lower()


@pytest.mark.asyncio
async def test_get_file_missing_returns_error(tmp_path: Path) -> None:
    mock_settings = MagicMock()
    mock_settings.paperless_repo_path = str(tmp_path)
    with patch("tools.get_settings", return_value=mock_settings):
        from tools import get_file
        result = await get_file("nonexistent.py")
    assert "Error" in result
    assert "not found" in result.lower()


@pytest.mark.asyncio
async def test_get_file_truncates_large_files(tmp_path: Path) -> None:
    (tmp_path / "big.py").write_text("x" * 10_000)
    mock_settings = MagicMock()
    mock_settings.paperless_repo_path = str(tmp_path)
    with patch("tools.get_settings", return_value=mock_settings):
        from tools import get_file
        result = await get_file("big.py")
    assert "truncated" in result
    assert len(result) < 10_000


@pytest.mark.asyncio
async def test_list_directory_returns_entries(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("")
    (tmp_path / "sub").mkdir()
    mock_settings = MagicMock()
    mock_settings.paperless_repo_path = str(tmp_path)
    with patch("tools.get_settings", return_value=mock_settings):
        from tools import list_directory
        result = await list_directory("")
    assert "[FILE] a.py" in result
    assert "[DIR]  sub" in result


@pytest.mark.asyncio
async def test_list_directory_rejects_traversal(tmp_path: Path) -> None:
    mock_settings = MagicMock()
    mock_settings.paperless_repo_path = str(tmp_path)
    with patch("tools.get_settings", return_value=mock_settings):
        from tools import list_directory
        result = await list_directory("../../etc")
    assert "Error" in result
    assert "traversal" in result.lower()


@pytest.mark.asyncio
async def test_get_symbol_exact_match_returns_result() -> None:
    mock_qdrant = AsyncMock()
    mock_record = MagicMock()
    mock_record.payload = {"file_path": "src/foo.py", "line_start": 10, "content": "def foo(): pass"}
    # scroll returns (list_of_records, next_offset)
    mock_qdrant.scroll = AsyncMock(return_value=([mock_record], None))
    with patch("tools._get_qdrant", return_value=mock_qdrant):
        from tools import get_symbol
        result = await get_symbol("foo")
    assert "[src/foo.py:10]" in result
    assert "def foo(): pass" in result


@pytest.mark.asyncio
async def test_get_symbol_falls_back_to_semantic_when_no_exact_match() -> None:
    mock_embed = AsyncMock()
    mock_embed.aembed_query = AsyncMock(return_value=[0.1] * 1536)
    mock_qdrant = AsyncMock()
    # scroll returns empty — triggers fallback
    mock_qdrant.scroll = AsyncMock(return_value=([], None))
    mock_qdrant.query_points = AsyncMock(
        return_value=_qdrant_response(
            [_qdrant_hit("src/bar.py", 20, "class Bar: pass")]
        )
    )
    with (
        patch("tools._get_qdrant", return_value=mock_qdrant),
        patch("tools._get_embeddings", return_value=mock_embed),
    ):
        from tools import get_symbol
        result = await get_symbol("Bar")
    assert "[src/bar.py:20]" in result
    assert "class Bar: pass" in result
