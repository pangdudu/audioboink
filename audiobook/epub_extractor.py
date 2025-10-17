"""Extract chapters and text from EPUB files."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Tuple

from bs4 import BeautifulSoup
from ebooklib import ITEM_DOCUMENT, epub

from .cover import extract_cover
from .text_clean import clean_text
from .types import Chapter
from .utils import normalize_whitespace


def _html_to_text(html: bytes) -> str:
    """Convert raw HTML bytes to normalized text."""

    soup = BeautifulSoup(html, "lxml")
    for br in soup.find_all(["br", "hr"]):
        br.replace_with("\n")
    text = soup.get_text(separator="\n")
    return normalize_whitespace(text)


def extract_epub(epub_path: Path) -> Tuple[List[Chapter], Optional[Tuple[bytes, str]]]:
    """Return chapters and optional cover image from an EPUB file."""

    book = epub.read_epub(str(epub_path))
    chapters: List[Chapter] = []
    for idx, (item_id, _) in enumerate(book.spine):
        item = book.get_item_with_id(item_id)
        if item is None or item.get_type() != ITEM_DOCUMENT:
            continue
        text = _html_to_text(item.get_body_content())
        text = clean_text(text)
        title = item.get_name() or f"Chapter {idx + 1}"
        word_count = len(text.split())
        chapters.append(Chapter(index=idx, title=title,
                        text=text, word_count=word_count))
    cover = extract_cover(book)
    return chapters, cover
