"""One spoken conversation, from activation to standby.

The session owns the microphone and speaker while it runs. It sends audio,
plays answers, stops playing the moment the user interrupts, answers tool calls
and survives dropped connections. It knows nothing about tasks: ending or losing
a session never touches them (R02.3, R03.1).

:requirements: R01.3, R02, R03; properties P07 and P08.

.. seealso::

   ``docs/LLD.md`` sections 3 and 4.
"""

import asyncio
import contextlib
import logging
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from enum import Enum
from typing import Any, Final

from voi.audio import backend, buffers
from voi.voice import provider as voice_provider

__all__ = ["EndReason", "SessionLimits", "SessionState", "ToolHandler", "VoiceSession"]

_log = logging.getLogger(__name__)

ToolHandler = Callable[[voice_provider.ToolCall], Awaitable[Mapping[str, Any]]]
"""Validates and performs a tool call. It must return quickly; long work is
delegated. Unknown names and bad arguments are its responsibility to refuse."""

_MAX_REMEMBERED_CALLS: Final[int] = 200
_MAX_PARALLEL_CALLS: Final[int] = 8


class SessionState(Enum):
    """The provider connection's state, separate from microphone and tasks."""

    CONNECTING = "connecting"
    CONNECTED = "connected"
    RECONNECTING = "reconnecting"
    CLOSED = "closed"


class EndReason(Enum):
    """Why a conversation ended."""

    IDLE = "idle"
    REQUESTED = "requested"
    CONNECTION_LOST = "connection lost"


@dataclass(frozen=True)
class SessionLimits:
    """Times in seconds (``docs/LLD.md`` sections 3 and 4).

    :ivar idle: Silence after which the session closes.
    :ivar connect: Limit for one connection attempt.
    :ivar retry_delays: Pause before each reconnection attempt.
    :ivar tool: Limit for one tool handler.
    :ivar connecting_audio: Speech kept while a connection is being opened.
    :ivar live_audio: Speech that may wait while connected.
    """

    idle: float = 30.0
    connect: float = 10.0
    retry_delays: tuple[float, ...] = (1.0, 2.0, 4.0)
    tool: float = 10.0
    connecting_audio: float = 5.0
    live_audio: float = 1.0


class _ConnectionLostError(Exception):
    """The current connection ended without being asked to."""


