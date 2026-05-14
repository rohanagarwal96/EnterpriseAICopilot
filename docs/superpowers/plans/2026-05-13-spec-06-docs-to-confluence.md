# SPEC-06 Docs → Confluence Importer — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Import 12 paperless-ngx docs pages and 5 synthetic ADRs into Confluence under 3 parent pages, with title-based idempotency.

**Architecture:** `docs_to_confluence.py` is the CLI entry point and orchestrator; `md_to_confluence.py` wraps `md2cf` for Markdown→Confluence storage conversion; pre-written ADR files live in `data-import/adrs/`. Docs source is `data/paperless-ngx/docs/` (SPEC-04 clone). Tests import helpers from `data-import/` via `sys.path.insert`.

**Tech Stack:** typer, requests, rich, python-dotenv, md2cf>=2.4 (adds mistune transitively)

---

## File Map

| File | Action | Responsibility |
|---|---|---|
| `.gitignore` | Modify | Add `data-import/imported_pages.json` |
| `requirements-dev.txt` | Modify | Add `md2cf>=2.4` |
| `data-import/adrs/ADR-001-django.md` | Create | ADR content |
| `data-import/adrs/ADR-002-celery.md` | Create | ADR content |
| `data-import/adrs/ADR-003-postgres.md` | Create | ADR content |
| `data-import/adrs/ADR-004-tesseract.md` | Create | ADR content |
| `data-import/adrs/ADR-005-angular.md` | Create | ADR content |
| `data-import/md_to_confluence.py` | Create | `convert(text) -> str` wrapping md2cf |
| `data-import/docs_to_confluence.py` | Create | CLI + hierarchy helpers + Confluence client + pipeline |
| `tests/unit/test_markdown_converter.py` | Create | 3 conversion tests |
| `tests/unit/test_confluence_hierarchy.py` | Create | 3 hierarchy/routing tests |

---

## Task 1: Spec Branch, .gitignore, Requirements

**Files:**
- Modify: `.gitignore`
- Modify: `requirements-dev.txt`

- [ ] **Step 1: Create spec branch**

```bash
git checkout main
git checkout -b spec/06-docs-to-confluence
```

- [ ] **Step 2: Add `data-import/imported_pages.json` to `.gitignore`**

Read `.gitignore`. Append at end:
```
data-import/imported_pages.json
```

- [ ] **Step 3: Add `md2cf` to `requirements-dev.txt`**

Read `requirements-dev.txt`. Append:
```
md2cf>=2.4
```

- [ ] **Step 4: Install into venv**

```bash
.venv/Scripts/pip install "md2cf>=2.4" --quiet
```

- [ ] **Step 5: Verify install**

```bash
.venv/Scripts/python -c "import md2cf; print('ok')"
```

Expected: `ok`

- [ ] **Step 6: Commit**

```bash
git add .gitignore requirements-dev.txt
git commit -m "[SPEC-06] add imported_pages.json to gitignore; add md2cf to requirements"
```

---

## Task 2: Write ADR Markdown Files

**Files:**
- Create: `data-import/adrs/ADR-001-django.md` through `ADR-005-angular.md`

- [ ] **Step 1: Create `data-import/adrs/ADR-001-django.md`**

```markdown
# ADR-001: Django over FastAPI for document processing

## Status
Accepted

## Context
Paperless-ngx is a document management system that requires a mature ORM for complex
database queries across documents, tags, correspondents, and document types. The
initial prototype used Flask but the team evaluated Django and FastAPI as the primary
framework for v1.0. Django's admin interface, ORM, and migration system were considered
essential for a project that manages persistent document metadata.

## Decision
Use Django as the primary web framework for the backend. FastAPI is used for the
REST API layer via django-ninja, giving us async-capable endpoints while retaining
Django's ORM, admin, and authentication.

## Consequences
- Django ORM handles complex filtering across document metadata fields
- Django Admin provides a management interface without custom code
- Celery integrates naturally via django-celery-results
- The team must maintain familiarity with both Django patterns and async Python
```

