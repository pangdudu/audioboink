"""Entry point for the audiobook CLI."""

from __future__ import annotations

import logging
import shutil
import tempfile
from pathlib import Path
from typing import List, Optional

import typer
from rich.console import Console
from rich.progress import Progress

from . import cache
from .audio_assemble import assemble_book
from .chapters import build_m4b, write_metadata_file
from .config import Settings, VoiceConfig, VoiceProfile, load_settings, load_voice_config
from .dialogue_detect import detect_utterances, preview_dialogues
from .epub_extractor import extract_epub
from .chunker import chunk_utterances
from .cover import save_cover
from .tts import Synthesizer
from .utils import ensure_dir

LOGGER = logging.getLogger("audiobook.cli")
console = Console()
app = typer.Typer(name="audiobook",
                  help="Convert EPUB files into multi-voice audiobooks.")
voices_app = typer.Typer(name="voices")
cache_app = typer.Typer(name="cache")
probe_app = typer.Typer(name="probe")
app.add_typer(voices_app, name="voices")
app.add_typer(cache_app, name="cache")
app.add_typer(probe_app, name="probe")


def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")


def _apply_overrides(
    settings: Settings,
    default_voice: Optional[str],
    max_chars: Optional[int],
    language: Optional[str],
    dry_run_limit: Optional[int],
) -> Settings:
    if default_voice:
        settings.default_voice = default_voice
    if max_chars is not None:
        settings.max_chars = max_chars
    if language:
        settings.language = language
    if dry_run_limit is not None:
        settings.dry_run_limit = dry_run_limit
    return settings


def _apply_voice_overrides(voices: VoiceConfig, default_voice: Optional[str]) -> VoiceConfig:
    if default_voice:
        voices.narrator.voice = default_voice
        voices.fallback.voice = default_voice
    return voices


def _print_profile_details(profile: VoiceProfile, *, patterns: Optional[List[str]] = None) -> None:
    parts = [f"voice={profile.voice}"]
    if profile.style:
        parts.append(f"style={profile.style}")
    if profile.rate is not None:
        parts.append(f"rate={profile.rate}")
    if profile.pitch is not None:
        parts.append(f"pitch={profile.pitch}")
    if patterns:
        parts.append(f"patterns={patterns}")
    if profile.silence_ms_between_sentences is not None:
        parts.append(
            f"silence_ms_between_sentences={profile.silence_ms_between_sentences}")
    if profile.silence_ms_between_paragraphs is not None:
        parts.append(
            f"silence_ms_between_paragraphs={profile.silence_ms_between_paragraphs}")
    if profile.emphasize_dialogue_transitions:
        parts.append("emphasize_dialogue_transitions=True")
    console.print("  " + ", ".join(parts))
    if profile.description:
        console.print(f"  description: {profile.description}")
    if profile.emotional_range:
        console.print(f"  emotional_range: {list(profile.emotional_range)}")


@app.callback()
def main(verbose: bool = typer.Option(False, "--verbose", help="Enable debug logging.")) -> None:
    _configure_logging(verbose)


