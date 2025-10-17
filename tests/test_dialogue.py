from audiobook.config import CharacterVoice, VoiceConfig, VoiceProfile
from audiobook.dialogue_detect import detect_utterances
from audiobook.types import Chapter, UtteranceKind


VOICE_CONFIG = VoiceConfig(
    narrator=VoiceProfile(voice="alloy", style="neutral"),
    characters=(
        CharacterVoice(name="Ava", patterns=("Ava",),
                       voice="aria", style="calm"),
        CharacterVoice(name="Kevin", patterns=("Kevin",),
                       voice="coral", style="assertive"),
    ),
    fallback=VoiceProfile(voice="alloy"),
)


def make_chapter(text: str) -> Chapter:
    return Chapter(index=0, title="Test", text=text, word_count=len(text.split()))


def test_attribution_after_quote():
    chapter = make_chapter('"Hello," said Ava. "Hi," replied Kevin.')
    utterances = detect_utterances(chapter, VOICE_CONFIG)
    speeches = [utt for utt in utterances if utt.kind is UtteranceKind.SPEECH]
    assert speeches[0].speaker == "Ava"
    assert speeches[1].speaker == "Kevin"


def test_attribution_before_quote():
    chapter = make_chapter('Ava said, "Hello there."')
    utterances = detect_utterances(chapter, VOICE_CONFIG)
    speeches = [utt for utt in utterances if utt.kind is UtteranceKind.SPEECH]
    assert speeches[0].speaker == "Ava"


def test_ambiguous_dialogue_defaults_to_narration():
    chapter = make_chapter('"Who goes there?" The night was silent.')
    utterances = detect_utterances(chapter, VOICE_CONFIG)
    speeches = [utt for utt in utterances if utt.kind is UtteranceKind.SPEECH]
    assert speeches[0].speaker is None
