"""Fake sound hardware and a scripted voice provider."""

import asyncio
from collections.abc import AsyncIterator, Callable, Mapping
from typing import Any

from voi.audio.backend import AudioUnavailableError
from voi.voice.provider import ProviderError, ToolCall, VoiceEvent

FRAME = b"\1" * 640
"""20 ms of microphone audio."""


class FakeAudio:
    """Sound hardware whose microphone is driven by the test."""

    def __init__(self, *, broken: str = "") -> None:
        """Create hardware; ``broken`` may name ``microphone`` or ``speaker``."""
        self.broken = broken
        self.push: Callable[[bytes], None] | None = None
        self.pull: Callable[[int], bytes] | None = None

    def start_capture(self, push: Callable[[bytes], None]) -> None:
        """Open the microphone."""
        if self.broken == "microphone":
            raise AudioUnavailableError("the microphone cannot be used")
        self.push = push

    def stop_capture(self) -> None:
        """Close the microphone."""
        self.push = None

    def start_playback(self, pull: Callable[[int], bytes]) -> None:
        """Open the speaker."""
        if self.broken == "speaker":
            raise AudioUnavailableError("the speaker cannot be used")
        self.pull = pull

    def stop_playback(self) -> None:
        """Close the speaker."""
        self.pull = None

    def speak(self, frames: int = 1, data: bytes = FRAME) -> None:
        """Deliver microphone frames, which requires an open microphone."""
        for _ in range(frames):
            assert self.push is not None, "the microphone is closed"
            self.push(data)


class FakeConnection:
    """A connection that records what is sent and yields queued events."""

    def __init__(self) -> None:
        """Create an open connection."""
        self.audio: list[bytes] = []
        self.pictures: list[bytes] = []
        self.notes: list[str] = []
        self.responses: list[tuple[str, Mapping[str, Any]]] = []
        self.ended_audio = 0
        self.closed = False
        self.on_audio: Callable[[], None] = lambda: None
        self._queue: asyncio.Queue[VoiceEvent | Exception | None] = asyncio.Queue()

    def emit(self, *events: VoiceEvent | Exception | None) -> None:
        """Queue events; ``None`` ends the connection, an exception breaks it."""
        for event in events:
            self._queue.put_nowait(event)

    async def send_audio(self, frame: bytes) -> None:
        """Record audio."""
        self.audio.append(frame)
        self.on_audio()

    async def end_audio(self) -> None:
        """Record the end of audio."""
        self.ended_audio += 1

    async def send_picture(self, jpeg: bytes) -> None:
        """Record a picture."""
        self.pictures.append(jpeg)

    async def send_note(self, text: str) -> None:
        """Record a live update note."""
        self.notes.append(text)

    async def send_tool_response(
        self, call: ToolCall, response: Mapping[str, Any]
    ) -> None:
        """Record an answer."""
        self.responses.append((call.id, response))

    async def events(self) -> AsyncIterator[VoiceEvent]:
        """Yield queued events."""
        while (event := await self._queue.get()) is not None:
            if isinstance(event, Exception):
                raise event
            yield event

    async def close(self) -> None:
        """Close the connection."""
        self.closed = True


class FakeProvider:
    """Hands out connections, or fails as scripted.

    :ivar connections: Every connection that was opened.
    :ivar handles: The resumption handle of every attempt.
    :ivar on_audio: Called after each frame that a connection receives.
    """

    def __init__(self, *failures: ProviderError | None) -> None:
        """Script the first attempts; ``None`` means success."""
        self._failures = list(failures)
        self.connections: list[FakeConnection] = []
        self.on_audio: Callable[[], None] = lambda: None
        self.handles: list[str | None] = []
        self.gate = asyncio.Event()
        self.gate.set()

    async def connect(self, handle: str | None) -> FakeConnection:
        """Open the next connection once :attr:`gate` is set."""
        self.handles.append(handle)
        await self.gate.wait()
        if self._failures and (failure := self._failures.pop(0)) is not None:
            raise failure
        self.connections.append(FakeConnection())
        self.connections[-1].on_audio = self.on_audio
        return self.connections[-1]


async def eventually(condition: Callable[[], bool]) -> None:
    """Wait until ``condition`` holds."""
    async with asyncio.timeout(5):
        # Polling keeps the fakes free of test-only events.
        while not condition():  # noqa: ASYNC110
            await asyncio.sleep(0.001)
