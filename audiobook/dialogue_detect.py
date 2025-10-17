"""Heuristic dialogue detection and speaker attribution."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Iterable, List, Optional

try:  # Optional heavy dependency
    import spacy  # type: ignore
except Exception:  # pragma: no cover - fallback
    spacy = None  # type: ignore

import nltk
from nltk.tokenize import sent_tokenize

from .config import VoiceConfig
from .types import Chapter, Utterance, UtteranceKind

LOGGER = logging.getLogger("audiobook.dialogue")

QUOTE_RE = re.compile(r'"([^"\n]{1,4000})"')
SINGLE_QUOTE_RE = re.compile(r"'([^'\n]{1,4000})'")
SPEECH_VERBS = (
    "said",
    "asked",
    "replied",
    "whispered",
    "shouted",
    "yelled",
    "answered",
    "murmured",
    "cried",
    "called",
    "responded",
    "added",
    "noted",
    "insisted",
)
AFTER_PATTERNS = [
    re.compile(
        r",\s*(?:the\s+)?(?P<speaker>[A-Z][\w\-]+(?:\s+[A-Z][\w\-]+)?)\s+(?:" + verb + ")", re.IGNORECASE)
    for verb in SPEECH_VERBS
]
AFTER_VERB_PATTERNS = [
    re.compile(
        rf"^(?:{verb})\s+(?:the\s+)?(?P<speaker>[A-Z][\w\-]+(?:\s+[A-Z][\w\-]+)?)",
        re.IGNORECASE,
    )
    for verb in SPEECH_VERBS
]
BEFORE_PATTERNS = [
    re.compile(
        r"(?P<speaker>[A-Z][\w\-]+(?:\s+[A-Z][\w\-]+)?)\s+(?:" + verb + r")\s*,?\s*$", re.IGNORECASE)
    for verb in SPEECH_VERBS
]


@dataclass(slots=True)
class SentenceInfo:
    text: str
    start: int
    end: int


def _ensure_punkt(language: str) -> bool:
    try:
        nltk.data.find("tokenizers/punkt")
        return True
    except LookupError:
        try:
            nltk.download("punkt", quiet=True)
            return True
        except Exception:  # pragma: no cover - offline fallback
            LOGGER.warning(
                "Falling back to regex sentence splitter; NLTK punkt unavailable")
            return False


def _sentence_spans(text: str, language: str) -> List[SentenceInfo]:
    if spacy is not None:
        try:
            nlp = spacy.load(f"{language}_core_web_sm")
        except OSError:
            nlp = None
        if nlp is not None:
            doc = nlp(text)
            return [SentenceInfo(sent.text, sent.start_char, sent.end_char) for sent in doc.sents]
    if _ensure_punkt(language):
        sentences = sent_tokenize(text)
    else:
        sentences = re.split(r"(?<=[.!?])\s+", text)
    spans: List[SentenceInfo] = []
    cursor = 0
    for sentence in sentences:
        start = text.find(sentence, cursor)
        end = start + len(sentence)
        spans.append(SentenceInfo(sentence, start, end))
        cursor = end
    return spans


def _canonical_speaker(raw: str, voice_config: VoiceConfig) -> Optional[str]:
    candidate = raw.strip().strip(",.;:!?")
    if not candidate:
        return None
    for character in voice_config.characters:
        if character.matches(candidate):
            return character.name
    return candidate


def _match_patterns(patterns: Iterable[re.Pattern[str]], text: str) -> Optional[str]:
    for pattern in patterns:
        match = pattern.search(text)
        if match:
            return match.group("speaker")
    return None


def _find_speaker(text: str, start: int, end: int, sentences: List[SentenceInfo], voice_config: VoiceConfig, last_speaker: Optional[str]) -> Optional[str]:
    window_after = text[end: min(len(text), end + 160)]
    speaker = _match_patterns(AFTER_PATTERNS, window_after)
    if speaker:
        return _canonical_speaker(speaker, voice_config)
    speaker = _match_patterns(AFTER_VERB_PATTERNS,
                              window_after.lstrip())
    if speaker:
        return _canonical_speaker(speaker, voice_config)
    window_before = text[max(0, start - 160): start]
    speaker = _match_patterns(BEFORE_PATTERNS, window_before)
    if speaker:
        return _canonical_speaker(speaker, voice_config)
    current_sentence = next(
        (sent for sent in sentences if sent.start <= start <= sent.end), None)
    if current_sentence:
        nearby = text[current_sentence.start: current_sentence.end]
        for verb in SPEECH_VERBS:
            pattern = re.compile(
                rf"(?P<speaker>[A-Z][\w\-]+(?:\s+[A-Z][\w\-]+)?)\s+{verb}", re.IGNORECASE
            )
            match = pattern.search(nearby)
            if match:
                return _canonical_speaker(match.group("speaker"), voice_config)
    previous_sentences = [sent for sent in sentences if sent.end <= start][-2:]
    for sent in reversed(previous_sentences):
        segment = text[sent.start: sent.end]
        speaker = _match_patterns(BEFORE_PATTERNS, segment)
        if speaker:
            return _canonical_speaker(speaker, voice_config)
    return last_speaker


def _strip_attribution_fragment(fragment: str) -> str:
    fragment = fragment.strip()
    if not fragment:
        return fragment
    pattern = re.compile(
        r"[A-Z][^,]{0,60}\s+(?:" + "|".join(SPEECH_VERBS) + ")\s*,?$", re.IGNORECASE)
    fragment = pattern.sub("", fragment).strip()
    fragment = fragment.lstrip(", ")
    return fragment


def detect_utterances(chapter: Chapter, voice_config: VoiceConfig, language: str = "en") -> List[Utterance]:
    """Return narration and speech tokens for a chapter."""

    text = chapter.text
    sentences = _sentence_spans(text, language)
    utterances: List[Utterance] = []
    last_end = 0
    last_speaker: Optional[str] = None
    position = 0

    matches = list(QUOTE_RE.finditer(text))

    for match in SINGLE_QUOTE_RE.finditer(text):
        start, end = match.span()
        before = text[start - 1] if start > 0 else ""
        after = text[end] if end < len(text) else ""
        if before.isalpha() or after.isalpha():
            continue  # Apostrophes rather than quotes.
        matches.append(match)

    matches.sort(key=lambda m: m.start())

    for match in matches:
        start, end = match.span()
        narration = _strip_attribution_fragment(text[last_end:start])
        if narration:
            utterances.append(
                Utterance(
                    kind=UtteranceKind.NARRATION,
                    text=narration,
                    speaker=None,
                    chapter_index=chapter.index,
                    position=position,
                )
            )
            position += 1
        speech = match.group(1).strip()
        if not speech:
            last_end = end
            continue
        speaker = _find_speaker(
            text, start, end, sentences, voice_config, last_speaker)
        utterances.append(
            Utterance(
                kind=UtteranceKind.SPEECH,
                text=speech,
                speaker=speaker,
                chapter_index=chapter.index,
                position=position,
            )
        )
        last_speaker = speaker
        position += 1
        last_end = end

    tail = _strip_attribution_fragment(text[last_end:])
    if tail:
        utterances.append(
            Utterance(
                kind=UtteranceKind.NARRATION,
                text=tail,
                speaker=None,
                chapter_index=chapter.index,
                position=position,
            )
        )

    if not utterances:
        utterances.append(
            Utterance(
                kind=UtteranceKind.NARRATION,
                text=text,
                speaker=None,
                chapter_index=chapter.index,
                position=0,
            )
        )

    return utterances


def preview_dialogues(chapter: Chapter, voice_config: VoiceConfig, n: int = 5, language: str = "en") -> List[Utterance]:
    """Return the first N speech utterances for inspection."""

    utterances = detect_utterances(chapter, voice_config, language)
    speeches = [utt for utt in utterances if utt.kind is UtteranceKind.SPEECH]
    return speeches[:n]
