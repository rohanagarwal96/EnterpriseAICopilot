"""Unit tests for page hierarchy and routing helpers."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "data-import"))

from docs_to_confluence import build_page_list, adr_title, DOCS_SECTION, DEV_SECTION


def test_docs_file_routes_to_docs_section() -> None:
    pages = build_page_list([Path("setup.md"), Path("configuration.md")])
    assert all(section == DOCS_SECTION for _, section in pages)


def test_dev_file_routes_to_dev_section() -> None:
    pages = build_page_list([Path("api.md"), Path("development.md")])
    assert all(section == DEV_SECTION for _, section in pages)


def test_adr_title_extracted_from_first_heading() -> None:
    content = "# ADR-001: Django over FastAPI\n\n## Status\nAccepted\n"
    assert adr_title(content) == "ADR-001: Django over FastAPI"
