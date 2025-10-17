"""Chapter metadata handling and M4B muxing."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Dict, Iterable, Tuple

from .types import Chapter
from .utils import ensure_dir


def _build_metadata(chapters: Iterable[Chapter], timings: Dict[int, Tuple[int, int]]) -> str:
    lines = [";FFMETADATA1"]
    ordered = []
    for chapter in chapters:
        if chapter.index in timings:
            ordered.append((timings[chapter.index][0], chapter))
    ordered.sort(key=lambda item: item[0])
    for start_ms, chapter in ordered:
        duration = timings[chapter.index][1]
        end_ms = start_ms + duration
        lines.append("[CHAPTER]")
        lines.append("TIMEBASE=1/1000")
        lines.append(f"START={start_ms}")
        lines.append(f"END={end_ms}")
        lines.append(f"title={chapter.title}")
    return "\n".join(lines)


def write_metadata_file(path: Path, chapters: Iterable[Chapter], timings: Dict[int, Tuple[int, int]]) -> Path:
    content = _build_metadata(chapters, timings)
    path.write_text(content, encoding="utf-8")
    return path


def build_m4b(
    mp3_path: Path,
    metadata_path: Path,
    output_dir: Path,
    bitrate: str,
    cover_path: Path | None = None,
) -> Path:
    ensure_dir(output_dir)
    output_path = output_dir / "book.m4b"
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(mp3_path),
        "-i",
        str(metadata_path),
        "-map_metadata",
        "1",
        "-c:a",
        "aac",
        "-b:a",
        bitrate,
        "-movflags",
        "use_metadata_tags",
    ]
    if cover_path:
        cmd.extend(["-i", str(cover_path), "-map", "0:a", "-map",
                   "2:v", "-disposition:v:0", "attached_pic"])
    cmd.extend(["-f", "ipod", str(output_path)])
    subprocess.run(cmd, check=True)
    return output_path
