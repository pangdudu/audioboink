"""Assemble synthesized chunks into final audio files."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

from pydub import AudioSegment

from .types import Chapter
from .tts import TTSResult
from .utils import ensure_dir


def _safe_filename(text: str) -> str:
    slug = "".join(char if char.isalnum() or char in {"-", "_"}
                   else "-" for char in text.strip().replace(" ", "-"))
    slug = slug.strip("-") or "chapter"
    return slug[:80]


def assemble_book(
    chapters: Iterable[Chapter],
    chunk_results: Iterable[TTSResult],
    output_dir: Path,
    silence_ms_between_parts: int,
    silence_ms_between_chapters: int,
    bitrate: str,
) -> Tuple[Path, Dict[int, Tuple[int, int]]]:
    """Join chapter audio and return mp3 path plus chapter timing (start, duration)."""

    ensure_dir(output_dir)
    by_chapter: Dict[int, List[AudioSegment]] = defaultdict(list)
    silence_part = AudioSegment.silent(duration=silence_ms_between_parts)
    silence_chapter = AudioSegment.silent(duration=silence_ms_between_chapters)

    for result in sorted(chunk_results, key=lambda item: (item.chunk.chapter_index, item.chunk.position)):
        segment = AudioSegment.from_file(result.output_path, format="mp3")
        by_chapter[result.chunk.chapter_index].append(segment)

    ensure_dir(output_dir / "chapters")

    combined = AudioSegment.silent(duration=0)
    chapter_timings: Dict[int, Tuple[int, int]] = {}
    running_ms = 0

    chapter_list = list(chapters)
    ordered_chapters = [
        chapter for chapter in chapter_list if by_chapter.get(chapter.index)]

    for idx, chapter in enumerate(ordered_chapters):
        chapter_segments = by_chapter.get(chapter.index, []) or []
        chapter_audio = AudioSegment.silent(duration=0)
        for seg_idx, segment in enumerate(chapter_segments):
            if seg_idx > 0:
                chapter_audio += silence_part
            chapter_audio += segment
        chapter_timings[chapter.index] = (running_ms, len(chapter_audio))
        chapter_dir = output_dir / "chapters"
        ensure_dir(chapter_dir)
        chapter_filename = _safe_filename(
            f"{chapter.index:03d}-{chapter.title}")
        chapter_path = chapter_dir / f"{chapter_filename}.mp3"
        chapter_audio.export(str(chapter_path), format="mp3", bitrate=bitrate)
        combined += chapter_audio
        running_ms += len(chapter_audio)
        if idx < len(ordered_chapters) - 1:
            combined += silence_chapter
            running_ms += silence_ms_between_chapters

    output_path = output_dir / "book.mp3"
    combined.export(str(output_path), format="mp3", bitrate=bitrate)
    return output_path, chapter_timings
