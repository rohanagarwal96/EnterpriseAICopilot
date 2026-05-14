# SPEC-06: Documentation → Confluence Importer

## Goal
Build a script that imports the paperless-ngx official documentation and GitHub
wiki into a Confluence space, creating a realistic knowledge base for the
Confluence MCP server to query. Also generates 5 synthetic Architecture Decision
Record (ADR) pages to simulate internal engineering documentation.

## Dependencies
- SPEC-01 (repo structure, `.env.example`)

## Scope
- `data-import/docs_to_confluence.py` — CLI entry point
- Clone/fetch paperless-ngx docs (MkDocs source from GitHub)
- Clone/fetch paperless-ngx GitHub wiki
- Convert Markdown pages to Confluence storage format
- Create page hierarchy in Confluence matching the docs structure
- Generate 5 synthetic ADR pages from codebase context (hardcoded content, not AI-generated)
- Idempotent: skip pages that already exist with the same title
- Support `--dry-run` and `--section [docs|wiki|adrs|all]` flags

## Out of Scope
- Automatic syncing / webhooks
- Image or attachment handling (text content only)
- GitHub Issues import (SPEC-05)

## Acceptance Criteria
1. `python data-import/docs_to_confluence.py --dry-run --section docs` prints the page list without creating anything
2. `python data-import/docs_to_confluence.py --section all` creates pages in Confluence without error
3. Confluence space contains at least 3 parent pages with correct child hierarchy
4. Re-running creates 0 new pages (idempotency)
5. All 5 ADR pages are present in Confluence after import
6. Each page has the correct `space_key` and `parent_id`

## Technical Design

### Docs Source
Fetch the `docs/` directory from the paperless-ngx GitHub repo via API:
`GET /repos/paperless-ngx/paperless-ngx/contents/docs`
Recursively fetch all `.md` files.

### Wiki Source
Clone the wiki: `git clone https://github.com/paperless-ngx/paperless-ngx.wiki.git`

### Confluence API
Use REST API v1 (simpler for page creation than v2):
`POST https://{domain}/wiki/rest/api/content`

```json
{
  "type": "page",
  "title": "Page Title",
  "space": { "key": "SCRUM" },
  "ancestors": [{ "id": "parent-page-id" }],
  "body": {
    "storage": {
      "value": "<p>Content in Confluence storage format</p>",
      "representation": "storage"
    }
  }
}
```

### Markdown to Confluence Storage Format
Use `md2cf` library or a simple custom converter handling:
- Headings (`#` → `<h1>`)
- Code blocks (``` → `<ac:structured-macro ac:name="code">`)
- Bold/italic
- Links
- Unordered/ordered lists

### Page Hierarchy
```
SCRUM Space Root
├── Paperless-ngx Documentation
│   ├── Installation
│   ├── Configuration
│   ├── Usage
│   └── API Reference
├── Community Wiki
│   ├── Compatible Scanners
│   └── Related Projects
└── Architecture Decisions
    ├── ADR-001: Django over FastAPI for document processing
    ├── ADR-002: Celery for async task queue
    ├── ADR-003: PostgreSQL as primary database
    ├── ADR-004: Tesseract for OCR engine
    └── ADR-005: Angular for frontend framework
```

### Synthetic ADR Content
Each ADR follows a standard format:
```markdown
# ADR-00X: Title

## Status
Accepted

## Context
Why this decision needed to be made...

## Decision
What was decided...

## Consequences
What this means going forward...
```

Content should be realistic and reference actual paperless-ngx architectural
choices visible in the codebase — not invented fiction.

### Idempotency
Before creating a page, search for an existing page with the same title in the space:
`GET /wiki/rest/api/content?spaceKey=SCRUM&title=<url-encoded-title>`
If found, skip creation.

## Test Plan

`tests/unit/test_markdown_converter.py`:
- Assert headings convert correctly to Confluence storage format
- Assert fenced code blocks become Confluence code macros
- Assert links convert to Confluence link format

`tests/unit/test_confluence_hierarchy.py`:
- Assert page tree builder produces correct `ancestors` chains from a flat file list

## Files Created / Modified
```
data-import/
├── docs_to_confluence.py   (new)
├── md_to_confluence.py     (new — Markdown converter)
├── adrs/                   (new — 5 pre-written ADR markdown files)
│   ├── ADR-001-django.md
│   ├── ADR-002-celery.md
│   ├── ADR-003-postgres.md
│   ├── ADR-004-tesseract.md
│   └── ADR-005-angular.md
└── imported_pages.json     (created at runtime, gitignored)
.gitignore                  (updated)
tests/
└── unit/
    ├── test_markdown_converter.py
    └── test_confluence_hierarchy.py
```