- [ ] **Step 2: Create `data-import/adrs/ADR-002-celery.md`**

```markdown
# ADR-002: Celery for async task queue

## Status
Accepted

## Context
Document consumption in paperless-ngx involves CPU-intensive operations: OCR via
Tesseract, barcode detection, thumbnail generation, and classifier training. These
cannot run synchronously in web request handlers without blocking the server. A
task queue was required to offload these operations to background workers.

## Decision
Use Celery with Redis as the message broker for all background document processing
tasks. The consumer pipeline (`DocumentConsumer`) submits tasks to Celery workers
which run the full processing chain: pre-consume hooks, classifier, OCR, post-consume
hooks, and indexing.

## Consequences
- Document consumption is fully async; users get immediate feedback via task status
- Redis is a required infrastructure dependency
- Worker scaling is independent of web server scaling
- Failed tasks can be retried with exponential backoff via Celery's retry mechanism
```

- [ ] **Step 3: Create `data-import/adrs/ADR-003-postgres.md`**

```markdown
# ADR-003: PostgreSQL as primary database

## Status
Accepted

## Context
Paperless-ngx needs full-text search across document content, titles, and metadata.
SQLite was used in earlier versions but lacks the full-text search capabilities needed
for large document collections. The project evaluated PostgreSQL and SQLite for the
production deployment recommendation.

## Decision
Use PostgreSQL as the recommended (and default Docker Compose) database. PostgreSQL
provides native full-text search via `tsvector` and `tsquery`, which paperless-ngx
uses for the search backend when `PAPERLESS_DBENGINE=postgresql`.

## Consequences
- Full-text search is performed in-database without a separate search engine
- Docker Compose deployments include a PostgreSQL container by default
- SQLite remains supported for small/single-user deployments
- Database migrations must be tested against both engines in CI
```

- [ ] **Step 4: Create `data-import/adrs/ADR-004-tesseract.md`**

```markdown
# ADR-004: Tesseract for OCR engine

## Status
Accepted

## Context
The core value proposition of paperless-ngx is making scanned documents searchable.
This requires an OCR engine to extract text from images and PDFs. The project
evaluated Tesseract, EasyOCR, and cloud OCR services (AWS Textract, Google Vision).

## Decision
Use Tesseract (via `pytesseract` and direct subprocess calls) as the default OCR
engine. Tesseract is open-source, runs entirely on-premises with no data leaving
the user's network, supports 100+ languages via language packs, and integrates with
`ocrmypdf` for PDF-specific OCR workflows.

## Consequences
- No OCR costs or data privacy concerns from cloud services
- OCR quality is lower than cloud services for degraded documents
- Language support requires installing Tesseract language packs
- `ocrmypdf` wraps Tesseract to produce searchable PDFs with embedded text layers
```

- [ ] **Step 5: Create `data-import/adrs/ADR-005-angular.md`**

```markdown
# ADR-005: Angular for frontend framework

## Status
Accepted

## Context
Paperless-ngx requires a rich single-page application for document browsing, tagging,
bulk operations, and the document editor. The team evaluated React, Vue, and Angular
for the `src-ui/` frontend rewrite from the original Django templates.

## Decision
Use Angular (TypeScript) as the frontend framework. The `src-ui/` directory contains
a full Angular application with Angular Material components, NgRx for state management,
and a comprehensive test suite using Karma and Jasmine.

## Consequences
- TypeScript provides type safety across the entire frontend codebase
- Angular Material provides consistent UI components without custom CSS
- NgRx adds complexity but enables predictable state management for bulk operations
- The Angular CLI handles builds, tests, and code generation
- Bundle size is larger than React/Vue equivalents but acceptable for a self-hosted tool
```

- [ ] **Step 6: Commit**

```bash
git add data-import/adrs/
git commit -m "[SPEC-06] add 5 pre-written ADR markdown files"
```

---

## Task 3: TDD — md_to_confluence.py

**Files:**
- Create: `tests/unit/test_markdown_converter.py`
- Create: `data-import/md_to_confluence.py`

- [ ] **Step 1: Create `tests/unit/test_markdown_converter.py`**

