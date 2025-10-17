# Audiobook Toolkit

Turn EPUB files into multi-voice audiobooks on macOS. This project extracts chapters, detects dialogue, maps characters to OpenAI voices, and assembles MP3 or M4B outputs with optional cover art and chapter markers.

## Quick Start (macOS)

1. Clone the repository and enter the folder.
2. Run `make setup` (installs `ffmpeg`, ensures `pyenv` Python 3.11+, creates `.venv`, installs dependencies, copies config templates).
3. Export your API key: `export OPENAI_API_KEY=sk-...`.
4. Place an EPUB on disk and run `scripts/demo.sh path/to/book.epub`.
5. Find results in `out/` (`book.mp3`, optional `book.m4b`, `cover.jpg`).

## Command Line Usage

```
audiobook from-epub --epub novel.epub --out-dir out --m4b \
  --voices config/voices.yaml --settings config/settings.yaml

audiobook probe epub --epub novel.epub

audiobook voices list

audiobook cache clear
```

Key options:

- `--m4b` to build an AAC M4B container with chapters and cover.
- `--bitrate` to override the exported bitrate (`96k` default).
- `--default-voice` to change narration voice without editing YAML.
- `--max-chars` to cap text per TTS request (affects cost and cadence).
- `--dry-run-limit` to stop after synthesizing a set number of characters (mirrors the config field).
- `--skip-cache` to force fresh synthesis without reading cached audio.
- `--force` to rebuild outputs and overwrite existing work files.

`audiobook probe epub` prints chapter counts, total words, and the first few detected dialogues so you can check attribution before spending on TTS.

**Tip:** change the interpreter version by running `PYTHON_VERSION=3.12.2 make setup`—the script will install that version through `pyenv` if missing.

## Configuration

### Settings (`config/settings.yaml`)

```
model: gpt-4o-mini-tts
default_voice: alloy
rate_limit_per_min: 60
max_chars: 2400
silence_ms_between_parts: 600
silence_ms_between_chapters: 1000
language: en
output_bitrate: 96k
stage_directions: false
dry_run_limit: null
```

- `stage_directions` prepends short markers (e.g. `[Ava]`) when `true`, helpful if TTS ignores SSML.
- `max_chars` keeps requests manageable and controls natural pauses.
- `rate_limit_per_min` throttles API calls to avoid HTTP 429 responses.
- `dry_run_limit` caps the total characters synthesized so you can audition a short excerpt; set to `null` for full runs.

### Voice Mapping (`config/voices.yaml`)

```
narrator:
  voice: alloy
  style: "wry, cinematic, humanistic"
  rate: 0.93
  pitch: 1.0
  description: >-
    Grounded war correspondent with a dry sense of humor.
    Uses subtle pauses for comedic timing and leans into absurdity.
  emotional_range:
    - calm narration
    - dry amusement
    - somber reflection
    - mild awe
  silence_ms_between_sentences: 150
  silence_ms_between_paragraphs: 500
characters:
  - name: "Skippy"
    patterns:
      - "Skippy"
      - "The Rrrrt"
    voice: verse
    style: playful
    description: >-
      Hyperactive AI with sardonic wit. Keep the pace sharp and mischievous.
    emotional_range:
      - snarky excitement
      - mock outrage
    emphasize_dialogue_transitions: true
  - name: "Ava"
    patterns:
      - "Ava"
    voice: aria
    style: calm
    rate: 0.98
    silence_ms_between_sentences: 120
  - name: "Kevin"
    patterns:
      - "Kevin"
      - "Major Powell"
    voice: coral
    style: assertive
    pitch: 0.95
fallback:
  voice: alloy
  style: neutral
```

Tips:

- Add multiple regex patterns per character to catch nicknames and titles.
- Layer in optional metadata (`description`, `emotional_range`, `rate`, `pitch`) to give the TTS model richer guidance.
- `silence_ms_*` keys hint at pacing; use them when a voice benefits from longer breaths.
- Flip `emphasize_dialogue_transitions` to `true` for characters that should highlight when they enter or exit conversations.
- Any unidentified speaker falls back to the `fallback` profile.

## Caching Strategy

Synthesized MP3 chunks are stored in `.cache/audiobook/tts/` using a SHA256 hash of model, voice, and normalized text. Re-running the CLI reuses cached audio unless you pass `--force` or `--skip-cache`. Delete cached entries at any time with `audiobook cache clear`.

## Cost Control

- Lower `max_chars` yields more requests (slightly more overhead) but can improve prosody. Higher values reduce API calls but may flatten pacing.
- Use `probe` before full synthesis to confirm dialogue detection.
- Review logs to see which voices map to which characters before long runs.
- Set `dry_run_limit` (or pass `--dry-run-limit`) to audition early chapters before committing to the full book.
- `--bitrate 64k` shrinks output size if the source content is speech-heavy.

## Troubleshooting

- **Missing API key**: ensure `OPENAI_API_KEY` is exported in your shell before running CLI commands.
- **ffmpeg not found**: run `brew install ffmpeg` or `make setup` again.
- **pyenv not available**: ensure `/opt/homebrew/bin` (or your Homebrew prefix) is on `PATH` so the setup script can initialize `pyenv`.
- **nltk punkt lookup error**: the first run downloads tokenizer data automatically; rerun if it fails.
- **Rate limits (HTTP 429)**: adjust `rate_limit_per_min` lower or rerun later.
- **Stale cache entries**: run `audiobook cache clear` to wipe cached MP3 chunks.
- **Spacy model missing**: install `pip install spacy && python -m spacy download en_core_web_sm` for improved sentence splitting (optional).

## Development

- Run tests with `make test`.
- Lint with `make lint` (uses `ruff`).
- Build distribution artifacts with `make build`.

Contributions welcome—tune heuristics, add languages, or integrate alternative TTS voices.
