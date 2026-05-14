def adf_to_text(node: dict) -> str:
    """Recursively convert an Atlassian Document Format node to plain text."""
    node_type = node.get("type", "")
    if node_type == "text":
        return node.get("text", "")
    if node_type == "hardBreak":
        return "\n"
    children = node.get("content", [])
    parts = [adf_to_text(child) for child in children]
    separator = "\n" if node_type in ("paragraph", "heading", "listItem") else " "
    text = separator.join(p for p in parts if p)
    return text
