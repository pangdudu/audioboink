from audiobook.chunker import chunk_utterances
from audiobook.types import Utterance, UtteranceKind


def make_utterance(text: str, speaker: str | None, position: int) -> Utterance:
    return Utterance(
        kind=UtteranceKind.SPEECH if speaker else UtteranceKind.NARRATION,
        text=text,
        speaker=speaker,
        chapter_index=0,
        position=position,
    )


def test_chunks_obey_max_length():
    utterances = [make_utterance("Lorem ipsum dolor sit amet " * 3, "Ava", 0)]
    chunks = chunk_utterances(utterances, max_chars=80)
    assert all(len(chunk.text) <= 80 for chunk in chunks)


def test_speech_not_split_when_short():
    utterances = [make_utterance("Hello there, traveler.", "Skippy", 0)]
    chunks = chunk_utterances(utterances, max_chars=120)
    assert len(chunks) == 1
    assert "Hello there" in chunks[0].text
