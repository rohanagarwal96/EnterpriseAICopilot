"""Convert Markdown to Confluence storage format using md2cf."""
import mistune
from md2cf.confluence_renderer import ConfluenceRenderer

_renderer = ConfluenceRenderer()
_md = mistune.Markdown(renderer=_renderer)


def convert(markdown_text: str) -> str:
    """Return Confluence storage format HTML from a Markdown string.

    Args:
        markdown_text: A string containing Markdown-formatted content.

    Returns:
        A string containing Confluence storage format XML/HTML suitable
        for use with the Confluence REST API ``storage`` representation.
    """
    _renderer.reinit()
    return _md(markdown_text) or ""
