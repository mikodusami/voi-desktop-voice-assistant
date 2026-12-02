"""Tests for :mod:`voi.audio.mic_check` with fake hardware."""

from collections.abc import Callable
from typing import Any

import pytest
from fake_voice import FakeAudio

from voi.audio.mic_check import MicrophoneLevel, describe, measure


class _Talking(FakeAudio):
    """A microphone that delivers fixed audio as soon as it opens."""

    def __init__(self, data: bytes, **options: Any) -> None:
        """Deliver ``data`` once."""
        super().__init__(**options)
        self._data = data

    def start_capture(self, push: Callable[[bytes], None]) -> None:
        """Open and deliver."""
        super().start_capture(push)
        self.speak(data=self._data)


@pytest.mark.parametrize(
    ("data", "peak", "words"),
    [
        (bytes(640), 0, "nothing at all"),
        (b"\x40\x00" * 320, 64, "almost nothing"),
        (b"\x00\x20" * 320, 8192, "hears you"),
    ],
    ids=["silent", "faint", "speech"],
)
def test_levels(data: bytes, peak: int, words: str) -> None:
    """The loudest sample decides the verdict, and the microphone is closed."""
    audio = _Talking(data)
    waited: list[float] = []

    level = measure("Desk mic", audio, seconds=2, wait=waited.append)

    assert (level, waited) == (MicrophoneLevel("Desk mic", peak), [2])
    assert words in describe(level)
    assert audio.push is None


def test_unusable_microphone() -> None:
    """A microphone that cannot open is named, and the check goes on."""
    level = measure("Gone", FakeAudio(broken="microphone"), seconds=2, wait=print)

    assert level == MicrophoneLevel("Gone", None)
    assert "cannot be opened" in describe(level)
