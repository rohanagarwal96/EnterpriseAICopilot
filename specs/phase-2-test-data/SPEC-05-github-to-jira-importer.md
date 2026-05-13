# SPEC-05: GitHub Issues → Jira Importer

## Goal
Build a one-time migration script that pulls all open issues from the
paperless-ngx GitHub repository and creates corresponding Jira tickets in your
free-tier Jira project. After this spec runs, your Jira board is populated
with real, meaningful tickets that the Jira MCP server can query against.

## Dependencies
- SPEC-01 (repo structure, `.env.example`)

## Scope
- `data-import/github_to_jira.py` — CLI script
- Fetch all open issues from `paperless-ngx/paperless-ngx` via GitHub REST API
- Map GitHub issue fields to Jira fields (title, description, labels, created date)
- Create Jira issues via Atlassian REST API v3
- Idempotent: track imported issues in a local JSON file to avoid duplicates on re-run
- Rate limit handling for both GitHub (5000 req/hr) and Jira APIs
- Support `--dry-run` flag to preview without creating tickets
- Support `--limit N` flag for testing with a small batch

## Out of Scope
- Closed issues (open only — reduces noise)
- GitHub comments (descriptions only)
- Automatic syncing / webhooks (this is a one-time import)
- Confluence import (SPEC-06)

## Acceptance Criteria
1. `python data-import/github_to_jira.py --dry-run --limit 5` prints 5 issues without creating any Jira tickets
2. `python data-import/github_to_jira.py --limit 20` creates 20 Jira tickets and writes `data-import/imported_issues.json`
3. Re-running with the same `--limit 20` creates 0 new tickets (idempotency check)
4. Each created Jira ticket contains: summary (from GitHub title), description (from GitHub body), labels (from GitHub labels)
5. `python data-import/github_to_jira.py --help` prints usage
6. Script handles GitHub API rate limiting gracefully (waits and retries)

## Technical Design

### GitHub API
Use `PyGithub` library or plain `httpx` with `Authorization: Bearer $GITHUB_TOKEN`.
Endpoint: `GET /repos/paperless-ngx/paperless-ngx/issues?state=open&per_page=100`
Paginate using `Link` header until all pages are fetched.

### Jira API
Use Atlassian REST API v3 with Basic Auth (`email:api_token` base64 encoded).
Endpoint: `POST https://{domain}/rest/api/3/issue`

### Field Mapping
| GitHub Field | Jira Field | Notes |
|---|---|---|
| `title` | `summary` | Direct copy |
| `body` | `description` | Convert Markdown to Jira ADF format |
| `labels[].name` | `labels` | Direct copy |
| `number` | Custom field `gh_issue_number` | For traceability |
| `html_url` | Description footer | Appended as "Source: <url>" |
| `created_at` | Not mapped | Jira sets its own created date |

### Jira ADF (Atlassian Document Format)
Jira's API v3 requires description in ADF JSON, not plain Markdown.
Use a simple converter: split on `\n\n` into paragraphs, wrap in ADF structure:
```json
{
  "type": "doc",
  "version": 1,
  "content": [
    { "type": "paragraph", "content": [{ "type": "text", "text": "..." }] }
  ]
}
```
Full Markdown-to-ADF conversion is out of scope — paragraph splitting is sufficient.

### Idempotency
Write `data-import/imported_issues.json` after each successful import:
```json
{ "imported_github_ids": [12345, 12346, ...] }
```
On subsequent runs, skip any issue whose `id` is already in this file.

### Rate Limiting
- GitHub: check `X-RateLimit-Remaining` header; sleep until `X-RateLimit-Reset` if < 10
- Jira: add 0.2s delay between creates; retry on 429 with backoff

## Test Plan

`tests/unit/test_github_jira_mapper.py`:
- Assert field mapping produces correct Jira payload from a sample GitHub issue fixture
- Assert ADF conversion wraps paragraphs correctly
- Assert idempotency file correctly filters already-imported issues

`tests/unit/test_github_pagination.py`:
- Assert paginator correctly follows `Link` headers across multiple pages (mocked responses)

## Files Created / Modified
```
data-import/
├── github_to_jira.py       (new)
├── adf_converter.py        (new — Markdown to ADF)
└── imported_issues.json    (created at runtime, gitignored)
.gitignore                  (updated — add data-import/imported_issues.json)
.env.example                (updated — confirm GITHUB_TOKEN, ATLASSIAN_* vars present)
tests/
└── unit/
    ├── test_github_jira_mapper.py
    └── test_github_pagination.py
```
