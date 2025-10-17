"""Configuration loading helpers."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from rich.console import Console

from .types import VoiceName, VoiceStyle
from .utils import load_yaml

CONSOLE = Console()


@dataclass(slots=True)
class Settings:
    """Global application settings."""

    model: str = "gpt-4o-mini-tts"
    default_voice: VoiceName = "alloy"
    rate_limit_per_min: int = 60
    max_chars: int = 2400
    silence_ms_between_parts: int = 600
    silence_ms_between_chapters: int = 1000
    language: str = "en"
    output_bitrate: str = "96k"
    stage_directions: bool = False
    dry_run_limit: Optional[int] = None


@dataclass(slots=True)
class VoiceProfile:
    """Voice synthesis guidance for a single speaker."""

    voice: VoiceName = "alloy"
    style: VoiceStyle = None
    rate: Optional[float] = None
    pitch: Optional[float] = None
    description: Optional[str] = None
    emotional_range: Tuple[str, ...] = field(default_factory=tuple)
    silence_ms_between_sentences: Optional[int] = None
    silence_ms_between_paragraphs: Optional[int] = None
    emphasize_dialogue_transitions: bool = False

    def copy(self) -> VoiceProfile:
        return VoiceProfile(
            voice=self.voice,
            style=self.style,
            rate=self.rate,
            pitch=self.pitch,
            description=self.description,
            emotional_range=self.emotional_range,
            silence_ms_between_sentences=self.silence_ms_between_sentences,
            silence_ms_between_paragraphs=self.silence_ms_between_paragraphs,
            emphasize_dialogue_transitions=self.emphasize_dialogue_transitions,
        )


@dataclass(slots=True)
class CharacterVoice:
    """Mapping between detected speaker names and TTS voices."""

    name: str
    patterns: Tuple[str, ...]
    voice: VoiceName
    style: VoiceStyle = None
    rate: Optional[float] = None
    pitch: Optional[float] = None
    description: Optional[str] = None
    emotional_range: Tuple[str, ...] = field(default_factory=tuple)
    silence_ms_between_sentences: Optional[int] = None
    silence_ms_between_paragraphs: Optional[int] = None
    emphasize_dialogue_transitions: bool = False

    def matches(self, speaker: str) -> bool:
        return any(re.search(pattern, speaker, flags=re.IGNORECASE) for pattern in self.patterns)

    def profile(self) -> VoiceProfile:
        return VoiceProfile(
            voice=self.voice,
            style=self.style,
            rate=self.rate,
            pitch=self.pitch,
            description=self.description,
            emotional_range=self.emotional_range,
            silence_ms_between_sentences=self.silence_ms_between_sentences,
            silence_ms_between_paragraphs=self.silence_ms_between_paragraphs,
            emphasize_dialogue_transitions=self.emphasize_dialogue_transitions,
        )


@dataclass(slots=True)
class VoiceConfig:
    """Voice mapping configuration."""

    narrator: VoiceProfile = field(
        default_factory=lambda: VoiceProfile(voice="alloy", style="neutral"))
    characters: Tuple[CharacterVoice, ...] = field(default_factory=tuple)
    fallback: VoiceProfile = field(
        default_factory=lambda: VoiceProfile(voice="alloy"))

    def resolve(self, speaker: Optional[str]) -> VoiceProfile:
        """Return the configured profile for a speaker."""

        if speaker is None:
            return self.narrator.copy()
        for character in self.characters:
            if character.matches(speaker):
                return character.profile()
        return self.fallback.copy()

    @property
    def narrator_style(self) -> VoiceStyle:
        return self.narrator.style

    @narrator_style.setter
    def narrator_style(self, value: VoiceStyle) -> None:
        self.narrator.style = value

    @property
    def fallback_voice(self) -> VoiceName:
        return self.fallback.voice

    @fallback_voice.setter
    def fallback_voice(self, value: VoiceName) -> None:
        self.fallback.voice = value


def load_settings(path: Optional[Path]) -> Settings:
    """Load settings from yaml if available."""

    if path is None or not path.exists():
        return Settings()
    data = load_yaml(path)
    settings = Settings()
    for key, value in data.items():
        if hasattr(settings, key):
            setattr(settings, key, value)
    return settings


def load_voice_config(path: Optional[Path]) -> VoiceConfig:
    """Load voice mappings from yaml if available."""

    if path is None or not path.exists():
        return VoiceConfig()
    raw: Dict[str, Any] = load_yaml(path)

    def _float_or_none(value: Any) -> Optional[float]:
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    def _int_or_none(value: Any) -> Optional[int]:
        if value is None:
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    def _tuple_strings(value: Any) -> Tuple[str, ...]:
        if not value:
            return tuple()
        if isinstance(value, (list, tuple, set)):
            return tuple(str(item) for item in value if item is not None)
        return (str(value),)

    def _profile(source: Any, *, default_voice: VoiceName, default_style: VoiceStyle = None, base: Optional[VoiceProfile] = None) -> VoiceProfile:
        if isinstance(source, VoiceProfile):
            return source
        if isinstance(source, str):
            data: Dict[str, Any] = {"voice": source}
        else:
            data = dict(source or {})
        voice = data.get("voice") or (base.voice if base else default_voice)
        style = data.get("style") if "style" in data else (
            base.style if base else default_style)
        rate = _float_or_none(data.get("rate")) if "rate" in data else (
            base.rate if base else None)
        pitch = _float_or_none(data.get("pitch")) if "pitch" in data else (
            base.pitch if base else None)
        description = data.get("description") if "description" in data else (
            base.description if base else None)
        emotional_range = _tuple_strings(data.get("emotional_range")) if "emotional_range" in data else (
            base.emotional_range if base else tuple())
        silence_sent = _int_or_none(data.get("silence_ms_between_sentences")) if "silence_ms_between_sentences" in data else (
            base.silence_ms_between_sentences if base else None)
        silence_para = _int_or_none(data.get("silence_ms_between_paragraphs")) if "silence_ms_between_paragraphs" in data else (
            base.silence_ms_between_paragraphs if base else None)
        emphasize = bool(data.get("emphasize_dialogue_transitions")) if "emphasize_dialogue_transitions" in data else (
            base.emphasize_dialogue_transitions if base else False)
        return VoiceProfile(
            voice=voice,
            style=style,
            rate=rate,
            pitch=pitch,
            description=description,
            emotional_range=emotional_range,
            silence_ms_between_sentences=silence_sent,
            silence_ms_between_paragraphs=silence_para,
            emphasize_dialogue_transitions=emphasize,
        )

    fallback_data = raw.get("fallback")
    fallback_profile = _profile(
        fallback_data if fallback_data is not None else raw.get(
            "fallback_voice"),
        default_voice="alloy",
    )

    narrator_profile = _profile(
        raw.get("narrator"),
        default_voice=fallback_profile.voice,
        default_style="neutral",
        base=fallback_profile,
    )

    characters_data = raw.get("characters", []) or []
    characters: Tuple[CharacterVoice, ...] = tuple(
        CharacterVoice(
            name=item["name"],
            patterns=tuple(item.get("patterns", []) or [item["name"]]),
            voice=item.get("voice", fallback_profile.voice),
            style=item.get("style"),
            rate=_float_or_none(item.get("rate")),
            pitch=_float_or_none(item.get("pitch")),
            description=item.get("description"),
            emotional_range=_tuple_strings(item.get("emotional_range")),
            silence_ms_between_sentences=_int_or_none(
                item.get("silence_ms_between_sentences")),
            silence_ms_between_paragraphs=_int_or_none(
                item.get("silence_ms_between_paragraphs")),
            emphasize_dialogue_transitions=bool(
                item.get("emphasize_dialogue_transitions", False)),
        )
        for item in characters_data
        if isinstance(item, dict) and "name" in item
    )

    return VoiceConfig(
        narrator=narrator_profile,
        characters=characters,
        fallback=fallback_profile,
    )
