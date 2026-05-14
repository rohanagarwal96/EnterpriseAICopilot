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
_console = Console()
app = typer.Typer(add_completion=False)


# ---------------------------------------------------------------------------
# Field mapping
# ---------------------------------------------------------------------------

def build_jira_payload(issue: dict, project_key: str) -> dict:
    """Build the Jira REST API v3 issue creation payload from a GitHub issue dict."""
    body = issue.get("body") or ""
    footer = f"GitHub #{issue['number']} — {issue['html_url']}"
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


def fetch_issues(token: str, repo: str, limit: int | None = None) -> list[dict]:
    """Fetch all open issues from a GitHub repo, respecting rate limits."""
    url = "https://api.github.com/repos/{}/issues".format(repo)
    params: dict = {"state": "open", "per_page": 100}
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github.v3+json",
    }
    issues: list[dict] = []

    while url:
        response = requests.get(url, params=params, headers=headers)
        response.raise_for_status()

        remaining = int(response.headers.get("X-RateLimit-Remaining", 1000))
        if remaining < 10:
            reset_ts = int(response.headers.get("X-RateLimit-Reset", 0))
            sleep_secs = max(1, reset_ts - int(time.time())) + 1
            _console.print(f"[yellow]GitHub rate limit low — sleeping {sleep_secs}s[/yellow]")
            time.sleep(sleep_secs)

        issues.extend(response.json())

        if limit is not None and len(issues) >= limit:
            return issues[:limit]

        url = _parse_next_link(response.headers.get("Link", ""))
        params = {}  # URL already contains pagination params after first page

    return issues[:limit] if limit is not None else issues
