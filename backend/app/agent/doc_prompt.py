"""Helper to build the documentation generation agent prompt."""
from typing import Literal

from app.models.docs import DocGenerationRequest


def build_doc_prompt(request: DocGenerationRequest) -> str:
    """Build the user message for the documentation generation agent.

    Args:
        request: The documentation generation request.

    Returns:
        A formatted prompt string ready to be used as a HumanMessage.
    """
    parts = [f"Generate {request.format} documentation."]
    if request.file_path:
        parts.append(f"File: {request.file_path}")
    if request.symbol:
        parts.append(
            f"Symbol: {request.symbol} (document only this class/function)"
        )
    if request.source_code:
        parts.append(f"Source code:\n```\n{request.source_code}\n```")
    parts.append(_format_instructions(request.format))
    return "\n".join(parts)


def _format_instructions(fmt: Literal["docstring", "markdown", "confluence"]) -> str:
    """Return format-specific output instructions for the documentation generation prompt."""
    if fmt == "docstring":
        return 'Wrap output in triple-quotes ("""). Follow Google docstring style.'
    if fmt == "markdown":
        return (
            "Output a Markdown page with "
            "## Parameters, ## Returns, ## Example sections."
        )
    return (
        "Output Markdown — it will be converted to Confluence storage format automatically."
    )
