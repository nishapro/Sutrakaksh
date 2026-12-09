"""Output normalization helpers for auto-grading."""
from __future__ import annotations


def normalize_output(text: str | None) -> str:
    """
    Normalize program stdout for fair school-level comparison.

    Strips trailing whitespace on every line and trailing blank lines so students
    do not fail over a stray trailing space or newline.
    """
    if not text:
        return ""
    normalized_lines = [line.rstrip() for line in text.replace("\r\n", "\n").splitlines()]
    while normalized_lines and normalized_lines[-1] == "":
        normalized_lines.pop()
    return "\n".join(normalized_lines)
