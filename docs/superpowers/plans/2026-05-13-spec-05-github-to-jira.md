# SPEC-05 GitHub Issues → Jira Importer — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a one-time CLI script that imports all open paperless-ngx GitHub issues into a Jira project with hash-based idempotency.

**Architecture:** `github_to_jira.py` is the CLI entry point and orchestrator; `adf_converter.py` is a pure-function module for Markdown→ADF conversion. Idempotency is maintained via `imported_issues.json`. Tests use `sys.path.insert` to import from `data-import/` without making it a Python package.

**Tech Stack:** typer, requests, rich, python-dotenv (all already in requirements-dev.txt)

---

## File Map

| File | Action | Responsibility |
|---|---|---|
| `.gitignore` | Modify | Add `data-import/imported_issues.json` |
| `data-import/adf_converter.py` | Create | `markdown_to_adf(text) -> dict` |
| `data-import/github_to_jira.py` | Create | CLI + GitHub fetch + Jira create + idempotency |
| `tests/unit/test_github_jira_mapper.py` | Create | Field mapping + ADF + idempotency unit tests |
| `tests/unit/test_github_pagination.py` | Create | GitHub pagination unit tests |
| `scripts/pre-merge-check.sh` | Modify | Already includes `tests/unit/` — no change needed if PYTHONPATH covers `data-import/` |

---

## Task 1: Spec Branch and .gitignore

**Files:**
- Modify: `.gitignore`

- [ ] **Step 1: Create spec branch**

```bash
git checkout main
git checkout -b spec/05-github-to-jira
```

- [ ] **Step 2: Add `data-import/imported_issues.json` to `.gitignore`**

Read `.gitignore`. Find the end of the file (or an appropriate section) and append:
```
data-import/imported_issues.json
```

- [ ] **Step 3: Commit**

```bash
git add .gitignore
git commit -m "[SPEC-05] add imported_issues.json to gitignore"
```

---

## Task 2: TDD — adf_converter.py

**Files:**
- Create: `tests/unit/test_github_jira_mapper.py` (ADF tests only — more added in Task 3)
- Create: `data-import/adf_converter.py`

- [ ] **Step 1: Create `tests/unit/test_github_jira_mapper.py`** (ADF section only)

```python
"""Unit tests for github_to_jira field mapping and ADF conversion."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "data-import"))

from adf_converter import markdown_to_adf


def test_adf_wraps_single_paragraph() -> None:
    result = markdown_to_adf("Hello world")
    assert result["type"] == "doc"
    assert result["version"] == 1
    assert len(result["content"]) == 1
    assert result["content"][0]["type"] == "paragraph"
    assert result["content"][0]["content"][0]["text"] == "Hello world"


def test_adf_splits_on_double_newline() -> None:
    result = markdown_to_adf("First paragraph\n\nSecond paragraph")
    assert len(result["content"]) == 2
    assert result["content"][0]["content"][0]["text"] == "First paragraph"
    assert result["content"][1]["content"][0]["text"] == "Second paragraph"


def test_adf_empty_string_returns_empty_doc() -> None:
    result = markdown_to_adf("")
    assert result == {"type": "doc", "version": 1, "content": []}


def test_adf_none_returns_empty_doc() -> None:
    result = markdown_to_adf(None)  # type: ignore[arg-type]
    assert result == {"type": "doc", "version": 1, "content": []}


def test_adf_ignores_blank_only_paragraphs() -> None:
    result = markdown_to_adf("First\n\n   \n\nSecond")
    texts = [p["content"][0]["text"] for p in result["content"]]
    assert texts == ["First", "Second"]
```

- [ ] **Step 2: Run — verify FAIL**

```bash
PYTHONPATH=".:backend:data-import" .venv/Scripts/python -m pytest tests/unit/test_github_jira_mapper.py -v 2>&1 | tail -5
```

Expected: `ModuleNotFoundError: No module named 'adf_converter'`

- [ ] **Step 3: Create `data-import/adf_converter.py`**

```python
"""Convert Markdown text to Atlassian Document Format (ADF) JSON."""


def markdown_to_adf(text: str | None) -> dict:
    """Return an ADF doc wrapping each double-newline-separated paragraph."""
    if not text or not text.strip():
        return {"type": "doc", "version": 1, "content": []}

    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    return {
        "type": "doc",
        "version": 1,
        "content": [
            {
                "type": "paragraph",
                "content": [{"type": "text", "text": p}],
            }
            for p in paragraphs
        ],
    }
```

