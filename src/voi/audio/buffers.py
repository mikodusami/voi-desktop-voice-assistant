"""Bounded audio buffers shared with the sound driver's threads.

The driver calls :meth:`MicrophoneBuffer.push` and :meth:`PlaybackBuffer.pull`
from its own thread. Both hold a lock only briefly and never wait.

Audio is 16-bit mono PCM. Nothing here is written to disk.

:requirements: R01, R02.2, R03.2; property P08.
"""

import asyncio
import threading
from collections import deque
from typing import Final

from voi.audio import mic_check

__all__ = [
    "INPUT_BYTES_PER_SECOND",
    "OUTPUT_BYTES_PER_SECOND",
    "MicrophoneBuffer",
    "PlaybackBuffer",
]

INPUT_BYTES_PER_SECOND: Final[int] = 16_000 * 2
"""Microphone audio: 16 kHz, 16-bit, mono."""

OUTPUT_BYTES_PER_SECOND: Final[int] = 24_000 * 2
"""Playback audio: 24 kHz, 16-bit, mono."""


class MicrophoneBuffer:
    """Frames on their way from the microphone to the voice session.

    When it is full, the new frame is dropped and the loss is remembered, so
    that an instruction with a hole in it is never acted on (R03.2).
    """

    def __init__(
        self, loop: asyncio.AbstractEventLoop, capacity_seconds: float
    ) -> None:
        """Create a closed buffer; frames are refused until :meth:`open`.

        :param loop: The event loop that reads the frames.
        :param capacity_seconds: How much audio it may hold.
        """
        self._loop = loop
        self._lock = threading.Lock()
        self._frames: deque[bytes] = deque()
        self._size = 0
        self._lost = False
        self._peak = 0
        self._open = False
        self._ready = asyncio.Event()
        self.set_capacity(capacity_seconds)

    def set_capacity(self, seconds: float) -> None:
        """Change how much audio may wait. Waiting frames are kept."""
        self._capacity = int(seconds * INPUT_BYTES_PER_SECOND)

    def open(self) -> None:
        """Start accepting frames."""
        with self._lock:
            self._open = True

    def close(self) -> None:
        """Refuse frames and discard everything that was waiting (R01.3)."""
        with self._lock:
            self._open = False
            self._frames.clear()
            self._size = 0
            self._lost = False

    def push(self, frame: bytes) -> None:
        """Add a frame. Called from the sound driver's thread.

        :param frame: Raw audio.
        """
        with self._lock:
            if not self._open:
                return
            self._peak = max(self._peak, mic_check.peak_of(frame))
            if self._size + len(frame) > self._capacity:
                self._lost = True
                return
            self._frames.append(frame)
            self._size += len(frame)
        self._loop.call_soon_threadsafe(self._ready.set)

    def take(self) -> bytes | None:
        """Return the oldest frame, or ``None`` if there is none."""
        with self._lock:
            if not self._frames:
                return None
            frame = self._frames.popleft()
            self._size -= len(frame)
            return frame

    async def get(self) -> bytes:
        """Wait for the oldest frame and return it."""
        while (frame := self.take()) is None:
            # A push in between is not missed: it schedules its wake-up on this
            # loop, so that runs after the clear.
            self._ready.clear()
            await self._ready.wait()
        return frame

    def take_peak(self) -> int:
        """Return the loudest sample (0 to 32,768) since the last call."""
        with self._lock:
            peak, self._peak = self._peak, 0
            return peak

    def take_loss(self) -> bool:
        """Return whether audio was lost since the last call, and forget it."""
        with self._lock:
            lost, self._lost = self._lost, False
            return lost


class PlaybackBuffer:
    """Speech waiting to be played.

    A model sends speech much faster than it is spoken, so this holds a whole
    long answer. Interrupting empties it and starts a new *generation*; audio
    that belongs to an earlier generation is refused (R02.2).
    """

    def __init__(self, capacity_seconds: float = 120.0) -> None:
        """Create an empty buffer.

        :param capacity_seconds: How much speech it may hold.
        """
        self._lock = threading.Lock()
        self._data = bytearray()
        self._capacity = int(capacity_seconds * OUTPUT_BYTES_PER_SECOND)
        self._generation = 0

    @property
    def generation(self) -> int:
        """The generation that new audio must belong to."""
        return self._generation

    @property
    def is_playing(self) -> bool:
        """Whether speech is still waiting to be played."""
        return bool(self._data)

    def write(self, generation: int, data: bytes) -> bool:
        """Add speech.

        :param generation: The generation it was produced for.
        :param data: Raw audio.
        :returns: ``False`` if it was stale or did not fit, and was discarded.
        """
        with self._lock:
            if generation != self._generation:
                return False
            if len(self._data) + len(data) > self._capacity:
                return False
            self._data += data
            return True

    def interrupt(self) -> int:
        """Discard all waiting speech at once.

        :returns: The new generation.
        """
        with self._lock:
            self._data.clear()
            self._generation += 1
            return self._generation

    def pull(self, size: int) -> bytes:
        """Return exactly ``size`` bytes, padded with silence.

        Called from the sound driver's thread.

        :param size: How many bytes the driver needs.
        :returns: Audio to play now.
        """
        with self._lock:
            chunk = bytes(self._data[:size])
            del self._data[:size]
        return chunk.ljust(size, b"\0")