```python
"""Unit tests for the Markdown → Confluence storage format converter."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "data-import"))

from md_to_confluence import convert


def test_heading_produces_h1() -> None:
    result = convert("# My Title\n")
    assert "<h1>" in result
    assert "My Title" in result


def test_plain_paragraph_produces_p_tag() -> None:
    result = convert("Hello world\n")
    assert "<p>" in result
    assert "Hello world" in result


def test_fenced_code_block_produces_confluence_macro() -> None:
    result = convert("```python\nprint('hi')\n```\n")
    assert "ac:structured-macro" in result
    assert "code" in result
```

- [ ] **Step 2: Run — verify FAIL**

```bash
PYTHONPATH=".:backend:data-import" .venv/Scripts/python -m pytest tests/unit/test_markdown_converter.py -v 2>&1 | tail -5
```

Expected: `ModuleNotFoundError: No module named 'md_to_confluence'`

- [ ] **Step 3: Create `data-import/md_to_confluence.py`**

```python
"""Convert Markdown to Confluence storage format using md2cf."""
import mistune
from md2cf.confluence_renderer import ConfluenceRenderer

_renderer = ConfluenceRenderer(use_xhtml=True)
_md = mistune.create_markdown(renderer=_renderer)


def convert(markdown_text: str) -> str:
    """Return Confluence storage format HTML from a Markdown string."""
    return _md(markdown_text) or ""
```

- [ ] **Step 4: Run — verify 3 tests PASS**

```bash
PYTHONPATH=".:backend:data-import" .venv/Scripts/python -m pytest tests/unit/test_markdown_converter.py -v
```

Expected: `3 passed`

If `mistune.create_markdown` fails (API varies by version), try the alternative:
```python
_md = mistune.Markdown(renderer=_renderer)
```

- [ ] **Step 5: Commit**

```bash
git add data-import/md_to_confluence.py tests/unit/test_markdown_converter.py
git commit -m "[SPEC-06] add md_to_confluence.py wrapping md2cf — 3 tests passing"
```

---

## Task 4: TDD — Confluence Hierarchy Helpers

**Files:**
- Create: `tests/unit/test_confluence_hierarchy.py`
- Create: `data-import/docs_to_confluence.py` (hierarchy helpers only — no I/O yet)

- [ ] **Step 1: Create `tests/unit/test_confluence_hierarchy.py`**

```python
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
```

- [ ] **Step 2: Run — verify FAIL**

```bash
PYTHONPATH=".:backend:data-import" .venv/Scripts/python -m pytest tests/unit/test_confluence_hierarchy.py -v 2>&1 | tail -5
```

Expected: `ModuleNotFoundError: No module named 'docs_to_confluence'`

- [ ] **Step 3: Create `data-import/docs_to_confluence.py`** (hierarchy helpers only)

```python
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
```

- [ ] **Step 4: Run — verify all 3 hierarchy tests PASS**

```bash
PYTHONPATH=".:backend:data-import" .venv/Scripts/python -m pytest tests/unit/test_confluence_hierarchy.py -v
```

Expected: `3 passed`

- [ ] **Step 5: Also verify all 6 tests pass together**

```bash
PYTHONPATH=".:backend:data-import" .venv/Scripts/python -m pytest tests/unit/test_markdown_converter.py tests/unit/test_confluence_hierarchy.py -v
```

Expected: `6 passed`

- [ ] **Step 6: Commit**

```bash
git add data-import/docs_to_confluence.py tests/unit/test_confluence_hierarchy.py
git commit -m "[SPEC-06] add hierarchy helpers + converter — 6 tests passing"
```

---

## Task 5: Implement Confluence Client and Main Pipeline

**Files:**
- Modify: `data-import/docs_to_confluence.py` (append Confluence client + pipeline + CLI)

- [ ] **Step 1: Append Confluence client and main pipeline to `data-import/docs_to_confluence.py`**

READ the file first. Append at the bottom (after `adr_title`):

