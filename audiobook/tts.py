"""OpenAI TTS integration with caching and retries."""

from __future__ import annotations

import io
import logging
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List

from openai import OpenAI
from openai import error as openai_error

from . import cache
from .config import VoiceProfile
from .types import Chunk, UtteranceKind
from .utils import ensure_dir, human_sleep, sha256_text

LOGGER = logging.getLogger("audiobook.tts")


@dataclass
class TTSResult:
    chunk: Chunk
    output_path: Path
    from_cache: bool


class RateLimiter:
    """Simple rate limiter for TTS requests."""

    def __init__(self, per_minute: int) -> None:
        self.per_minute = max(1, per_minute)
        self.interval = 60.0 / self.per_minute
        self._last_call = 0.0

    def acquire(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_call
        if elapsed < self.interval:
            human_sleep(self.interval - elapsed)
        self._last_call = time.monotonic()


class Synthesizer:
    """High-level TTS synthesizer with caching."""

    def __init__(self, model: str, work_dir: Path, rate_limit: int) -> None:
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "OPENAI_API_KEY environment variable is required")
        self.client = OpenAI(api_key=api_key)
        self.model = model
        self.work_dir = work_dir
        self.rate_limiter = RateLimiter(rate_limit)
        ensure_dir(self.work_dir)

    def _output_path(self, chunk: Chunk) -> Path:
        chapter_dir = self.work_dir / f"{chunk.chapter_index:03d}"
        ensure_dir(chapter_dir)
        return chapter_dir / f"{chunk.chunk_id}.mp3"

    def _synthesize_remote(self, text: str, voice: str) -> bytes:
        attempts = 0
        backoff = 2.0
        while attempts < 5:
            try:
                self.rate_limiter.acquire()
                buffer = io.BytesIO()
                with self.client.audio.speech.with_streaming_response.create(
                    model=self.model,
                    voice=voice,
                    input=text,
                    format="mp3",
                ) as response:
                    for chunk in response.iter_bytes():
                        buffer.write(chunk)
                return buffer.getvalue()
            except (openai_error.RateLimitError, openai_error.APIError) as exc:
                attempts += 1
                LOGGER.warning(
                    "TTS attempt %s failed (%s). Retrying in %.1fs", attempts, exc, backoff)
                human_sleep(backoff)
                backoff *= 2
            except Exception:  # pragma: no cover - defensive catch
                LOGGER.exception("Unexpected error from OpenAI TTS")
                raise
        raise RuntimeError("Exceeded maximum retries for TTS request")

    def synthesize_chunk(
        self,
        chunk: Chunk,
        profile: VoiceProfile,
        skip_cache: bool = False,
        force: bool = False,
    ) -> TTSResult:
        """Render a chunk to disk, leveraging cache when possible."""

        normalized = chunk.text.strip()
        guidance_parts: List[str] = []
        if profile.style:
            guidance_parts.append(f"Style: {profile.style}")
        if profile.description:
            guidance_parts.append(profile.description.strip())
        if profile.emotional_range:
            guidance_parts.append(
                "Emotional range: " + ", ".join(profile.emotional_range))
        if profile.rate is not None:
            guidance_parts.append(
                f"Delivery rate multiplier: {profile.rate:.2f}")
        if profile.pitch is not None:
            guidance_parts.append(f"Pitch multiplier: {profile.pitch:.2f}")
        if profile.silence_ms_between_sentences is not None:
            guidance_parts.append(
                f"Pause about {profile.silence_ms_between_sentences}ms between sentences.")
        if profile.silence_ms_between_paragraphs is not None:
            guidance_parts.append(
                f"Pause about {profile.silence_ms_between_paragraphs}ms between paragraphs.")
        if profile.emphasize_dialogue_transitions and chunk.kind is UtteranceKind.SPEECH:
            guidance_parts.append(
                "Lean into transitions entering or exiting dialogue, signaling subtle shifts.")
        if guidance_parts:
            guidance_block = " ".join(guidance_parts)
            normalized = f"[voice-guidance] {guidance_block}\n{normalized}"

        voice = profile.voice or "alloy"
        cache_key = sha256_text(f"{self.model}|{voice}|{normalized}")
        cached_path = cache.get(cache_key) if not skip_cache else None

        output_path = self._output_path(chunk)
        if cached_path and not force:
            ensure_dir(output_path.parent)
            output_path.write_bytes(cached_path.read_bytes())
            chunk.filename = str(output_path)
            LOGGER.debug("Loaded chunk %s from cache", chunk.chunk_id)
            return TTSResult(chunk=chunk, output_path=output_path, from_cache=True)

        text_to_send = normalized
        audio_bytes = self._synthesize_remote(text_to_send, voice)
        cache.put(cache_key, audio_bytes)
        ensure_dir(output_path.parent)
        output_path.write_bytes(audio_bytes)
        chunk.filename = str(output_path)
        LOGGER.info("Synthesized chunk %s with voice %s",
                    chunk.chunk_id, voice)
        return TTSResult(chunk=chunk, output_path=output_path, from_cache=False)
