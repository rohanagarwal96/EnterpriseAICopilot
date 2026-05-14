#!/usr/bin/env python3
"""Import open GitHub issues into a Jira project."""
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

# Allow 'from adf_converter import ...' when run as a script or via PYTHONPATH
_DIR = Path(__file__).parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from adf_converter import markdown_to_adf

_STATE_FILE = Path(__file__).parent / "imported_issues.json"
_console = Console(highlight=False)
_stderr = Console(stderr=True, highlight=False)
_HTTP_TIMEOUT = (5, 30)  # (connect_timeout_secs, read_timeout_secs)
app = typer.Typer(add_completion=False)


# ---------------------------------------------------------------------------
# Field mapping
# ---------------------------------------------------------------------------

def build_jira_payload(issue: dict, project_key: str) -> dict:
    """Build the Jira REST API v3 issue creation payload from a GitHub issue dict."""
    body = issue.get("body") or ""
    footer = f"GitHub #{issue['number']} - {issue['html_url']}"
    full_text = (body + "\n\n" + footer) if body else footer

    return {
        "fields": {
            "project": {"key": project_key},
            "summary": issue["title"],
            "description": markdown_to_adf(full_text),
            "issuetype": {"name": "Task"},
            "labels": [label["name"] for label in issue.get("labels", [])],
        }
    }


# ---------------------------------------------------------------------------
# Idempotency state
# ---------------------------------------------------------------------------

def load_imported_ids() -> set[int]:
    """Return the set of already-imported GitHub issue IDs from the state file."""
    if _STATE_FILE.exists():
        data = json.loads(_STATE_FILE.read_text(encoding="utf-8"))
        return set(data.get("imported_github_ids", []))
    return set()


def save_imported_ids(ids: set[int]) -> None:
    """Persist the full set of imported GitHub issue IDs to the state file."""
    _STATE_FILE.write_text(
        json.dumps({"imported_github_ids": sorted(ids)}, indent=2),
        encoding="utf-8",
    )


def filter_new_issues(issues: list[dict], known_ids: set[int]) -> list[dict]:
    """Return only issues whose GitHub id is not in known_ids."""
    return [i for i in issues if i["id"] not in known_ids]


# ---------------------------------------------------------------------------
# GitHub API
# ---------------------------------------------------------------------------


def _parse_next_link(link_header: str) -> str | None:
    """Extract the 'next' page URL from a GitHub Link response header."""
    if not link_header:
        return None
    for part in link_header.split(","):
        segments = part.strip().split(";")
        if len(segments) < 2:
            continue
        url = segments[0].strip().strip("<>")
        if any('rel="next"' in seg for seg in segments[1:]):
            return url
    return None


def fetch_issues(token: str, repo: str, limit: int | None = None, state: str = "open") -> list[dict]:
    """Fetch issues from a GitHub repo (open and closed by default), respecting rate limits."""
    url = "https://api.github.com/repos/{}/issues".format(repo)
    params: dict = {"state": state, "per_page": 100}
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github.v3+json",
    }
    issues: list[dict] = []

    while url:
        response = requests.get(url, params=params, headers=headers, timeout=_HTTP_TIMEOUT)
        response.raise_for_status()

        remaining = int(response.headers.get("X-RateLimit-Remaining", 1000))
        if remaining < 10:
            reset_ts = int(response.headers.get("X-RateLimit-Reset", 0))
            sleep_secs = max(1, reset_ts - int(time.time()))
            _console.print(f"[yellow]GitHub rate limit low - sleeping {sleep_secs}s[/yellow]")
            time.sleep(sleep_secs)

        issues.extend(response.json())

        if limit is not None and len(issues) >= limit:
            return issues[:limit]

        url = _parse_next_link(response.headers.get("Link", ""))
        params = {}  # URL already contains pagination params after first page

    return issues[:limit] if limit is not None else issues


# ---------------------------------------------------------------------------
# Jira API
# ---------------------------------------------------------------------------


def _jira_session(email: str, token: str) -> requests.Session:
    """Return a requests.Session pre-configured with Jira Basic Auth."""
    credentials = base64.b64encode(f"{email}:{token}".encode()).decode()
    session = requests.Session()
    session.headers.update({
        "Authorization": f"Basic {credentials}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    })
    return session


def create_jira_issue(session: requests.Session, domain: str, payload: dict) -> str:
    """POST a new Jira issue and return the created issue key (e.g. SCRUM-42).

    Retries up to 3 times on HTTP 429 with exponential back-off.
    Raises on non-retryable errors.
    """
    url = f"https://{domain}/rest/api/3/issue"
    wait = 5
    for attempt in range(4):
        response = session.post(url, json=payload, timeout=_HTTP_TIMEOUT)
        if response.status_code == 429:
            if attempt < 3:
                _console.print(
                    f"[yellow]Jira 429 - waiting {wait}s (attempt {attempt + 1}/3)[/yellow]"
                )
                time.sleep(wait)
                wait = min(wait * 2, 60)
                continue
            response.raise_for_status()
        response.raise_for_status()
        return response.json()["key"]
    raise RuntimeError("Unreachable")  # pragma: no cover


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")


@app.command()
def main(
    limit: Optional[int] = typer.Option(None, "--limit", help="Max issues to import (default: all)"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Print issues without creating Jira tickets"),
) -> None:
    """Import open paperless-ngx GitHub issues into Jira."""
    github_token = os.environ["GITHUB_TOKEN"]
    paperless_repo = os.environ.get("PAPERLESS_REPO", "paperless-ngx/paperless-ngx")
    atlassian_domain = os.environ["ATLASSIAN_DOMAIN"]
    atlassian_email = os.environ["ATLASSIAN_EMAIL"]
    atlassian_token = os.environ["ATLASSIAN_API_TOKEN"]
    jira_project_key = os.environ.get("JIRA_PROJECT_KEY", "SCRUM")

    _console.print(f"[bold]Fetching issues from {paperless_repo}...[/bold]")
    issues = fetch_issues(token=github_token, repo=paperless_repo, limit=limit)
    _console.print(f"Fetched {len(issues)} issues from GitHub")

    known_ids = load_imported_ids()
    new_issues = filter_new_issues(issues, known_ids)

    _console.print(
        f"{len(new_issues)} new, {len(issues) - len(new_issues)} already imported"
    )

    if dry_run:
        for issue in new_issues:
            _console.print(f"  [dim]#[/dim][cyan]{issue['number']}[/cyan] - {issue['title']}")
        _console.print(f"\n[bold]Dry run complete.[/bold] Would create {len(new_issues)} tickets.")
        return

    session = _jira_session(atlassian_email, atlassian_token)
    created = 0
    errors = 0

    for issue in new_issues:
        payload = build_jira_payload(issue, project_key=jira_project_key)
        try:
            key = create_jira_issue(session, atlassian_domain, payload)
            known_ids.add(issue["id"])
            save_imported_ids(known_ids)
            _console.print(f"  [green]OK[/green] {key} - #{issue['number']} {issue['title']}")
            created += 1
            time.sleep(0.2)
        except requests.HTTPError as exc:
            _stderr.print(
                f"  [red]FAIL[/red] #{issue['number']} - Jira error {exc.response.status_code}: "
                f"{exc.response.text[:120]}",
            )
            errors += 1

    _console.print(
        f"\n[bold]Done:[/bold] {created} created, {errors} errors"
    )


if __name__ == "__main__":
    app()
