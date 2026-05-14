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
