"""Microphone and speaker access.

One :class:`AudioBackend` owns capture and playback. Capture runs only between
:meth:`AudioBackend.start_capture` and :meth:`AudioBackend.stop_capture`, so the
Mac's microphone indicator shows the truth.

:requirements: R01, R02; ADR-07 (headset first).
"""

import logging
from collections.abc import Callable
from typing import Any, Final, Protocol

__all__ = [
    "AudioBackend",
    "AudioUnavailableError",
    "SoundDeviceBackend",
    "list_microphones",
]

_log = logging.getLogger(__name__)

_FRAME_SECONDS: Final[float] = 0.02


class AudioUnavailableError(Exception):
    """A microphone or speaker could not be used."""


class AudioBackend(Protocol):
    """What the voice session needs from the sound hardware."""

    def start_capture(self, push: Callable[[bytes], None]) -> None:
        """Open the microphone and pass every 20 ms frame to ``push``.

        :param push: Called from the driver's thread. It must not block.
        :raises AudioUnavailableError: If the microphone cannot be opened.
        """
        ...

    def stop_capture(self) -> None:
        """Close the microphone. No frame follows. Repeated calls are harmless."""
        ...

    def start_playback(self, pull: Callable[[int], bytes]) -> None:
        """Open the speaker and play what ``pull`` returns.

        :param pull: Called from the driver's thread with a byte count.
        :raises AudioUnavailableError: If the speaker cannot be opened.
        """
        ...

    def stop_playback(self) -> None:
        """Close the speaker. Repeated calls are harmless."""
        ...


class SoundDeviceBackend:
    """Real audio through PortAudio, which resamples to the device's own rate."""

    def __init__(self, input_device: str, output_device: str) -> None:
        """Choose devices.

        :param input_device: Device name, or ``"default"``.
        :param output_device: Device name, or ``"default"``.
        """
        self._input_device = None if input_device == "default" else input_device
        self._output_device = None if output_device == "default" else output_device
        self._input: Any = None
        self._output: Any = None

    def start_capture(self, push: Callable[[bytes], None]) -> None:
        """Open the microphone (see :class:`AudioBackend`)."""

        def captured(data: Any, _frames: int, _time: Any, _status: Any) -> None:
            """Copy one block out of the driver's memory."""
            push(bytes(data))

        self.stop_capture()
        self._input = self._open(
            "RawInputStream", 16_000, self._input_device, captured, "microphone"
        )

    def stop_capture(self) -> None:
        """Close the microphone (see :class:`AudioBackend`)."""
        stream, self._input = self._input, None
        _close(stream)

    def start_playback(self, pull: Callable[[int], bytes]) -> None:
        """Open the speaker (see :class:`AudioBackend`)."""

        def play(data: Any, _frames: int, _time: Any, _status: Any) -> None:
            """Fill the driver's memory with one block."""
            data[:] = pull(len(data))

        self.stop_playback()
        self._output = self._open(
            "RawOutputStream", 24_000, self._output_device, play, "speaker"
        )

    def stop_playback(self) -> None:
        """Close the speaker (see :class:`AudioBackend`)."""
        stream, self._output = self._output, None
        _close(stream)

    def _open(
        self, kind: str, rate: int, device: str | None, callback: Any, name: str
    ) -> Any:
        """Open and start a PortAudio stream.

        :param kind: The ``sounddevice`` stream class.
        :param rate: Samples per second.
        :param device: Device name, or ``None`` for the system default.
        :param callback: The driver callback.
        :param name: Used in the error message.
        :returns: The running stream.
        :raises AudioUnavailableError: If PortAudio or the device fails.
        """
        stream = None
        try:
            # Imported here: loading PortAudio probes the sound hardware.
            import sounddevice

            stream = getattr(sounddevice, kind)(
                samplerate=rate,
                blocksize=int(rate * _FRAME_SECONDS),
                device=device,
                channels=1,
                dtype="int16",
                latency="low",
                callback=callback,
            )
            stream.start()
        except Exception as error:
            _close(stream)
            _log.error("%s failed: %s", name, type(error).__name__)
            raise AudioUnavailableError(f"the {name} cannot be used") from None
        return stream


def list_microphones() -> tuple[tuple[str, bool], ...]:
    """Return every microphone's name and whether it is the system default.

    :returns: Names as the configuration accepts them. Nothing is opened.
    :raises AudioUnavailableError: If the sound system cannot be read.
    """
    try:
        import sounddevice

        default = sounddevice.default.device[0]
        return tuple(
            (str(device["name"]), index == default)
            for index, device in enumerate(sounddevice.query_devices())
            if device["max_input_channels"] > 0
        )
    except Exception as error:
        _log.error("listing microphones failed: %s", type(error).__name__)
        raise AudioUnavailableError("the microphones cannot be listed") from None


def _close(stream: Any) -> None:
    """Stop a stream at once and release its device.

    :param stream: A PortAudio stream, or ``None``.
    """
    if stream is None:
        return
    # Two separate tries: a failed abort must not leave the device open.
    for step in (stream.abort, stream.close):
        try:
            step()
        except Exception as error:
            _log.error("closing audio failed: %s", type(error).__name__)