class VoiceSession:
    """Runs one conversation.

    :thread safety: Use it from the event loop's thread.
    """

    def __init__(
        self,
        provider: voice_provider.VoiceProvider,
        audio: backend.AudioBackend,
        handle_tool: ToolHandler,
        *,
        limits: SessionLimits | None = None,
        on_event: Callable[
            [voice_provider.VoiceEvent | SessionState], None
        ] = lambda _event: None,
    ) -> None:
        """Prepare a conversation; :meth:`run` starts it.

        :param provider: Opens model connections.
        :param audio: The sound hardware.
        :param handle_tool: Performs tool calls.
        :param limits: Time limits.
        :param on_event: Observes state changes and provider events, for
            display. It must not block.
        """
        self._provider = provider
        self._audio = audio
        self._handle_tool = handle_tool
        self._limits = limits or SessionLimits()
        self._on_event = on_event
        self._playback = buffers.PlaybackBuffer()
        self._microphone = buffers.MicrophoneBuffer(
            asyncio.get_running_loop(), self._limits.connecting_audio
        )
        self._end = asyncio.Event()
        self._muted = False
        self._connection: voice_provider.VoiceConnection | None = None
        self._handle: str | None = None
        self._answers: OrderedDict[str, asyncio.Future[Mapping[str, Any]]] = (
            OrderedDict()
        )
        self._calls: dict[str, asyncio.Task[None]] = {}
        self._input_incomplete = False
        self._last_activity = 0.0

    @property
    def is_muted(self) -> bool:
        """Whether the microphone is closed by the user."""
        return self._muted

    def take_microphone_peak(self) -> int:
        """Return the loudest sample (0 to 32,768) heard since the last call."""
        return self._microphone.take_peak()

    def end(self) -> None:
        """Finish the conversation. Tasks are unaffected."""
        self._end.set()

    async def mute(self) -> None:
        """Close the microphone and discard unsent audio (R01.3)."""
        if self._muted:
            return
        self._muted = True
        self._microphone.close()
        self._audio.stop_capture()
        if self._connection is not None:
            with contextlib.suppress(voice_provider.ProviderError):
                await self._connection.end_audio()

    def unmute(self) -> None:
        """Open the microphone again. Call only for a local user action.

        :raises voi.audio.backend.AudioUnavailableError: If it cannot be opened.
        """
        if self._muted and not self._end.is_set():
            self._start_microphone()
            self._muted = False
            self._touch()

    async def run(self) -> EndReason:
        """Hold the conversation until it ends.

        The microphone opens at once, so speech is kept while connecting.

        :returns: Why it ended.
        :raises voi.audio.backend.AudioUnavailableError: If the microphone or
            speaker cannot be opened.
        :raises ProviderError: If the provider refuses in a way that retrying
            cannot fix.
        """
        self._touch()
        try:
            self._audio.start_playback(self._playback.pull)
            if not self._muted:
                self._start_microphone()
            return await self._converse()
        finally:
            self._end.set()
            self._microphone.close()
            self._audio.stop_capture()
            self._playback.interrupt()
            self._audio.stop_playback()
            for call in list(self._calls.values()):
                call.cancel()
            self._on_event(SessionState.CLOSED)

    # ------------------------------------------------------------------
    # Connection lifecycle
    # ------------------------------------------------------------------

    async def _converse(self) -> EndReason:
        """Stay connected until the conversation ends or recovery fails.

        :returns: Why it ended.
        """
        ending = asyncio.ensure_future(self._end.wait())
        idle = asyncio.ensure_future(self._watch_idle())
        failures = 0
        try:
            while True:
                self._on_event(
                    SessionState.RECONNECTING if failures else SessionState.CONNECTING
                )
                serving = asyncio.ensure_future(self._serve())
                try:
                    await asyncio.wait(
                        {serving, ending, idle}, return_when=asyncio.FIRST_COMPLETED
                    )
                finally:
                    if not serving.done():
                        serving.cancel()
                        await asyncio.gather(serving, return_exceptions=True)
                if ending.done():
                    return EndReason.REQUESTED
                if idle.done():
                    return EndReason.IDLE
                was_useful = False
                try:
                    was_useful = serving.result()
                except voice_provider.ProviderError as error:
                    if not error.retryable:
                        raise
                failures = 1 if was_useful else failures + 1
                if failures > len(self._limits.retry_delays):
                    return EndReason.CONNECTION_LOST
                delay = self._limits.retry_delays[failures - 1]
                if await _completes_within(self._end.wait(), delay):
                    return EndReason.REQUESTED
        finally:
            ending.cancel()
            idle.cancel()

    async def _serve(self) -> bool:
        """Open one connection and use it until it is lost.

        :returns: Whether the connection delivered at least one event.
        :raises ProviderError: If it could not be opened.
        """
        handle, self._handle = self._handle, None  # Used once: a bad one is dropped.
        try:
            async with asyncio.timeout(self._limits.connect):
                connection = await self._provider.connect(handle)
        except TimeoutError:
            raise voice_provider.ProviderError(
                "connecting took too long", retryable=True
            ) from None
        self._connection = connection
        self._on_event(SessionState.CONNECTED)
        generation = self._playback.interrupt()
        received = False

        async def receive() -> None:
            """Process every event in order."""
            nonlocal received, generation
            async for event in connection.events():
                received = True
                generation = self._process(connection, event, generation)
            raise _ConnectionLostError

        refused: voice_provider.ProviderError | None = None
        try:
            async with asyncio.TaskGroup() as group:
                group.create_task(receive())
                group.create_task(self._send(connection))
        except* (voice_provider.ProviderError, _ConnectionLostError) as errors:
            for error in errors.exceptions:
                # Raising here would hide the error inside another group.
                if (
                    isinstance(error, voice_provider.ProviderError)
                    and not error.retryable
                ):
                    refused = error
        finally:
            self._connection = None
            self._playback.interrupt()
            self._microphone.set_capacity(self._limits.connecting_audio)
            with contextlib.suppress(Exception):
                async with asyncio.timeout(1):
                    await connection.close()
        if refused is not None:
            raise refused
        return received

    async def _send(self, connection: voice_provider.VoiceConnection) -> None:
        """Send microphone audio in order, as fast as the connection takes it."""
        while True:
            frame = self._microphone.take()
            if frame is None:
                # The speech kept while connecting has been sent.
                self._microphone.set_capacity(self._limits.live_audio)
                frame = await self._microphone.get()
            if self._microphone.take_loss():
                self._input_incomplete = True
            if not self._muted:
                await connection.send_audio(frame)

    # ------------------------------------------------------------------
    # Events
    # ------------------------------------------------------------------

    def _process(
        self,
        connection: voice_provider.VoiceConnection,
        event: voice_provider.VoiceEvent,
        generation: int,
    ) -> int:
        """Apply one event without waiting for anything.

        :param connection: The connection it came from.
        :param event: The event.
        :param generation: The playback generation of the current answer.
        :returns: The generation for later audio.
        """
        match event:
            case voice_provider.AudioOut():
                if not self._playback.write(generation, event.data):
                    _log.warning("speech was discarded")
            case voice_provider.Interrupted():
                generation = self._playback.interrupt()
            case voice_provider.ToolCall():
                self._start_call(connection, event)
            case voice_provider.ToolCallCancelled():
                for call_id in event.ids:
                    if (call := self._calls.get(call_id)) is not None:
                        call.cancel()
            case voice_provider.ResumptionHandle():
                self._handle = event.handle
            case voice_provider.TurnComplete():
                self._input_incomplete = False
            case (
                voice_provider.InputText()
                | voice_provider.OutputText()
                | voice_provider.GoingAway()
            ):
                pass
        if not isinstance(
            event, voice_provider.ResumptionHandle | voice_provider.GoingAway
        ):
            self._touch()
        self._on_event(event)
        return generation

    def _start_call(
        self, connection: voice_provider.VoiceConnection, call: voice_provider.ToolCall
    ) -> None:
        """Answer a tool call in the background, so that receiving continues."""
        if len(self._calls) >= _MAX_PARALLEL_CALLS or call.id in self._calls:
            _log.warning("tool call ignored")
            return
        task = asyncio.create_task(self._answer(connection, call))
        self._calls[call.id] = task
        task.add_done_callback(lambda _task: self._calls.pop(call.id, None))

    async def _answer(
        self, connection: voice_provider.VoiceConnection, call: voice_provider.ToolCall
    ) -> None:
        """Perform a call at most once and reply on the connection that asked.

        A call that is delivered again gets the first answer. A cancelled wait
        does not stop a handler that has started, because it may have committed.

        :param connection: The connection that asked.
        :param call: The call.
        """
        # Ask the buffer directly: the sender may be stuck and not know yet.
        if self._microphone.take_loss():
            self._input_incomplete = True
        answer = self._answers.get(call.id)
        if answer is None and self._input_incomplete:
            response: Mapping[str, Any] = {
                "error": "Part of the user's speech was lost. Nothing was done."
                " Ask them to repeat the whole instruction."
            }
        else:
            if answer is None:
                answer = asyncio.ensure_future(self._perform(call))
                self._answers[call.id] = answer
                while len(self._answers) > _MAX_REMEMBERED_CALLS:
                    self._answers.popitem(last=False)
            response = await asyncio.shield(answer)
        if connection is self._connection:
            with contextlib.suppress(voice_provider.ProviderError):
                await connection.send_tool_response(call, response)
        self._touch()

    async def _perform(self, call: voice_provider.ToolCall) -> Mapping[str, Any]:
        """Run the handler, turning any failure into a refusal.

        :param call: The call.
        :returns: The handler's answer or an error.
        """
        try:
            async with asyncio.timeout(self._limits.tool):
                return await self._handle_tool(call)
        except Exception as error:
            _log.error("tool %.40r failed: %s", call.name, type(error).__name__)
            return {"error": "The request failed. Check the state before retrying."}

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _start_microphone(self) -> None:
        """Accept frames, then open the device that produces them."""
        self._microphone.open()
        try:
            self._audio.start_capture(self._microphone.push)
        except Exception:
            self._microphone.close()
            raise

    def _touch(self) -> None:
        """Note that something happened in the conversation."""
        self._last_activity = asyncio.get_running_loop().time()

    async def _watch_idle(self) -> None:
        """Return once nothing has happened for the idle time.

        Speech being played and tool calls in progress count as activity.
        """
        loop = asyncio.get_running_loop()
        while True:
            if self._playback.is_playing or self._calls:
                self._touch()
            remaining = self._last_activity + self._limits.idle - loop.time()
            if remaining <= 0:
                return
            await asyncio.sleep(min(remaining, 0.25))


async def _completes_within(awaitable: Awaitable[Any], seconds: float) -> bool:
    """Return whether ``awaitable`` completes within ``seconds``."""
    try:
        async with asyncio.timeout(seconds):
            await awaitable
    except TimeoutError:
        return False
    return True
