"""Confluence MCP tool functions.

Each function catches ``httpx.HTTPStatusError`` and ``httpx.RequestError`` and
returns a human-readable error string rather than propagating exceptions.  This
keeps the LangChain agent loop stable when Confluence is unavailable.
"""

import base64

import httpx
from bs4 import BeautifulSoup

from config import get_settings


def get_confluence_client() -> httpx.AsyncClient:
    """Return a configured ``httpx.AsyncClient`` for the Confluence REST API.

    The client uses HTTP Basic authentication (email + API token) encoded in
    Base64 per Atlassian's requirements.  A factory function (not a module-level
    singleton) is used so tests can patch ``tools.get_confluence_client``
    cleanly.
    """
    s = get_settings()
    token = base64.b64encode(
        f"{s.atlassian_email}:{s.atlassian_api_token}".encode()
    ).decode()
    return httpx.AsyncClient(
        base_url=f"https://{s.atlassian_domain}",
        headers={"Authorization": f"Basic {token}", "Accept": "application/json"},
        timeout=15.0,
    )


def _strip_html(html: str) -> str:
    """Remove HTML tags and return plain text using stdlib html.parser."""
    return BeautifulSoup(html, "html.parser").get_text(separator=" ", strip=True)


async def search_confluence(query: str) -> str:
    """Search Confluence pages in the configured space using CQL.

    Args:
        query: Free-text search term forwarded to Confluence CQL.

    Returns:
        A numbered list of matching pages with title, id, excerpt, and URL,
        or an error string if the request fails.
    """
    s = get_settings()
    try:
        async with get_confluence_client() as client:
            resp = await client.get(
                "/wiki/rest/api/content/search",
                params={
                    "cql": f'space={s.confluence_space_key} AND text~"{query}"',
                    "limit": 10,
                },
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as exc:
        return f"Error: Confluence returned {exc.response.status_code}"
    except httpx.RequestError as exc:
        return f"Error: Could not reach Confluence — {exc}"

    results = data.get("results", [])
    if not results:
        return f"No Confluence results for: {query!r}"

    lines = []
    for i, r in enumerate(results, 1):
        excerpt = r.get("_excerpt", "")
        lines.append(
            f"[{i}] {r['title']} (id: {r['id']})\n"
            f"Excerpt: {excerpt}\n"
            f"URL: {r.get('url', '')}"
        )
    return "\n\n".join(lines)


async def get_page(page_id: str) -> str:
    """Retrieve a single Confluence page by its numeric ID.

    HTML body storage format is stripped to plain text before returning.

    Args:
        page_id: The Confluence page ID (numeric string).

    Returns:
        Markdown-style ``# Title\\n\\n<plain text body>`` or an error string.
    """
    try:
        async with get_confluence_client() as client:
            resp = await client.get(
                f"/wiki/rest/api/content/{page_id}",
                params={"expand": "body.storage"},
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as exc:
        return f"Error: Confluence returned {exc.response.status_code}"
    except httpx.RequestError as exc:
        return f"Error: Could not reach Confluence — {exc}"

    title = data.get("title", "Unknown")
    html = data.get("body", {}).get("storage", {}).get("value", "")
    return f"# {title}\n\n{_strip_html(html)}"


async def get_page_by_title(title: str) -> str:
    """Retrieve a Confluence page by its exact title within the configured space.

    Args:
        title: The exact page title to look up.

    Returns:
        Markdown-style ``# Title\\n\\n<plain text body>``, a not-found message,
        or an error string.
    """
    s = get_settings()
    try:
        async with get_confluence_client() as client:
            resp = await client.get(
                "/wiki/rest/api/content",
                params={
                    "spaceKey": s.confluence_space_key,
                    "title": title,
                    "expand": "body.storage",
                },
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as exc:
        return f"Error: Confluence returned {exc.response.status_code}"
    except httpx.RequestError as exc:
        return f"Error: Could not reach Confluence — {exc}"

    results = data.get("results", [])
    if not results:
        return f"Page not found: {title!r}"
    page = results[0]
    html = page.get("body", {}).get("storage", {}).get("value", "")
    return f"# {page['title']}\n\n{_strip_html(html)}"


async def list_space_pages() -> str:
    """List root-level pages in the configured Confluence space.

    Returns:
        A numbered list of page titles and IDs, or an error string.
    """
    s = get_settings()
    try:
        async with get_confluence_client() as client:
            resp = await client.get(
                f"/wiki/rest/api/space/{s.confluence_space_key}/content/page",
                params={"depth": "root", "limit": 50},
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as exc:
        return f"Error: Confluence returned {exc.response.status_code}"
    except httpx.RequestError as exc:
        return f"Error: Could not reach Confluence — {exc}"

    pages = data.get("page", {}).get("results", [])
    if not pages:
        return "No pages found in space."
    return "\n".join(
        f"[{i}] {p['title']} (id: {p['id']})" for i, p in enumerate(pages, 1)
    )
