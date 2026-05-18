import base64

import httpx

from adf_parser import adf_to_text
from config import get_settings


def get_jira_client() -> httpx.AsyncClient:
    """Return a new httpx AsyncClient configured for Jira Basic Auth."""
    s = get_settings()
    token = base64.b64encode(f"{s.atlassian_email}:{s.atlassian_api_token}".encode()).decode()
    return httpx.AsyncClient(
        base_url=f"https://{s.atlassian_domain}",
        headers={"Authorization": f"Basic {token}", "Accept": "application/json"},
        timeout=15.0,
    )


def _format_issue(key: str, fields: dict) -> str:
    """Format a Jira issue dict as a human-readable string."""
    description_adf = fields.get("description") or {}
    description = adf_to_text(description_adf) if description_adf else "(no description)"
    labels = ", ".join(fields.get("labels", [])) or "none"
    return (
        f"[{key}] {fields.get('summary', '')}\n"
        f"Status: {fields.get('status', {}).get('name', '?')} | Labels: {labels}\n"
        f"Created: {fields.get('created', '?')[:10]}\n"
        f"Description: {description[:300]}"
    )


async def search_jira(query: str) -> str:
    """Search Jira using JQL full-text search."""
    s = get_settings()
    jql = f'project={s.jira_project_key} AND text~"{query}" ORDER BY updated DESC'
    try:
        async with get_jira_client() as client:
            resp = await client.post(
                "/rest/api/3/search/jql",
                json={"jql": jql, "maxResults": 10,
                      "fields": ["summary", "status", "labels", "created", "description"]},
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as exc:
        return f"Error: Jira returned {exc.response.status_code}"
    except httpx.RequestError as exc:
        return f"Error: Could not reach Jira — {exc}"

    issues = data.get("issues", [])
    if not issues:
        return f"No Jira results for: {query!r}"
    return "\n\n".join(_format_issue(i["key"], i["fields"]) for i in issues)


async def get_issue(issue_key: str) -> str:
    """Retrieve full details for a single Jira issue by key."""
    try:
        async with get_jira_client() as client:
            resp = await client.get(
                f"/rest/api/3/issue/{issue_key}",
                params={"fields": "summary,description,status,labels,created,updated"},
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as exc:
        return f"Error: Jira returned {exc.response.status_code}"
    except httpx.RequestError as exc:
        return f"Error: Could not reach Jira — {exc}"

    return _format_issue(data["key"], data["fields"])


async def list_open_issues(label: str = "") -> str:
    """List open Jira issues, optionally filtered by label."""
    s = get_settings()
    label_clause = f' AND labels="{label}"' if label else ""
    jql = f"project={s.jira_project_key} AND status=Open{label_clause} ORDER BY created DESC"
    try:
        async with get_jira_client() as client:
            resp = await client.post(
                "/rest/api/3/search/jql",
                json={"jql": jql, "maxResults": 25,
                      "fields": ["summary", "status", "labels", "created", "description"]},
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as exc:
        return f"Error: Jira returned {exc.response.status_code}"
    except httpx.RequestError as exc:
        return f"Error: Could not reach Jira — {exc}"

    issues = data.get("issues", [])
    if not issues:
        return "No open issues found."
    return "\n\n".join(_format_issue(i["key"], i["fields"]) for i in issues)


async def get_recent_issues(days: int = 7) -> str:
    """List Jira issues updated in the last N days."""
    s = get_settings()
    jql = f"project={s.jira_project_key} AND updated >= -{days}d ORDER BY updated DESC"
    try:
        async with get_jira_client() as client:
            resp = await client.post(
                "/rest/api/3/search/jql",
                json={"jql": jql, "maxResults": 20,
                      "fields": ["summary", "status", "labels", "created", "updated", "description"]},
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as exc:
        return f"Error: Jira returned {exc.response.status_code}"
    except httpx.RequestError as exc:
        return f"Error: Could not reach Jira — {exc}"

    issues = data.get("issues", [])
    if not issues:
        return f"No issues updated in the last {days} days."
    return "\n\n".join(_format_issue(i["key"], i["fields"]) for i in issues)
