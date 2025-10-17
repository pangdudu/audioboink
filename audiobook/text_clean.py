"""Routines to normalize raw chapter text."""

from __future__ import annotations

from collections import Counter
from typing import List

FANCY_QUOTES = {
    "“": '"',
    "”": '"',
    "‘": "'",
    "’": "'",
    "―": "-",
    "–": "-",
    "—": "-",
}


def _replace_fancy_quotes(text: str) -> str:
    for src, target in FANCY_QUOTES.items():
        text = text.replace(src, target)
    return text


def _strip_repeating_headers(text: str) -> str:
    lines: List[str] = [line.strip() for line in text.splitlines()]
    counts = Counter(line for line in lines if line)
    filtered: List[str] = []
    for line in lines:
        if not line:
            filtered.append("")
            continue
        if counts[line] > 4 and len(line) < 80:
            # Heuristic: repeated headers/footers appear many times.
            continue
        filtered.append(line)
    return "\n".join(filtered)


def _collapse_newlines(text: str) -> str:
    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")
    return text.strip()


def clean_text(text: str) -> str:
    """Apply heuristics to clean chapter text."""

    text = _replace_fancy_quotes(text)
    text = _strip_repeating_headers(text)
    text = _collapse_newlines(text)
    return text