- [ ] **Step 4: Run — verify 5 tests PASS**

```bash
PYTHONPATH=".:backend:data-import" .venv/Scripts/python -m pytest tests/unit/test_github_jira_mapper.py -v
```

Expected: `5 passed`

- [ ] **Step 5: Commit**

```bash
git add data-import/adf_converter.py tests/unit/test_github_jira_mapper.py
git commit -m "[SPEC-05] add adf_converter.py — 5 tests passing"
```

---

## Task 3: TDD — Field Mapping and Idempotency

**Files:**
- Modify: `tests/unit/test_github_jira_mapper.py` (append mapping + idempotency tests)
- Create: `data-import/github_to_jira.py` (mapping + idempotency functions only — no I/O yet)

- [ ] **Step 1: Append mapping and idempotency tests to `tests/unit/test_github_jira_mapper.py`**

READ the file first, then APPEND at the bottom:

```python
from github_to_jira import build_jira_payload, filter_new_issues


_SAMPLE_ISSUE = {
    "id": 99001,
    "number": 1234,
    "title": "Fix unicode import failure",
    "body": "When files contain emoji the importer crashes.\n\nSee logs for details.",
    "html_url": "https://github.com/paperless-ngx/paperless-ngx/issues/1234",
    "labels": [{"name": "bug"}, {"name": "help wanted"}],
}


def test_build_payload_summary_equals_title() -> None:
    payload = build_jira_payload(_SAMPLE_ISSUE, project_key="SCRUM")
    assert payload["fields"]["summary"] == "Fix unicode import failure"


def test_build_payload_issuetype_is_task() -> None:
    payload = build_jira_payload(_SAMPLE_ISSUE, project_key="SCRUM")
    assert payload["fields"]["issuetype"] == {"name": "Task"}


def test_build_payload_labels_copied() -> None:
    payload = build_jira_payload(_SAMPLE_ISSUE, project_key="SCRUM")
    assert payload["fields"]["labels"] == ["bug", "help wanted"]


def test_build_payload_description_contains_footer() -> None:
    payload = build_jira_payload(_SAMPLE_ISSUE, project_key="SCRUM")
    content = payload["fields"]["description"]["content"]
    texts = [p["content"][0]["text"] for p in content]
    assert any("GitHub #1234" in t for t in texts)
    assert any("https://github.com/paperless-ngx/paperless-ngx/issues/1234" in t for t in texts)


def test_build_payload_description_includes_body() -> None:
    payload = build_jira_payload(_SAMPLE_ISSUE, project_key="SCRUM")
    content = payload["fields"]["description"]["content"]
    texts = [p["content"][0]["text"] for p in content]
    assert any("When files contain emoji" in t for t in texts)


def test_filter_new_issues_skips_known_ids() -> None:
    issues = [{"id": 99001}, {"id": 99002}, {"id": 99003}]
    known = {99001, 99002}
    result = filter_new_issues(issues, known)
    assert len(result) == 1
    assert result[0]["id"] == 99003


def test_filter_new_issues_returns_all_when_none_known() -> None:
    issues = [{"id": 1}, {"id": 2}]
    result = filter_new_issues(issues, set())
    assert len(result) == 2
```

- [ ] **Step 2: Run — verify new tests FAIL**

```bash
PYTHONPATH=".:backend:data-import" .venv/Scripts/python -m pytest tests/unit/test_github_jira_mapper.py::test_build_payload_summary_equals_title -v 2>&1 | tail -5
```

Expected: `ModuleNotFoundError: No module named 'github_to_jira'`

- [ ] **Step 3: Create `data-import/github_to_jira.py`** (mapping + idempotency only)

```python
#!/usr/bin/env python3
"""Import open GitHub issues into a Jira project."""
import json
import sys
import time
from pathlib import Path
from typing import Optional

# Allow 'from adf_converter import ...' when run as a script or via PYTHONPATH
_DIR = Path(__file__).parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from adf_converter import markdown_to_adf

_STATE_FILE = Path(__file__).parent / "imported_issues.json"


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
```

- [ ] **Step 4: Run — verify all 12 tests PASS**

```bash
PYTHONPATH=".:backend:data-import" .venv/Scripts/python -m pytest tests/unit/test_github_jira_mapper.py -v
```

Expected: `12 passed`

- [ ] **Step 5: Commit**

```bash
git add data-import/github_to_jira.py tests/unit/test_github_jira_mapper.py
git commit -m "[SPEC-05] add field mapping + idempotency helpers — 12 tests passing"
```

---

