"""Finding out which microphone hears the user.

Audio is measured as it arrives and kept nowhere.

:requirements: R14.3.
"""

import time
from array import array
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

from voi.audio.backend import AudioBackend, AudioUnavailableError

__all__ = ["QUIET_PEAK", "MicrophoneLevel", "describe", "measure", "peak_of"]

QUIET_PEAK: Final[int] = 300
"""Loudest sample (of 32,768) that still counts as "not hearing speech"."""


@dataclass(frozen=True)
class MicrophoneLevel:
    """What one microphone heard.

    :ivar peak: Its loudest sample, 0 to 32,768, or ``None`` if it could not be
        opened.
    """

    name: str
    peak: int | None

    @property
    def hears(self) -> bool:
        """Whether it heard something as loud as speech."""
        return self.peak is not None and self.peak > QUIET_PEAK


def peak_of(frame: bytes) -> int:
    """Return the loudest sample in 16-bit audio, 0 to 32,768."""
    samples = array("h", frame[: len(frame) // 2 * 2])
    return max(max(samples), -min(samples)) if samples else 0


def measure(
    name: str,
    audio: AudioBackend,
    seconds: float = 3.0,
    wait: Callable[[float], object] = time.sleep,
) -> MicrophoneLevel:
    """Listen to one microphone for a moment.

    :param name: Shown to the user.
    :param audio: A backend that uses this microphone.
    :param seconds: How long to listen.
    :param wait: Replaces :func:`time.sleep` in tests.
    :returns: Its loudest sample.

    :side effects: Opens and closes the microphone. Nothing is stored or sent.
    """
    loudest = 0

    def heard(frame: bytes) -> None:
        """Remember only the loudest sample."""
        nonlocal loudest
        loudest = max(loudest, peak_of(frame))

    try:
        audio.start_capture(heard)
    except AudioUnavailableError:
        return MicrophoneLevel(name, None)
    try:
        wait(seconds)
    finally:
        audio.stop_capture()
    return MicrophoneLevel(name, loudest)


def describe(level: MicrophoneLevel) -> str:
    """Return a verdict with a simple loudness bar."""
    if level.peak is None:
        return "cannot be opened"
    bar = "#" * (level.peak * 20 // 32768)
    if level.hears:
        return f"hears you  [{bar:<20}]"
    if level.peak == 0:
        return "nothing at all (muted, unplugged or not allowed)"
    return f"almost nothing  [{bar:<20}]"
