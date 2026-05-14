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
    """Create a Confluence page and return its id. Retries up to 3 times on 429."""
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
                _console.print(f"[yellow]Confluence 429 -- waiting {wait}s[/yellow]")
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
    """Return page id or None. Creates page if not found; skips on dry_run."""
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
            f"  [red]FAIL[/red] {title!r} -- {exc.response.status_code}: "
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
            session, domain, space_key, DOCS_SECTION,
            "<p>Paperless-ngx official documentation.</p>",
            None, known_titles, dry_run,
        )
        _console.print(f"\n[bold]Section: {DEV_SECTION}[/bold]")
        dev_parent_id = _get_or_create_page(
            session, domain, space_key, DEV_SECTION,
            "<p>Developer and API reference.</p>",
            None, known_titles, dry_run,
        )
        md_files = sorted(docs_dir.glob("*.md"))
        pages = build_page_list(md_files)
        for md_file, (title, sec) in zip(md_files, pages):
            pid = parent_id if sec == DOCS_SECTION else dev_parent_id
            if pid is None and not dry_run:
                _console.print(f"  [dim]skip[/dim] {title!r} — parent page unavailable")
                continue
            body = md_convert(md_file.read_text(encoding="utf-8", errors="ignore"))
            _get_or_create_page(
                session, domain, space_key, title, body, pid, known_titles, dry_run
            )

    if section in ("adrs", "all"):
        _console.print(f"\n[bold]Section: {ADR_SECTION}[/bold]")
        adr_parent_id = _get_or_create_page(
            session, domain, space_key, ADR_SECTION,
            "<p>Architecture Decision Records.</p>",
            None, known_titles, dry_run,
        )
        for adr_file in sorted(adrs_dir.glob("*.md")):
            if adr_parent_id is None and not dry_run:
                _console.print(f"  [dim]skip[/dim] ADR pages — parent page unavailable")
                break
            content = adr_file.read_text(encoding="utf-8")
            title = adr_title(content)
            body = md_convert(content)
            _get_or_create_page(
                session, domain, space_key, title, body, adr_parent_id, known_titles, dry_run
            )

    _console.print("\n[bold]Done.[/bold]")


if __name__ == "__main__":
    app()