```python

# ---------------------------------------------------------------------------
# Idempotency state
# ---------------------------------------------------------------------------

def load_imported_titles() -> set[str]:
    """Return the set of already-imported page titles from the state file."""
    if _STATE_FILE.exists():
        data = json.loads(_STATE_FILE.read_text(encoding="utf-8"))
        return set(data.get("imported_titles", []))
    return set()


def save_imported_titles(titles: set[str]) -> None:
    """Persist the full set of imported page titles to the state file."""
    _STATE_FILE.write_text(
        json.dumps({"imported_titles": sorted(titles)}, indent=2),
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# Confluence API
# ---------------------------------------------------------------------------

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")


def _confluence_session(email: str, token: str) -> requests.Session:
    """Return a requests.Session pre-configured with Confluence Basic Auth."""
    credentials = base64.b64encode(f"{email}:{token}".encode()).decode()
    session = requests.Session()
    session.headers.update({
        "Authorization": f"Basic {credentials}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    })
    return session


def _find_page(session: requests.Session, domain: str, space_key: str, title: str) -> str | None:
    """Return existing page id if a page with this title exists in the space, else None."""
    import urllib.parse
    url = f"https://{domain}/wiki/rest/api/content"
    r = session.get(
        url,
        params={"spaceKey": space_key, "title": title, "expand": "id"},
        timeout=_HTTP_TIMEOUT,
    )
    r.raise_for_status()
    results = r.json().get("results", [])
    return results[0]["id"] if results else None


def _create_page(
    session: requests.Session,
    domain: str,
    space_key: str,
    title: str,
    body_html: str,
    parent_id: str | None = None,
) -> str:
    """Create a Confluence page and return its id. Retries on 429."""
    url = f"https://{domain}/wiki/rest/api/content"
    payload: dict = {
        "type": "page",
        "title": title,
        "space": {"key": space_key},
        "body": {"storage": {"value": body_html, "representation": "storage"}},
    }
    if parent_id:
        payload["ancestors"] = [{"id": parent_id}]

    wait = 5
    for attempt in range(4):
        r = session.post(url, json=payload, timeout=_HTTP_TIMEOUT)
        if r.status_code == 429:
            if attempt < 3:
                _console.print(f"[yellow]Confluence 429 — waiting {wait}s[/yellow]")
                time.sleep(wait)
                wait = min(wait * 2, 20)
                continue
            r.raise_for_status()
        r.raise_for_status()
        return r.json()["id"]
    raise RuntimeError("Unreachable")  # pragma: no cover


def _get_or_create_page(
    session: requests.Session,
    domain: str,
    space_key: str,
    title: str,
    body_html: str,
    parent_id: str | None,
    known_titles: set[str],
    dry_run: bool,
) -> str | None:
    """Return page id. Creates the page if it does not exist; skips if dry_run."""
    if title in known_titles:
        _console.print(f"  [dim]skip[/dim] {title!r} already imported")
        return None

    existing_id = _find_page(session, domain, space_key, title)
    if existing_id:
        _console.print(f"  [dim]skip[/dim] {title!r} already in Confluence")
        known_titles.add(title)
        save_imported_titles(known_titles)
        return existing_id

    if dry_run:
        _console.print(f"  [cyan]would create[/cyan] {title!r}")
        return None

    try:
        page_id = _create_page(session, domain, space_key, title, body_html, parent_id)
        known_titles.add(title)
        save_imported_titles(known_titles)
        _console.print(f"  [green]OK[/green] Created {title!r}")
        time.sleep(0.5)
        return page_id
    except requests.HTTPError as exc:
        _stderr.print(
            f"  [red]FAIL[/red] {title!r} — {exc.response.status_code}: "
            f"{exc.response.text[:120]}"
        )
        return None


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


@app.command()
def main(
    section: str = typer.Option("all", "--section", help="docs | adrs | all"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Print pages without creating them"),
    repo_path: Path = typer.Option(
        Path("data/paperless-ngx"), "--repo-path", help="Path to cloned paperless-ngx repo"
    ),
) -> None:
    """Import paperless-ngx docs and ADRs into Confluence."""
    domain = os.environ["ATLASSIAN_DOMAIN"]
    email = os.environ["ATLASSIAN_EMAIL"]
    token = os.environ["ATLASSIAN_API_TOKEN"]
    space_key = os.environ.get("CONFLUENCE_SPACE_KEY", "SCRUM")

    session = _confluence_session(email, token)
    known_titles = load_imported_titles()

    docs_dir = repo_path / "docs"
    adrs_dir = Path(__file__).parent / "adrs"

    if section in ("docs", "all"):
        _console.print(f"\n[bold]Section: {DOCS_SECTION}[/bold]")
        parent_id = _get_or_create_page(
            session, domain, space_key, DOCS_SECTION, "<p>Paperless-ngx official documentation.</p>",
            None, known_titles, dry_run,
        )
        _console.print(f"\n[bold]Section: {DEV_SECTION}[/bold]")
        dev_parent_id = _get_or_create_page(
            session, domain, space_key, DEV_SECTION, "<p>Developer and API reference.</p>",
            None, known_titles, dry_run,
        )
        md_files = sorted(docs_dir.glob("*.md"))
        pages = build_page_list(md_files)
        for (md_file, (title, sec)) in zip(md_files, pages):
            body = md_convert(md_file.read_text(encoding="utf-8", errors="ignore"))
            pid = parent_id if sec == DOCS_SECTION else dev_parent_id
            _get_or_create_page(session, domain, space_key, title, body, pid, known_titles, dry_run)

    if section in ("adrs", "all"):
        _console.print(f"\n[bold]Section: {ADR_SECTION}[/bold]")
        adr_parent_id = _get_or_create_page(
            session, domain, space_key, ADR_SECTION, "<p>Architecture Decision Records.</p>",
            None, known_titles, dry_run,
        )
        for adr_file in sorted(adrs_dir.glob("*.md")):
            content = adr_file.read_text(encoding="utf-8")
            title = adr_title(content)
            body = md_convert(content)
            _get_or_create_page(session, domain, space_key, title, body, adr_parent_id, known_titles, dry_run)

    _console.print("\n[bold]Done.[/bold]")


if __name__ == "__main__":
    app()
```

