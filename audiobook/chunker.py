"""Convert utterances into TTS-friendly chunks."""

from __future__ import annotations

import re
from typing import Iterable, List, Optional

from .types import Chunk, Utterance, UtteranceKind

SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def _split_long_text(text: str, max_chars: int) -> List[str]:
    if len(text) <= max_chars:
        return [text]
    parts: List[str] = []
    sentences = SENTENCE_SPLIT_RE.split(text)
    buffer = ""
    for sentence in sentences:
        if not sentence:
            continue
        candidate = (buffer + " " +
                     sentence).strip() if buffer else sentence.strip()
        if len(candidate) <= max_chars:
            buffer = candidate
            continue
        if buffer:
            parts.append(buffer.strip())
        if len(sentence) <= max_chars:
            buffer = sentence.strip()
        else:
            for i in range(0, len(sentence), max_chars):
                chunk = sentence[i: i + max_chars].strip()
                if chunk:
                    parts.append(chunk)
            buffer = ""
    if buffer:
        parts.append(buffer.strip())
    return [part for part in parts if part]


def _stage_prefix(kind: UtteranceKind, speaker: Optional[str]) -> str:
    if kind is UtteranceKind.NARRATION:
        return "[narrator] "
    if speaker:
        return f"[{speaker}] "
    return "[dialogue] "


def chunk_utterances(
    utterances: Iterable[Utterance],
    max_chars: int,
    stage_directions: bool = False,
) -> List[Chunk]:
    """Combine utterances into bounded chunks."""

    chunks: List[Chunk] = []
    buffer_text: List[str] = []
    buffer_len = 0
    buffer_speaker: Optional[str] = None
    buffer_kind: Optional[UtteranceKind] = None
    buffer_chapter_index = 0
    counter = 0

    def flush_buffer() -> None:
        nonlocal buffer_text, buffer_len, buffer_speaker, buffer_kind, counter, buffer_chapter_index
        if not buffer_text:
            return
        chunks.append(
            Chunk(
                chunk_id=f"{buffer_chapter_index:03d}-{counter:04d}",
                speaker=buffer_speaker,
                text=" ".join(buffer_text).strip(),
                kind=buffer_kind or UtteranceKind.NARRATION,
                chapter_index=buffer_chapter_index,
                position=counter,
            )
        )
        counter += 1
        buffer_text = []
        buffer_len = 0
        buffer_speaker = None
        buffer_kind = None
    buffer_chapter_index = 0

    for utterance in utterances:
        base_text = utterance.text.strip()
        if not base_text:
            continue
        prefix = _stage_prefix(
            utterance.kind, utterance.speaker) if stage_directions else ""
        text = f"{prefix}{base_text}" if prefix else base_text
        segments = _split_long_text(text, max_chars)
        for segment in segments:
            segment = segment.strip()
            if not segment:
                continue
            if (
                buffer_text
                and buffer_speaker == utterance.speaker
                and buffer_kind == utterance.kind
                and buffer_len + len(segment) + 1 <= max_chars
            ):
                buffer_text.append(segment)
                buffer_len += len(segment) + 1
                continue
            flush_buffer()
            buffer_text = [segment]
            buffer_len = len(segment)
            buffer_speaker = utterance.speaker
            buffer_kind = utterance.kind
            buffer_chapter_index = utterance.chapter_index
    flush_buffer()
    return chunks
