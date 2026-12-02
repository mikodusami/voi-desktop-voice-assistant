"""Tests for :mod:`voi.audio.wake` (R01.2)."""

import pytest

from voi.audio.wake import WakePhrase


@pytest.mark.parametrize(
    ("heard", "command"),
    [
        ("Hey Voi, what is Claude doing?", "what is Claude doing?"),
        ("Hey boy, what is Claude doing?", "what is Claude doing?"),
        ("hey voy research databases", "research databases"),
        ("Hey, boy. Research databases.", "Research databases."),
        ("Um, okay. Hey Voi! Cancel everything", "Cancel everything"),
        ("Hey Voi", ""),
        ("Hey boy.", ""),
        ("Hey Voi, tell him hey boy is wrong", "tell him hey boy is wrong"),
    ],
)
def test_wake_phrase_gives_the_command_after_it(heard: str, command: str) -> None:
    """Known mishearings count, and the command keeps its own wording."""
    assert WakePhrase("Hey Voi").command_in(heard) == command


@pytest.mark.parametrize(
    "heard",
    [
        "",
        "Hey",
        "They avoid the noise.",
        "The function returns void. Hey, look at that.",
        "Hey, voice models are interesting.",
        "Hey boys, come here",
        "Voi hey",
        "Hey there Voi",
    ],
)
def test_other_speech_does_not_wake(heard: str) -> None:
    """Similar words and wrong order are ignored."""
    assert WakePhrase("Hey Voi").command_in(heard) is None


def test_phrase_is_configurable() -> None:
    """A changed phrase replaces the old one and its mishearings."""
    phrase = WakePhrase("Hello, Computer")

    assert phrase.command_in("hello computer, stop") == "stop"
    assert phrase.command_in("Hey boy, stop") is None


def test_phrase_without_words_is_rejected() -> None:
    """A phrase of punctuation would match everything."""
    with pytest.raises(ValueError, match="no words"):
        WakePhrase("!?")