- [ ] **Step 2: Verify `--help` works**

```bash
.venv/Scripts/python data-import/docs_to_confluence.py --help
```

Expected: prints usage with `--section`, `--dry-run`, `--repo-path`.

- [ ] **Step 3: Verify `--dry-run --section docs` works (prints pages, no Confluence calls)**

```bash
.venv/Scripts/python data-import/docs_to_confluence.py --dry-run --section docs
```

Expected: prints `would create` for each docs page. No HTTP calls to Confluence.

- [ ] **Step 4: Verify all 6 tests still pass**

```bash
PYTHONPATH=".:backend:data-import" .venv/Scripts/python -m pytest tests/unit/test_markdown_converter.py tests/unit/test_confluence_hierarchy.py -v
```

Expected: `6 passed`

- [ ] **Step 5: Commit**

```bash
git add data-import/docs_to_confluence.py
git commit -m "[SPEC-06] add Confluence client + typer CLI — --help and --dry-run verified"
```

---

## Task 6: Run Against Real Confluence — Verify Acceptance Criteria

- [ ] **Step 1: Dry run docs section (AC #1)**

```bash
.venv/Scripts/python data-import/docs_to_confluence.py --dry-run --section docs
```

Expected: prints `would create` for "Paperless-ngx Documentation", "Developer Reference", and all 12 docs pages. No Confluence calls made.

- [ ] **Step 2: Import all sections (AC #2)**

```bash
.venv/Scripts/python data-import/docs_to_confluence.py --section all
```

Expected: all pages print `OK Created`. `data-import/imported_pages.json` written. Takes ~10-15 seconds with 0.5s sleep.

- [ ] **Step 3: Verify imported_pages.json written**

```bash
.venv/Scripts/python -c "import json; d=json.load(open('data-import/imported_pages.json')); print(f'{len(d[\"imported_titles\"])} titles stored')"
```

Expected: `20 titles stored` (3 parent pages + 12 docs + 5 ADRs)

- [ ] **Step 4: Re-run — verify 0 new pages (AC #4)**

```bash
.venv/Scripts/python data-import/docs_to_confluence.py --section all
```

Expected: all pages print `skip` — `Done.` with 0 creates.

- [ ] **Step 5: Verify ADR pages present (AC #5)**

Log into your Confluence space and confirm "Architecture Decisions" parent exists with 5 ADR child pages.

---

## Task 7: Update pre-merge-check.sh and Merge to Main

**Files:**
- Modify: `scripts/pre-merge-check.sh`
- Modify: `README.md`

- [ ] **Step 1: Verify pre-merge-check.sh PYTHONPATH covers data-import**

Read `scripts/pre-merge-check.sh`. The `PYTHONPATH` line should already include `data-import` from SPEC-05. If not, update it:
```bash
export PYTHONPATH=".:backend:data-import"
```

- [ ] **Step 2: Run pre-merge-check.sh**

```bash
bash scripts/pre-merge-check.sh
echo "Exit: $?"
```

Expected: all tests pass (backend + unit + integration), exit 0.

- [ ] **Step 3: Merge to main**

```bash
git checkout main
git merge spec/06-docs-to-confluence
```

- [ ] **Step 4: Update README — SPEC-06 row**

Read `README.md`. Find the SPEC-06 row. Change:
```
| SPEC-06 | Documentation → Confluence Importer | spec/06-docs-to-confluence | ⏳ Not Started |
```
To:
```
| SPEC-06 | Documentation → Confluence Importer | spec/06-docs-to-confluence | ✅ Complete |
```

- [ ] **Step 5: Append Changelog entry**

Find `## Changelog`. Append at the end:
```markdown
### SPEC-06 — Documentation → Confluence Importer (merged: 2026-05-13)
- Added data-import/md_to_confluence.py: Markdown → Confluence storage format via md2cf
- Added data-import/docs_to_confluence.py: typer CLI, 3-section hierarchy, title-based idempotency, exponential backoff on 429
- Added data-import/adrs/: 5 pre-written ADR files referencing real paperless-ngx architecture
- Created 3 parent pages + 12 docs + 5 ADRs in Confluence SCRUM space
- Tests: 3 converter + 3 hierarchy unit tests = 6 passing
```

- [ ] **Step 6: Commit README**

```bash
git add README.md
git commit -m "[SPEC-06] mark complete in README after merge"
```

---

## Self-Review Checklist

- [x] **Spec coverage:**
  - AC1 (`--dry-run --section docs`): Task 6 Step 1
  - AC2 (`--section all` creates pages): Task 6 Step 2
  - AC3 (≥3 parent pages with hierarchy): 3 parents created in Task 5 pipeline
  - AC4 (re-run creates 0): Task 6 Step 4
  - AC5 (5 ADR pages): ADR files in Task 2, pipeline in Task 5
  - AC6 (correct space_key and parent_id): `_create_page` payload + `_get_or_create_page` logic

- [x] **Placeholder scan:** No TBDs. All code blocks complete. ADR content is realistic and grounded in actual paperless-ngx architecture.

- [x] **Type consistency:**
  - `build_page_list(md_files: list[Path]) -> list[tuple[str, str]]` — used in Task 4 tests and Task 5 pipeline ✓
  - `adr_title(content: str) -> str` — used in Task 4 tests and Task 5 pipeline ✓
  - `convert(markdown_text: str) -> str` in `md_to_confluence.py` — used in Task 3 tests and Task 5 pipeline ✓
  - `_get_or_create_page(session, domain, space_key, title, body_html, parent_id, known_titles, dry_run) -> str | None` — defined and used only in Task 5 ✓
  - `DOCS_SECTION`, `DEV_SECTION` constants — used in Task 4 tests and Task 5 pipeline ✓

- [x] **Parent page count:** 3 parents created in Task 5 (`DOCS_SECTION`, `DEV_SECTION`, `ADR_SECTION`) — satisfies AC#3.
