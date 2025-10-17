"""OpenAI TTS integration with caching and retries."""

from __future__ import annotations

import io
import logging
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from openai import OpenAI

try:  # openai>=1.0
    from openai import APIError, RateLimitError
except ImportError:  # pragma: no cover - legacy fallback
    from openai import error as openai_error  # type: ignore

    APIError = openai_error.APIError  # type: ignore[attr-defined]
    RateLimitError = openai_error.RateLimitError  # type: ignore[attr-defined]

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

    def _log_tts_payload(
        self,
        *,
        chunk_id: Optional[str],
        voice: str,
        instructions: Optional[str],
        text: str,
    ) -> None:
        preview_limit = 800
        preview = text if len(
            text) <= preview_limit else f"{text[:preview_limit]}…"
        LOGGER.debug(
            "TTS payload chunk=%s voice=%s chars=%d instructions=%s",
            chunk_id or "?",
            voice,
            len(text),
            instructions or "<none>",
        )
        LOGGER.debug("TTS text preview (chunk=%s): %s",
                     chunk_id or "?", preview)

    def _output_path(self, chunk: Chunk) -> Path:
        chapter_dir = self.work_dir / f"{chunk.chapter_index:03d}"
        ensure_dir(chapter_dir)
        return chapter_dir / f"{chunk.chunk_id}.mp3"

    def _synthesize_remote(
        self,
        text: str,
        voice: str,
        instructions: str | None = None,
        *,
        chunk_id: Optional[str] = None,
    ) -> bytes:
        attempts = 0
        backoff = 2.0
        while attempts < 5:
            try:
                self.rate_limiter.acquire()
                buffer = io.BytesIO()
                request_kwargs = {
                    "model": self.model,
                    "voice": voice,
                    "input": text,
                }
                if instructions:
                    request_kwargs["instructions"] = instructions
                try:
                    self._log_tts_payload(
                        chunk_id=chunk_id,
                        voice=voice,
                        instructions=request_kwargs.get("instructions"),
                        text=request_kwargs["input"],
                    )
                    with self.client.audio.speech.with_streaming_response.create(
                        **request_kwargs,
                        response_format="mp3",
                    ) as response:
                        for chunk in response.iter_bytes():
                            buffer.write(chunk)
                except TypeError as exc:
                    if "response_format" not in str(exc):
                        if "instructions" in str(exc) and instructions:
                            LOGGER.debug(
                                "TTS client rejected instructions parameter for chunk=%s; applying text preamble fallback.",
                                chunk_id or "?",
                            )
                            request_kwargs.pop("instructions", None)
                            text = (
                                "Voice direction (do not read aloud): "
                                f"{instructions} \nRead verbatim: {text}"
                            )
                            request_kwargs["input"] = text
                        else:
                            raise
                    # Older OpenAI SDKs expect `format` instead of `response_format`.
                    self._log_tts_payload(
                        chunk_id=chunk_id,
                        voice=voice,
                        instructions=request_kwargs.get("instructions"),
                        text=request_kwargs["input"],
                    )
                    with self.client.audio.speech.with_streaming_response.create(
                        **request_kwargs,
                        format="mp3",
                    ) as response:
                        for chunk in response.iter_bytes():
                            buffer.write(chunk)
                return buffer.getvalue()
            except (RateLimitError, APIError) as exc:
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

        narration_text = chunk.text.strip()
        instruction_parts: List[str] = []
        if profile.style:
            instruction_parts.append(f"style: {profile.style}")
        if profile.description:
            instruction_parts.append(f"desc: {profile.description.strip()}")
        if profile.emotional_range:
            instruction_parts.append(
                "mood: " + ", ".join(profile.emotional_range))
        if profile.rate is not None:
            instruction_parts.append(f"rate~{profile.rate:.2f}")
        if profile.pitch is not None:
            instruction_parts.append(f"pitch~{profile.pitch:.2f}")
        if profile.silence_ms_between_sentences is not None:
            instruction_parts.append(
                f"pauses.sentences={profile.silence_ms_between_sentences}ms")
        if profile.silence_ms_between_paragraphs is not None:
            instruction_parts.append(
                f"pauses.paragraphs={profile.silence_ms_between_paragraphs}ms")
        if profile.emphasize_dialogue_transitions and chunk.kind is UtteranceKind.SPEECH:
            instruction_parts.append("emphasize dialogue transitions")
        guidance_block = " | ".join(
            instruction_parts) if instruction_parts else None

        voice = profile.voice or "alloy"
        cache_key = sha256_text(
            "|".join(
                filter(None, [self.model, voice, guidance_block, narration_text]))
        )
        cached_path = cache.get(cache_key) if not skip_cache else None

        output_path = self._output_path(chunk)
        if cached_path and not force:
            ensure_dir(output_path.parent)
            output_path.write_bytes(cached_path.read_bytes())
            chunk.filename = str(output_path)
            LOGGER.debug("Loaded chunk %s from cache", chunk.chunk_id)
            return TTSResult(chunk=chunk, output_path=output_path, from_cache=True)

        text_to_send = narration_text
        audio_bytes = self._synthesize_remote(
            text_to_send,
            voice,
            guidance_block,
            chunk_id=chunk.chunk_id,
        )
        cache.put(cache_key, audio_bytes)
        ensure_dir(output_path.parent)
        output_path.write_bytes(audio_bytes)
        chunk.filename = str(output_path)
        LOGGER.info("Synthesized chunk %s with voice %s",
                    chunk.chunk_id, voice)
        return TTSResult(chunk=chunk, output_path=output_path, from_cache=False)
