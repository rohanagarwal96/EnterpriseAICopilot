"""Heading-based chunker for Markdown files."""
from pathlib import Path

from embeddings.chunkers import Chunk


def chunk(text: str, file_path: Path) -> list[Chunk]:
    """Split a Markdown file into chunks on ## heading boundaries."""
    lines = text.splitlines()
    sections: list[tuple[str, list[str], int]] = []  # (heading, body_lines, start_line)
    current_heading: str | None = None
    current_lines: list[str] = []
    start_line = 1

    for i, line in enumerate(lines, start=1):
        if line.startswith("## "):
            if current_heading is not None:
                sections.append((current_heading, current_lines, start_line))
            current_heading = line[3:].strip()
            current_lines = [line]
            start_line = i
        else:
            if current_heading is not None:
                current_lines.append(line)

    if current_heading is not None:
        sections.append((current_heading, current_lines, start_line))

    return [
        Chunk(
            text="\n".join(body),
            chunk_type="section",
            chunk_name=heading,
            line_start=ls,
            line_end=ls + len(body) - 1,
        )
        for heading, body, ls in sections
    ]