@app.command("from-epub")
def from_epub(
    epub: Path = typer.Option(..., exists=True,
                              readable=True, help="Path to the source EPUB."),
    out_dir: Path = typer.Option(...,
                                 help="Directory where output is written."),
    m4b: bool = typer.Option(
        False, "--m4b", help="Generate an M4B container with chapters."),
    bitrate: Optional[str] = typer.Option(
        None, "--bitrate", help="Target audio bitrate."),
    default_voice: Optional[str] = typer.Option(
        None, "--default-voice", help="Override narrator voice."),
    voices_path: Optional[Path] = typer.Option(
        None, "--voices", help="Voice mapping YAML"),
    settings_path: Optional[Path] = typer.Option(
        None, "--settings", help="Settings YAML"),
    max_chars: Optional[int] = typer.Option(
        None, "--max-chars", help="Max characters per chunk."),
    language: Optional[str] = typer.Option(
        None, "--language", help="Language code for sentence splitting."),
    force: bool = typer.Option(
        False, "--force", help="Re-synthesize even if cached audio exists."),
    skip_cache: bool = typer.Option(
        False, "--skip-cache", help="Do not read from cache when synthesizing."),
    dry_run_limit: Optional[int] = typer.Option(
        None,
        "--dry-run-limit",
        help="Maximum characters to synthesize before stopping (for dry runs).",
    ),
) -> None:
    """Convert an EPUB file into audio."""

    ensure_dir(out_dir)
    work_dir = out_dir / "work"
    if force and work_dir.exists():
        shutil.rmtree(work_dir)
    ensure_dir(work_dir)

    settings = _apply_overrides(
        load_settings(settings_path),
        default_voice,
        max_chars,
        language,
        dry_run_limit,
    )
    voices = _apply_voice_overrides(
        load_voice_config(voices_path), settings.default_voice)

    chapters, cover = extract_epub(epub)
    console.print(f"Loaded {len(chapters)} chapters from {epub.name}")

    synth = Synthesizer(settings.model, work_dir, settings.rate_limit_per_min)

    results = []
    total_chars_emitted = 0
    dry_run_limit = settings.dry_run_limit
    dry_run_reached = False

    with Progress() as progress:
        task = progress.add_task("Synthesizing", total=len(chapters))
        for chapter in chapters:
            utterances = detect_utterances(chapter, voices, settings.language)
            chapter_chunks = chunk_utterances(
                utterances, settings.max_chars, stage_directions=settings.stage_directions)
            LOGGER.info(
                "Preparing chapter %03d: '%s' word_count=%d chunks=%d",
                chapter.index,
                chapter.title,
                chapter.word_count,
                len(chapter_chunks),
            )
            preview = chapter.text.strip()
            if preview:
                max_preview = 400
                display = preview[:max_preview]
                if len(preview) > max_preview:
                    display += "…"
                LOGGER.debug(
                    "Chapter %03d preview: %s",
                    chapter.index,
                    display,
                )
            for chunk in chapter_chunks:
                if dry_run_limit is not None and total_chars_emitted >= dry_run_limit:
                    dry_run_reached = True
                    break
                profile = voices.resolve(chunk.speaker)
                if not profile.voice:
                    profile.voice = settings.default_voice
                result = synth.synthesize_chunk(
                    chunk,
                    profile=profile,
                    skip_cache=skip_cache,
                    force=force,
                )
                results.append(result)
                total_chars_emitted += len(chunk.text)
            if dry_run_reached:
                break
            progress.advance(task)
        if dry_run_reached:
            LOGGER.info(
                "Dry run limit %d characters reached; stopping synthesis early.",
                dry_run_limit,
            )

    mp3_path, chapter_timings = assemble_book(
        chapters=chapters,
        chunk_results=results,
        output_dir=out_dir,
        silence_ms_between_parts=settings.silence_ms_between_parts,
        silence_ms_between_chapters=settings.silence_ms_between_chapters,
        bitrate=bitrate or settings.output_bitrate,
    )
    console.print(f"Created {mp3_path}")

    metadata_path: Optional[Path] = None
    if m4b:
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".txt") as handle:
            metadata_path = Path(handle.name)
        write_metadata_file(metadata_path, chapters, chapter_timings)
        cover_path = None
        if cover:
            cover_path = save_cover(cover[0], cover[1], out_dir)
            console.print(f"Saved cover art to {cover_path}")
        m4b_path = build_m4b(
            mp3_path=mp3_path,
            metadata_path=metadata_path,
            output_dir=out_dir,
            bitrate=bitrate or settings.output_bitrate,
            cover_path=cover_path,
        )
        console.print(f"Created {m4b_path}")
        metadata_path.unlink(missing_ok=True)
    elif cover:
        cover_path = save_cover(cover[0], cover[1], out_dir)
        console.print(f"Saved cover art to {cover_path}")


@voices_app.command("list")
def list_voices(voices_path: Optional[Path] = typer.Option(None, "--config", help="Path to voices YAML.")) -> None:
    voices = load_voice_config(voices_path)
    narrator_profile = voices.narrator
    fallback_profile = voices.fallback
    console.print("Narrator profile:")
    _print_profile_details(narrator_profile)
    console.print("Fallback profile:")
    _print_profile_details(fallback_profile)
    if not voices.characters:
        console.print("No character-specific voices configured.")
        return
    for character in voices.characters:
        console.print(f"{character.name}:")
        _print_profile_details(character.profile(),
                               patterns=list(character.patterns))


@cache_app.command("clear")
def clear_cache() -> None:
    cache.clear()
    console.print("Cache cleared.")


@probe_app.command("epub")
def probe_epub(
    epub: Path = typer.Option(..., exists=True,
                              readable=True, help="EPUB to inspect."),
    voices_path: Optional[Path] = typer.Option(
        None, "--voices", help="Optional voices config for attribution."),
    settings_path: Optional[Path] = typer.Option(
        None, "--settings", help="Load language setting."),
) -> None:
    settings = load_settings(settings_path)
    voices = load_voice_config(voices_path)
    chapters, _ = extract_epub(epub)
    total_words = sum(chapter.word_count for chapter in chapters)
    console.print(f"Chapters: {len(chapters)}  Words: {total_words}")
    for chapter in chapters[:3]:
        console.print(f"\nChapter {chapter.index + 1}: {chapter.title}")
        previews = preview_dialogues(
            chapter, voices, n=5, language=settings.language)
        if not previews:
            console.print("  (No dialogue detected)")
            continue
        for utt in previews:
            console.print(
                f"  speaker={utt.speaker or 'narrator'}  text={utt.text[:80]}{'...' if len(utt.text) > 80 else ''}")


def run() -> None:
    app()


if __name__ == "__main__":  # pragma: no cover
    run()
