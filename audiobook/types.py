"""Shared dataclasses and enums."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Literal, Optional


class UtteranceKind(str, Enum):
    """Distinguish narration from speech."""

    NARRATION = "narration"
    SPEECH = "speech"


@dataclass(slots=True)
class Chapter:
    """Container for chapter metadata and text."""

    index: int
    title: str
    text: str
    word_count: int


@dataclass(slots=True)
class Utterance:
    """Single narration or spoken utterance."""

    kind: UtteranceKind
    text: str
    speaker: Optional[str]
    chapter_index: int
    position: int


@dataclass(slots=True)
class Chunk:
    """Chunk prepared for TTS synthesis."""

    chunk_id: str
    speaker: Optional[str]
    text: str
    kind: UtteranceKind
    chapter_index: int
    position: int
    filename: Optional[str] = None


VoiceName = str
VoiceStyle = Optional[str]
SpeakerName = Optional[str]
CacheKey = str
LanguageCode = Literal["en", "es", "fr", "de", "it", "pt", "ja", "ko", "zh"]
