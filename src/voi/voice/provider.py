"""The wall socket. Any voice AI with the right plug fits.

This file does nothing. It only says what an AI must be able to do before ``session.py``
will talk to it, and what it may say back. Gemini is today's plug. The tests use a fake
one that costs nothing and never has an outage.

Requirements: R02, R03; ADR-06.
"""

from collections.abc import AsyncIterator, Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol

__all__ = [
    "AudioOut",
    "GoingAway",
    "InputText",
    "Interrupted",
    "OutputText",
    "ProviderError",
    "ResumptionHandle",
    "TokensUsed",
    "ToolCall",
    "ToolCallCancelled",
    "TurnComplete",
    "VoiceConnection",
    "VoiceEvent",
    "VoiceProvider",
]


class ProviderError(Exception):
    """The AI's end went wrong.

    The message is safe to show: no keys and no text from the provider. ``retryable``
    says whether dialling again could help. Bad Wi-Fi: yes. No credit left: no amount of
    redialling prints money.
    """

    def __init__(self, message: str, *, retryable: bool) -> None:
        """Keep a safe message and whether to try again."""
        super().__init__(message)
        self.retryable = retryable


@dataclass(frozen=True)
class AudioOut:
    """A piece of Voi's voice: 24,000 samples a second, 16-bit, one channel, no
    compression.
    """

    data: bytes


@dataclass(frozen=True)
class Interrupted:
    """You started talking, so everything Voi was saying is old news."""


@dataclass(frozen=True)
class TurnComplete:
    """The model is done with its turn. Over to you."""


@dataclass(frozen=True)
class InputText:
    """A piece of what you said, as text."""

    text: str


@dataclass(frozen=True)
class OutputText:
    """A piece of what Voi said, as text."""

    text: str


@dataclass(frozen=True)
class ToolCall:
    """The model would like something done. It is a request, not an order.

    ``id`` tells two requests apart, ``name`` says what it wants and ``arguments`` holds
    the details.
    """

    id: str
    name: str
    arguments: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ToolCallCancelled:
    """Never mind those. The answers are not wanted, but saved work stays saved."""

    ids: tuple[str, ...]


@dataclass(frozen=True)
class ResumptionHandle:
    """A ticket for picking this conversation up again, or ``None`` if there is none."""

    handle: str | None


@dataclass(frozen=True)
class GoingAway:
    """The provider is about to hang up. At least it said goodbye."""


@dataclass(frozen=True)
class TokensUsed:
    """What a stretch of the conversation used, says the provider. For the costs."""

    text_in: int = 0
    audio_in: int = 0
    image_in: int = 0
    text_out: int = 0
    audio_out: int = 0


VoiceEvent = (
    AudioOut
    | Interrupted
    | TurnComplete
    | InputText
    | OutputText
    | ToolCall
    | ToolCallCancelled
    | ResumptionHandle
    | GoingAway
    | TokensUsed
)
"""Everything a line can tell us. If it is not on this list, it does not exist."""


class VoiceConnection(Protocol):
    """One open line. Any of these methods may raise ``ProviderError``."""

    async def send_audio(self, frame: bytes) -> None:
        """Send your voice: 16,000 samples a second, 16-bit, one channel, no
        compression.
        """
        ...

    async def end_audio(self) -> None:
        """Tell the model the mic is closed for now, so it stops waiting for more."""
        ...

    async def send_picture(self, jpeg: bytes) -> None:
        """Show the model one picture."""
        ...

    async def send_note(self, text: str) -> None:
        """Send a short text update from Voi (such as finished background jobs)."""
        ...

    async def send_tool_response(
        self, call: ToolCall, response: Mapping[str, Any]
    ) -> None:
        """Answer one of the model's requests."""
        ...

    def events(self) -> AsyncIterator[VoiceEvent]:
        """Hand over what the model says, one event at a time, until the line ends."""
        ...

    async def close(self) -> None:
        """Hang up. Doing it twice is harmless, like pressing the lift button again."""
        ...


class VoiceProvider(Protocol):
    """Something that can open a line to a voice AI."""

    async def connect(self, handle: str | None) -> VoiceConnection:
        """Open a line.

        ``handle`` is the ticket for continuing an earlier conversation, if there is
        one. Raises ``ProviderError`` if the line cannot be opened.
        """
        ...
