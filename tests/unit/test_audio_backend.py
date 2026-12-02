"""Tests for :mod:`voi.audio.backend` with a fake PortAudio.

The real library is never loaded, so no test touches the sound hardware.
"""

import sys
from types import SimpleNamespace
from typing import Any

import pytest

from voi.audio.backend import (
    AudioUnavailableError,
    SoundDeviceBackend,
    list_microphones,
)


class _Stream:
    """A fake PortAudio stream."""

    opened: list["_Stream"]
    fail_on: str

    def __init__(self, **options: Any) -> None:
        """Open, unless scripted to fail."""
        self.options = options
        self.calls: list[str] = []
        if self.fail_on == "open":
            raise RuntimeError("no device")
        self.opened.append(self)

    def _call(self, name: str) -> None:
        """Record a call and fail if scripted to."""
        self.calls.append(name)
        if self.fail_on == name:
            raise RuntimeError("driver")

    def start(self) -> None:
        """Start."""
        self._call("start")

    def abort(self) -> None:
        """Stop at once."""
        self._call("abort")

    def close(self) -> None:
        """Release the device."""
        self._call("close")


@pytest.fixture
def streams(monkeypatch: pytest.MonkeyPatch) -> type[_Stream]:
    """Replace the ``sounddevice`` module."""
    kind = type("Stream", (_Stream,), {"opened": [], "fail_on": ""})
    fake = SimpleNamespace(RawInputStream=kind, RawOutputStream=kind)
    monkeypatch.setitem(sys.modules, "sounddevice", fake)
    return kind


def test_capture(streams: type[_Stream]) -> None:
    """16 kHz mono frames are copied out and the device is released."""
    frames: list[bytes] = []
    backend = SoundDeviceBackend("default", "default")
    backend.start_capture(frames.append)
    (stream,) = streams.opened
    memory = bytearray(b"ab")
    stream.options["callback"](memory, 1, None, None)
    memory[:] = b"zz"

    assert frames == [b"ab"]
    options = {name: stream.options[name] for name in ("samplerate", "blocksize")}
    assert options == {"samplerate": 16_000, "blocksize": 320}
    assert (stream.options["channels"], stream.options["dtype"]) == (1, "int16")
    assert stream.options["device"] is None
    backend.stop_capture()
    backend.stop_capture()
    assert stream.calls == ["start", "abort", "close"]


def test_playback(streams: type[_Stream]) -> None:
    """24 kHz audio fills the driver's memory, on the chosen device."""
    backend = SoundDeviceBackend("default", "Headphones")
    backend.start_playback(lambda size: b"x" * size)
    (stream,) = streams.opened
    memory = bytearray(4)
    stream.options["callback"](memory, 2, None, None)

    assert memory == b"xxxx"
    assert (stream.options["samplerate"], stream.options["device"]) == (
        24_000,
        "Headphones",
    )
    backend.start_playback(lambda size: b"y" * size)
    assert stream.calls == ["start", "abort", "close"]
    backend.stop_playback()


@pytest.mark.parametrize("step", ["open", "start"])
def test_failure_is_reported_and_released(streams: type[_Stream], step: str) -> None:
    """A device that cannot be used is closed and named."""
    streams.fail_on = step
    backend = SoundDeviceBackend("default", "default")

    with pytest.raises(AudioUnavailableError, match="microphone"):
        backend.start_capture(lambda _frame: None)
    with pytest.raises(AudioUnavailableError, match="speaker"):
        backend.start_playback(bytes)
    assert all(stream.calls[-1] == "close" for stream in streams.opened)


def test_microphones_are_listed_with_the_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only inputs are listed, and a missing default is not guessed."""
    devices = [
        {"name": "Speaker", "max_input_channels": 0},
        {"name": "Headset", "max_input_channels": 1},
        {"name": "Desk", "max_input_channels": 2},
    ]
    fake = SimpleNamespace(
        query_devices=lambda: devices, default=SimpleNamespace(device=[2, 0])
    )
    monkeypatch.setitem(sys.modules, "sounddevice", fake)

    assert list_microphones() == (("Headset", False), ("Desk", True))
    fake.default.device = [-1, 0]
    assert list_microphones() == (("Headset", False), ("Desk", False))
    monkeypatch.delattr(fake, "query_devices")
    with pytest.raises(AudioUnavailableError):
        list_microphones()


def test_failure_while_closing_is_contained(streams: type[_Stream]) -> None:
    """A driver error on release does not break the shutdown."""
    backend = SoundDeviceBackend("default", "default")
    backend.start_capture(lambda _frame: None)
    streams.fail_on = "abort"
    backend.stop_capture()
    assert streams.opened[0].calls[-2:] == ["abort", "close"]