## Task 4: TDD — GitHub Pagination

**Files:**
- Create: `tests/unit/test_github_pagination.py`
- Modify: `data-import/github_to_jira.py` (append `_parse_next_link` and `fetch_issues`)

- [ ] **Step 1: Create `tests/unit/test_github_pagination.py`**

```python
"""Unit tests for GitHub issue pagination."""
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "data-import"))

from github_to_jira import _parse_next_link, fetch_issues


def test_parse_next_link_returns_url() -> None:
    header = '<https://api.github.com/repos/x/y/issues?page=2>; rel="next", <https://api.github.com/repos/x/y/issues?page=5>; rel="last"'
    assert _parse_next_link(header) == "https://api.github.com/repos/x/y/issues?page=2"


def test_parse_next_link_returns_none_when_no_next() -> None:
    header = '<https://api.github.com/repos/x/y/issues?page=5>; rel="last"'
    assert _parse_next_link(header) is None


def test_parse_next_link_returns_none_for_empty_header() -> None:
    assert _parse_next_link("") is None


def test_fetch_issues_single_page() -> None:
    mock_response = MagicMock()
    mock_response.json.return_value = [{"id": 1, "number": 1}, {"id": 2, "number": 2}]
    mock_response.headers = {"X-RateLimit-Remaining": "100", "Link": ""}
    mock_response.raise_for_status = MagicMock()

    with patch("github_to_jira.requests.get", return_value=mock_response):
        issues = fetch_issues(token="tok", repo="x/y")

    assert len(issues) == 2
    assert issues[0]["id"] == 1


def test_fetch_issues_respects_limit() -> None:
    mock_response = MagicMock()
    mock_response.json.return_value = [{"id": i, "number": i} for i in range(10)]
    mock_response.headers = {"X-RateLimit-Remaining": "100", "Link": ""}
    mock_response.raise_for_status = MagicMock()

    with patch("github_to_jira.requests.get", return_value=mock_response):
        issues = fetch_issues(token="tok", repo="x/y", limit=3)

    assert len(issues) == 3


def test_fetch_issues_follows_next_link() -> None:
    page1 = MagicMock()
    page1.json.return_value = [{"id": 1, "number": 1}]
    page1.headers = {
        "X-RateLimit-Remaining": "100",
        "Link": '<https://api.github.com/page2>; rel="next"',
    }
    page1.raise_for_status = MagicMock()

    page2 = MagicMock()
    page2.json.return_value = [{"id": 2, "number": 2}]
    page2.headers = {"X-RateLimit-Remaining": "100", "Link": ""}
    page2.raise_for_status = MagicMock()

    with patch("github_to_jira.requests.get", side_effect=[page1, page2]):
        issues = fetch_issues(token="tok", repo="x/y")

    assert len(issues) == 2
    assert issues[1]["id"] == 2
```

- [ ] **Step 2: Run — verify FAIL**

```bash
PYTHONPATH=".:backend:data-import" .venv/Scripts/python -m pytest tests/unit/test_github_pagination.py -v 2>&1 | tail -5
```

Expected: `ImportError: cannot import name '_parse_next_link' from 'github_to_jira'`

- [ ] **Step 3: Append GitHub fetching functions to `data-import/github_to_jira.py`**

READ the file first. Append after the `filter_new_issues` function (before any `if __name__` block):

```python
# ---------------------------------------------------------------------------
# GitHub API
# ---------------------------------------------------------------------------

import requests  # noqa: E402 — imported here to keep related code together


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
            print(f"GitHub rate limit low — sleeping {sleep_secs}s", flush=True)
            time.sleep(sleep_secs)

        issues.extend(response.json())

        if limit is not None and len(issues) >= limit:
            return issues[:limit]

        url = _parse_next_link(response.headers.get("Link", ""))
        params = {}  # URL already contains pagination params after first page

    return issues[:limit] if limit is not None else issues
```

- [ ] **Step 4: Run — verify all 6 pagination tests PASS**

```bash
PYTHONPATH=".:backend:data-import" .venv/Scripts/python -m pytest tests/unit/test_github_pagination.py -v
```

Expected: `6 passed`

- [ ] **Step 5: Commit**

```bash
git add data-import/github_to_jira.py tests/unit/test_github_pagination.py
git commit -m "[SPEC-05] add GitHub pagination — 6 tests passing"
```

---

## Task 5: Implement Jira Client and Main Pipeline

**Files:**
- Modify: `data-import/github_to_jira.py` (append Jira client + typer CLI)

