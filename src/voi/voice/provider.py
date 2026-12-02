"""The contract between the voice session and a realtime model provider.

:requirements: R02, R03; ADR-06.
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
    "ToolCall",
    "ToolCallCancelled",
    "TurnComplete",
    "VoiceConnection",
    "VoiceEvent",
    "VoiceProvider",
]


class ProviderError(Exception):
    """The provider failed.

    The message is safe to show: it never contains a key or provider text.

    :ivar retryable: Whether connecting again could help.
    """

    def __init__(self, message: str, *, retryable: bool) -> None:
        """Store a safe message and whether to try again."""
        super().__init__(message)
        self.retryable = retryable


@dataclass(frozen=True)
class AudioOut:
    """Speech to play: 24 kHz, 16-bit, mono PCM."""

    data: bytes


@dataclass(frozen=True)
class Interrupted:
    """The user started speaking; earlier speech is obsolete."""


@dataclass(frozen=True)
class TurnComplete:
    """The model has finished its turn."""


@dataclass(frozen=True)
class InputText:
    """Part of what the user said."""

    text: str


@dataclass(frozen=True)
class OutputText:
    """Part of what the model said."""

    text: str


@dataclass(frozen=True)
class ToolCall:
    """The model asks the application to do something. It may be refused."""

    id: str
    name: str
    arguments: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ToolCallCancelled:
    """The model no longer needs these answers. Committed work is unaffected."""

    ids: tuple[str, ...]


@dataclass(frozen=True)
class ResumptionHandle:
    """A handle that can continue this conversation, or ``None`` if none can."""

    handle: str | None


@dataclass(frozen=True)
class GoingAway:
    """The provider is about to close the connection."""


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
)
"""Anything a connection can report."""


class VoiceConnection(Protocol):
    """One open connection. Any method may raise :class:`ProviderError`."""

    async def send_audio(self, frame: bytes) -> None:
        """Send microphone audio: 16 kHz, 16-bit, mono PCM."""
        ...

    async def end_audio(self) -> None:
        """Say that the microphone has been closed for now."""
        ...

    async def send_tool_response(
        self, call: ToolCall, response: Mapping[str, Any]
    ) -> None:
        """Answer a tool call."""
        ...

    def events(self) -> AsyncIterator[VoiceEvent]:
        """Yield events until the connection ends."""
        ...

    async def close(self) -> None:
        """Close the connection. Repeated calls are harmless."""
        ...


class VoiceProvider(Protocol):
    """Opens connections to a realtime model."""

    async def connect(self, handle: str | None) -> VoiceConnection:
        """Open a connection.

        :param handle: Continues an earlier conversation, if given.
        :returns: The connection.
        :raises ProviderError: If it cannot be opened.
        """
        ...
