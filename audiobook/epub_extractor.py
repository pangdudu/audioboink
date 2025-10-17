"""Extract chapters and text from EPUB files."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, List, Optional, Tuple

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


def _flatten_toc(entries: Iterable) -> Iterable[epub.Link]:
    for entry in entries:
        if isinstance(entry, epub.Link):
            yield entry
        elif isinstance(entry, epub.Section):
            yield from _flatten_toc(entry.subitems)


def extract_epub(epub_path: Path) -> Tuple[List[Chapter], Optional[Tuple[bytes, str]]]:
    """Return chapters and optional cover image from an EPUB file."""

    book = epub.read_epub(str(epub_path))
    chapters: List[Chapter] = []

    spine_doc_ids: List[str] = []
    id_to_item: dict[str, epub.EpubHtml] = {}
    for item_id, _ in book.spine:
        item = book.get_item_with_id(item_id)
        if item is None or item.get_type() != ITEM_DOCUMENT:
            continue
        doc_id = item.get_id()
        spine_doc_ids.append(doc_id)
        id_to_item[doc_id] = item

    id_to_spine_index = {doc_id: idx for idx,
                         doc_id in enumerate(spine_doc_ids)}

    toc_entries: List[Tuple[int, str, str]] = []
    for link in _flatten_toc(book.toc):
        href = link.href.split("#", 1)[0]
        item = book.get_item_with_href(href)
        if item is None or item.get_type() != ITEM_DOCUMENT:
            continue
        doc_id = item.get_id()
        spine_idx = id_to_spine_index.get(doc_id)
        if spine_idx is None:
            continue
        title = link.title or item.get_name() or doc_id
        toc_entries.append((spine_idx, doc_id, title))

    toc_entries.sort(key=lambda entry: entry[0])

    if not toc_entries:
        for doc_id in spine_doc_ids:
            item = id_to_item[doc_id]
            title = item.get_name() or f"Chapter {len(chapters) + 1}"
            text = clean_text(_html_to_text(item.get_body_content()))
            word_count = len(text.split())
            chapters.append(
                Chapter(
                    index=len(chapters),
                    title=title,
                    text=text,
                    word_count=word_count,
                )
            )
        cover = extract_cover(book)
        return chapters, cover

    seen_doc_ids: set[str] = set()
    for idx, (start_idx, _doc_id, title) in enumerate(toc_entries):
        next_start = toc_entries[idx + 1][0] if idx + \
            1 < len(toc_entries) else len(spine_doc_ids)
        doc_ids: List[str] = []
        for spine_position in range(start_idx, next_start):
            current_id = spine_doc_ids[spine_position]
            if current_id in seen_doc_ids:
                continue
            doc_ids.append(current_id)
            seen_doc_ids.add(current_id)
        if not doc_ids:
            continue
        text_parts: List[str] = []
        for current_id in doc_ids:
            item = id_to_item[current_id]
            text = clean_text(_html_to_text(item.get_body_content()))
            if text:
                text_parts.append(text)
        combined_text = "\n\n".join(text_parts).strip()
        if not combined_text:
            continue
        word_count = len(combined_text.split())
        chapters.append(
            Chapter(
                index=len(chapters),
                title=title,
                text=combined_text,
                word_count=word_count,
            )
        )
    cover = extract_cover(book)
    return chapters, cover