- [ ] **Step 1: Append Jira client and main command to `data-import/github_to_jira.py`**

READ the file first. Append at the bottom (replacing any existing `if __name__ == "__main__":` block):

```python
# ---------------------------------------------------------------------------
# Jira API
# ---------------------------------------------------------------------------

import base64

from dotenv import load_dotenv
import os

import typer
from rich.console import Console

_console = Console()
app = typer.Typer(add_completion=False)

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")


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
    """POST a new Jira issue. Returns the created issue key (e.g. SCRUM-42).

    Retries up to 3 times on HTTP 429 with exponential back-off.
    Raises on non-retryable errors.
    """
    url = f"https://{domain}/rest/api/3/issue"
    wait = 5
    for attempt in range(4):
        response = session.post(url, json=payload)
        if response.status_code == 429:
            if attempt < 3:
                _console.print(f"[yellow]Jira 429 — waiting {wait}s (attempt {attempt + 1}/3)[/yellow]")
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
    _console.print(f"Fetched {len(issues)} open issues from GitHub")

    known_ids = load_imported_ids()
    new_issues = filter_new_issues(issues, known_ids)

    _console.print(
        f"{len(new_issues)} new, {len(issues) - len(new_issues)} already imported"
    )

    if dry_run:
        for issue in new_issues:
            _console.print(f"  [dim]#[/dim][cyan]{issue['number']}[/cyan] — {issue['title']}")
        _console.print(f"\n[bold]Dry run complete.[/bold] Would create {len(new_issues)} tickets.")
        return

    session = _jira_session(atlassian_email, atlassian_token)
    created = 0
    skipped = 0
    errors = 0

    for issue in new_issues:
        payload = build_jira_payload(issue, project_key=jira_project_key)
        try:
            key = create_jira_issue(session, atlassian_domain, payload)
            known_ids.add(issue["id"])
            save_imported_ids(known_ids)
            _console.print(f"  [green]✓[/green] {key} — #{issue['number']} {issue['title']}")
            created += 1
            time.sleep(0.2)
        except requests.HTTPError as exc:
            _console.print(
                f"  [red]✗[/red] #{issue['number']} — Jira error {exc.response.status_code}: "
                f"{exc.response.text[:120]}",
                err=True,
            )
            errors += 1

    _console.print(
        f"\n[bold]Done:[/bold] {created} created, {skipped} skipped, {errors} errors"
    )


if __name__ == "__main__":
    app()
```

- [ ] **Step 2: Verify `--help` works**

```bash
.venv/Scripts/python data-import/github_to_jira.py --help
```

Expected: prints usage with `--limit`, `--dry-run` options.

- [ ] **Step 3: Verify `--dry-run --limit 3` works against real GitHub**

```bash
.venv/Scripts/python data-import/github_to_jira.py --dry-run --limit 3
```

Expected: prints 3 issue titles without any Jira network calls.

- [ ] **Step 4: Verify existing tests still pass**

```bash
PYTHONPATH=".:backend:data-import" .venv/Scripts/python -m pytest tests/unit/test_github_jira_mapper.py tests/unit/test_github_pagination.py -v
```

Expected: `18 passed`

- [ ] **Step 5: Commit**

```bash
git add data-import/github_to_jira.py
git commit -m "[SPEC-05] add Jira client + typer CLI — --help and --dry-run verified"
```

---

## Task 6: Run Against Real GitHub and Jira — Verify Acceptance Criteria

