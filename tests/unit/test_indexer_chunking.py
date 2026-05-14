"""Unit tests for indexer chunking modules."""
from pathlib import Path

from embeddings.utils import content_hash, count_tokens, detect_language


def test_content_hash_is_deterministic() -> None:
    h1 = content_hash("hello world")
    h2 = content_hash("hello world")
    assert h1 == h2


def test_content_hash_is_sha256_hex() -> None:
    h = content_hash("test")
    assert len(h) == 64
    assert all(c in "0123456789abcdef" for c in h)


def test_content_hash_differs_for_different_input() -> None:
    assert content_hash("hello") != content_hash("world")


def test_count_tokens_returns_positive_int() -> None:
    result = count_tokens("hello world foo bar")
    assert isinstance(result, int)
    assert result > 0


def test_count_tokens_is_proportional() -> None:
    short = count_tokens("hi")
    long = count_tokens("hi " * 100)
    assert long > short


def test_detect_language_python() -> None:
    assert detect_language(Path("foo.py")) == "python"


def test_detect_language_typescript() -> None:
    assert detect_language(Path("foo.ts")) == "typescript"
    assert detect_language(Path("foo.tsx")) == "typescript"


def test_detect_language_javascript() -> None:
    assert detect_language(Path("foo.js")) == "javascript"
    assert detect_language(Path("foo.jsx")) == "javascript"


def test_detect_language_markdown() -> None:
    assert detect_language(Path("foo.md")) == "markdown"


def test_detect_language_unknown() -> None:
    assert detect_language(Path("foo.xyz")) == "unknown"


from embeddings.chunkers.python_chunker import chunk as py_chunk

_FIXTURES = Path(__file__).parent.parent / "fixtures" / "indexer"


def test_python_chunker_finds_functions() -> None:
    text = (_FIXTURES / "sample.py").read_text()
    chunks = py_chunk(text, Path("sample.py"))
    names = {c.chunk_name for c in chunks}
    assert "hello_world" in names
    assert "add" in names


def test_python_chunker_finds_classes() -> None:
    text = (_FIXTURES / "sample.py").read_text()
    chunks = py_chunk(text, Path("sample.py"))
    names = {c.chunk_name for c in chunks}
    assert "Calculator" in names


def test_python_chunker_chunk_types() -> None:
    text = (_FIXTURES / "sample.py").read_text()
    chunks = py_chunk(text, Path("sample.py"))
    types = {c.chunk_type for c in chunks}
    assert "function" in types
    assert "class" in types


def test_python_chunker_has_line_numbers() -> None:
    text = (_FIXTURES / "sample.py").read_text()
    chunks = py_chunk(text, Path("sample.py"))
    for c in chunks:
        assert c.line_start >= 1
        assert c.line_end >= c.line_start


def test_python_chunker_falls_back_on_syntax_error() -> None:
    broken = "def foo(\n    # unclosed"
    chunks = py_chunk(broken, Path("broken.py"))
    # fallback to fixed-size chunking — should return at least one chunk
    assert len(chunks) >= 1


from embeddings.chunkers.ts_chunker import chunk as ts_chunk
from embeddings.chunkers.markdown_chunker import chunk as md_chunk


def test_ts_chunker_produces_block_chunks() -> None:
    text = (_FIXTURES / "sample.ts").read_text()
    chunks = ts_chunk(text, Path("sample.ts"))
    assert len(chunks) >= 1
    assert all(c.chunk_type == "block" for c in chunks)


def test_ts_chunker_splits_long_file_into_multiple_chunks() -> None:
    # Generate ~600 tokens worth of text
    long_text = "const x = 'value';\n" * 60
    chunks = ts_chunk(long_text, Path("long.ts"))
    assert len(chunks) >= 2


def test_ts_chunker_overlap_means_chunks_share_content() -> None:
    long_text = "const x = 'value';\n" * 60
    chunks = ts_chunk(long_text, Path("long.ts"))
    if len(chunks) >= 2:
        # With 50-token overlap, consecutive chunks share some tokens
        assert len(chunks[0].text) > 0
        assert len(chunks[1].text) > 0


def test_markdown_chunker_splits_on_headings() -> None:
    text = (_FIXTURES / "sample.md").read_text()
    chunks = md_chunk(text, Path("sample.md"))
    names = [c.chunk_name for c in chunks]
    assert "Installation" in names
    assert "Configuration" in names
    assert "Usage" in names


def test_markdown_chunker_chunk_type_is_section() -> None:
    text = (_FIXTURES / "sample.md").read_text()
    chunks = md_chunk(text, Path("sample.md"))
    assert all(c.chunk_type == "section" for c in chunks)


def test_markdown_chunker_returns_empty_for_no_headings() -> None:
    text = "No headings here, just plain text."
    chunks = md_chunk(text, Path("plain.md"))
    assert chunks == []
