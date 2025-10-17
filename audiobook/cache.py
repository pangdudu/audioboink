"""Simple filesystem cache for synthesized audio."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Optional

from .utils import ensure_dir

CACHE_ROOT = Path.cwd() / ".cache" / "audiobook" / "tts"


def get_cache_path(cache_key: str) -> Path:
    """Return the on-disk path for a cache key."""

    ensure_dir(CACHE_ROOT)
    return CACHE_ROOT / f"{cache_key}.mp3"


def has(cache_key: str) -> bool:
    """Return True if cached audio exists."""

    return get_cache_path(cache_key).exists()


def get(cache_key: str) -> Optional[Path]:
    """Return cache path if present, else None."""

    path = get_cache_path(cache_key)
    return path if path.exists() else None


def put(cache_key: str, data: bytes) -> Path:
    """Persist synthesized bytes to cache."""

    path = get_cache_path(cache_key)
    ensure_dir(path.parent)
    path.write_bytes(data)
    return path


def clear() -> None:
    """Remove the cache directory."""

    if CACHE_ROOT.exists():
        shutil.rmtree(CACHE_ROOT)