- [ ] **Step 1: Dry run with limit 5 (AC #1)**

```bash
.venv/Scripts/python data-import/github_to_jira.py --dry-run --limit 5
```

Expected: prints 5 issue titles. `data-import/imported_issues.json` does NOT exist or is unchanged.

- [ ] **Step 2: Import 20 issues (AC #2)**

```bash
.venv/Scripts/python data-import/github_to_jira.py --limit 20
```

Expected: prints `✓ SCRUM-N — #NNNN <title>` for 20 issues. `data-import/imported_issues.json` now contains 20 IDs.

- [ ] **Step 3: Verify imported_issues.json was written**

```bash
.venv/Scripts/python -c "import json; d=json.load(open('data-import/imported_issues.json')); print(f'{len(d[\"imported_github_ids\"])} IDs stored')"
```

Expected: `20 IDs stored`

- [ ] **Step 4: Re-run and verify 0 new tickets (AC #3)**

```bash
.venv/Scripts/python data-import/github_to_jira.py --limit 20
```

Expected: `0 new, 20 already imported` then `Done: 0 created, 0 skipped, 0 errors`

- [ ] **Step 5: Verify Jira ticket content (AC #4)**

Log into your Jira board (https://{ATLASSIAN_DOMAIN}/jira/software/projects/SCRUM/boards) and check one of the created tickets. It should have:
- Summary matching the GitHub issue title
- Description with the original body text
- Footer paragraph: `GitHub #NNNN — https://github.com/...`
- Labels matching the GitHub issue labels

---

## Task 7: Update pre-merge-check.sh and Merge to Main

**Files:**
- Modify: `scripts/pre-merge-check.sh`
- Modify: `README.md`

- [ ] **Step 1: Verify pre-merge-check.sh already covers data-import tests**

Read `scripts/pre-merge-check.sh`. Find the unit test command. It should already run `tests/unit/` (added in SPEC-04). Verify it sets `PYTHONPATH` to include `data-import`:

Look for a line like:
```bash
export PYTHONPATH=".:backend"
```

Change it to:
```bash
export PYTHONPATH=".:backend:data-import"
```

If `PYTHONPATH` is not set in the script, add `export PYTHONPATH=".:backend:data-import"` before the unit test step.

- [ ] **Step 2: Run pre-merge-check.sh**

```bash
bash scripts/pre-merge-check.sh
echo "Exit: $?"
```

Expected: all tests pass (backend + 18 unit + integration), exit 0.

- [ ] **Step 3: Commit pre-merge-check.sh if changed**

```bash
git add scripts/pre-merge-check.sh
git commit -m "[SPEC-05] update PYTHONPATH in pre-merge-check to include data-import/"
```

(Skip this commit if no change was needed.)

- [ ] **Step 4: Merge to main**

```bash
git checkout main
git merge spec/05-github-to-jira
```

- [ ] **Step 5: Update README — SPEC-05 row**

Read `README.md`. Find the SPEC-05 row:
```
| SPEC-05 | GitHub Issues → Jira Importer | spec/05-github-to-jira | ⏳ Not Started |
```
Change to:
```
| SPEC-05 | GitHub Issues → Jira Importer | spec/05-github-to-jira | ✅ Complete |
```

- [ ] **Step 6: Append Changelog entry**

Find the `## Changelog` section. Append at the end:
```markdown
### SPEC-05 — GitHub Issues → Jira Importer (merged: 2026-05-13)
- Added data-import/adf_converter.py: markdown_to_adf (paragraph-based ADF conversion)
- Added data-import/github_to_jira.py: typer CLI, GitHub pagination, Jira Basic Auth, 0.2s throttle, exponential back-off on 429
- Idempotency via data-import/imported_issues.json (gitignored)
- Imported 20 paperless-ngx GitHub issues into Jira project SCRUM
- Tests: 12 mapping/ADF + 6 pagination unit tests, all passing
```

- [ ] **Step 7: Commit README**

```bash
git add README.md
git commit -m "[SPEC-05] mark complete in README after merge"
```

---

## Self-Review Checklist

- [x] **Spec coverage:**
  - AC1 (dry-run --limit 5): Task 6 Step 1
  - AC2 (--limit 20 creates tickets, writes JSON): Task 6 Steps 2-3
  - AC3 (re-run creates 0): Task 6 Step 4
  - AC4 (summary, description, labels): `build_jira_payload` in Task 3
  - AC5 (--help): Task 5 Step 2
  - AC6 (GitHub rate limit handling): `fetch_issues` in Task 4

- [x] **Placeholder scan:** No TBDs. All code blocks complete.

- [x] **Type consistency:**
  - `build_jira_payload(issue: dict, project_key: str) -> dict` — used in Task 3 tests and Task 5 main loop ✓
  - `filter_new_issues(issues: list[dict], known_ids: set[int]) -> list[dict]` — used in Task 3 tests and Task 5 main loop ✓
  - `fetch_issues(token: str, repo: str, limit: int | None = None) -> list[dict]` — used in Task 4 tests and Task 5 main loop ✓
  - `_parse_next_link(link_header: str) -> str | None` — used in Task 4 tests ✓
  - `create_jira_issue(session, domain, payload) -> str` — defined and used in Task 5 ✓
  - `load_imported_ids() -> set[int]` / `save_imported_ids(ids: set[int]) -> None` — defined in Task 3, used in Task 5 ✓

- [x] **Import order in github_to_jira.py:** `requests` is imported in the GitHub section (after the initial stdlib imports at top). Tests patch `github_to_jira.requests.get` — this works because the import is at module level in the appended section, which is still module scope.
