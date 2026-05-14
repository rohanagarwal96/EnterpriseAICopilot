#!/usr/bin/env python3
"""Import paperless-ngx documentation and ADRs into Confluence."""
import base64
import json
import os
import sys
import time
from pathlib import Path
from typing import Optional

import requests
import typer
from dotenv import load_dotenv
from rich.console import Console

_DIR = Path(__file__).parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from md_to_confluence import convert as md_convert

_STATE_FILE = Path(__file__).parent / "imported_pages.json"
_HTTP_TIMEOUT = (5, 30)
_console = Console()
_stderr = Console(stderr=True)
app = typer.Typer(add_completion=False)

# ---------------------------------------------------------------------------
# Section constants
# ---------------------------------------------------------------------------

DOCS_SECTION = "Paperless-ngx Documentation"
DEV_SECTION = "Developer Reference"
ADR_SECTION = "Architecture Decisions"

_DOCS_STEMS = {
    "index", "setup", "configuration", "usage",
    "administration", "advanced_usage", "faq", "troubleshooting",
}
_DEV_STEMS = {"api", "development", "changelog", "migration-v3"}


# ---------------------------------------------------------------------------
# Hierarchy helpers
# ---------------------------------------------------------------------------

def build_page_list(md_files: list[Path]) -> list[tuple[str, str]]:
    """Return [(page_title, parent_section), ...] for a list of .md file paths."""
    result = []
    for f in md_files:
        stem = f.stem
        title = stem.replace("-", " ").replace("_", " ").title()
        if stem in _DEV_STEMS:
            section = DEV_SECTION
        else:
            section = DOCS_SECTION
        result.append((title, section))
    return result


def adr_title(content: str) -> str:
    """Extract the page title from the first # heading in an ADR file."""
    for line in content.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return "Untitled ADR"
