"""Utility helpers for the audiobook pipeline."""

from __future__ import annotations

import hashlib
import logging
import re
import time
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, Optional

from slugify import slugify
import yaml

LOGGER = logging.getLogger("audiobook")


def ensure_dir(path: Path) -> None:
    """Create a directory if it does not yet exist."""

    path.mkdir(parents=True, exist_ok=True)


def sha256_text(value: str) -> str:
    """Return the hex sha256 hash for the given text."""

    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def sha256_bytes(value: bytes) -> str:
    """Return the hex sha256 hash for the given bytes."""

    return hashlib.sha256(value).hexdigest()


def safe_filename(value: str, max_length: int = 128) -> str:
    """Slugify text for filesystem usage."""

    return slugify(value)[:max_length]


def load_yaml(path: Path) -> Dict[str, Any]:
    """Load YAML content from disk using safe loader."""

    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def human_sleep(seconds: float) -> None:
    """Sleep with logging to help debug rate limits."""

    LOGGER.debug("Sleeping for %.2f seconds", seconds)
    time.sleep(seconds)


def normalize_whitespace(text: str) -> str:
    """Normalize whitespace without breaking double newlines."""

    text = re.sub(r"\r\n", "\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def iter_chunks(sequence: Iterable[Any], size: int) -> Iterator[list[Any]]:
    """Yield chunked lists from a generic iterable."""

    chunk: list[Any] = []
    for item in sequence:
        chunk.append(item)
        if len(chunk) >= size:
            yield chunk
            chunk = []
    if chunk:
        yield chunk


def combine_path(*parts: str | Path) -> Path:
    """Return a combined path."""

    resolved: Path = Path(parts[0])
    for piece in parts[1:]:
        resolved = resolved / Path(piece)
    return resolved


def coalesce(*values: Optional[Any]) -> Optional[Any]:
    """Return the first non-None value."""

    for value in values:
        if value is not None:
            return value
    return None
