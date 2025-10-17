"""Cover extraction helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Tuple

from ebooklib import ITEM_IMAGE, epub

from .utils import ensure_dir


def extract_cover(book: epub.EpubBook) -> Optional[Tuple[bytes, str]]:
    """Return (bytes, mimetype) for the cover if available."""

    for item in book.get_items_of_type(ITEM_IMAGE):
        name = (item.get_name() or "").lower()
        if "cover" in name:
            return item.get_content(), item.media_type
    return None


def save_cover(data: bytes, mimetype: str, output_dir: Path) -> Path:
    """Persist cover art to disk, choosing extension by mimetype."""

    ensure_dir(output_dir)
    extension = ".jpg" if mimetype.lower(
    ) in {"image/jpeg", "image/jpg"} else ".png"
    path = output_dir / f"cover{extension}"
    path.write_bytes(data)
    return path
