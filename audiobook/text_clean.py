"""Routines to normalize raw chapter text."""

from __future__ import annotations

from collections import Counter
import re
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

DATE_HEADER_RE = re.compile(
    r"^(?:\*\s*)?(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\s+\d{1,2},\s+\d{4}\.?$",
    re.IGNORECASE,
)
READTIME_RE = re.compile(
    r"^(?:\*\s*)?\d+\s+(?:min|minute)s?\s+read\.?$",
    re.IGNORECASE,
)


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


def _strip_leading_metadata(text: str) -> str:
    lines = text.splitlines()
    cleaned: List[str] = []
    title_seen = False
    stripping_metadata = True
    for line in lines:
        stripped = line.strip()
        if not stripped:
            if not title_seen:
                continue
            if stripping_metadata:
                continue
            cleaned.append("")
            continue

        normalized = stripped.lstrip("* ")
        if not title_seen:
            cleaned.append(line)
            title_seen = True
            continue

        if stripping_metadata and (
            DATE_HEADER_RE.match(normalized) or READTIME_RE.match(normalized)
        ):
            continue

        stripping_metadata = False
        cleaned.append(line)

    return "\n".join(cleaned)


def clean_text(text: str) -> str:
    """Apply heuristics to clean chapter text."""

    text = _replace_fancy_quotes(text)
    text = _strip_repeating_headers(text)
    text = _strip_leading_metadata(text)
    text = _collapse_newlines(text)
    return text
