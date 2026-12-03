"""One spoken conversation, from "hello" to hanging up.

Think of a phone call with a slightly unreliable network. This file holds the phone. It
sends your voice, plays the answers, shuts up the moment you interrupt, passes on
Gemini's requests and redials when the line drops.

It knows nothing about tasks, on purpose. Hang up, drop the call, throw the phone in a
lake: your tasks carry on (R02.3, R03.1).

Requirements: R01.3, R02, R03; properties P07 and P08. Design: ``docs/LLD.md`` sections
3 and 4.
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
_MAX_REFUSALS: Final[int] = 64


class SessionState(Enum):
    """How the line to Gemini is doing. Says nothing about your mic or your tasks."""

    CONNECTING = "connecting"
    CONNECTED = "connected"
    RECONNECTING = "reconnecting"
    CLOSED = "closed"


class EndReason(Enum):
    """Why we hung up: you went quiet, you asked, or the line died for good."""

    IDLE = "idle"
    REQUESTED = "requested"
    CONNECTION_LOST = "connection lost"


@dataclass(frozen=True)
class SessionLimits:
    """How patient Voi is, in seconds (``docs/LLD.md`` sections 3 and 4).

    - ``idle``: nothing happening for this long? Hang up.
    - ``connect``: how long one dialling attempt may take.
    - ``retry_delays``: pauses between redials. They grow, because hammering a server
      that is already struggling is rude.
    - ``tool``: how long one request from Gemini may take.
    - ``connecting_audio``: how much speech to keep while still dialling.
    - ``live_audio``: how much speech may queue once connected.
    """

    idle: float = 30.0
    connect: float = 10.0
    retry_delays: tuple[float, ...] = (1.0, 2.0, 4.0)
    tool: float = 10.0
    connecting_audio: float = 5.0
    live_audio: float = 1.0


class _ConnectionLostError(Exception):
    """The line dropped and nobody hung up."""


class VoiceSession:
    """Runs one conversation. Used once, then thrown away.

    Use it from the event loop's thread only. The sound driver has its own thread and
    may touch nothing but the two audio buffers, which have locks for exactly that.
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
        """Get everything ready. Nothing is open until ``run``.

        - ``provider``: opens lines to the model.
        - ``audio``: mic and speaker.
        - ``handle_tool``: does what Gemini asks for, or refuses.
        - ``limits``: how patient to be.
        - ``on_event``: gets told everything, for display. It must not dawdle, because
          the whole conversation waits for it.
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
        self._refusals: set[asyncio.Task[None]] = set()
        # Held while something is being sent, so that "the microphone is closed" cannot
        # arrive after the first words of a microphone that is open again.
        self._sending = asyncio.Lock()
        self._input_incomplete = False
        self._last_activity = 0.0

    @property
    def is_muted(self) -> bool:
        """Whether you closed the microphone."""
        return self._muted

    @property
    def is_connected(self) -> bool:
        """Whether the line to the model is open right now."""
        return self._connection is not None

    @property
    def is_speaking(self) -> bool:
        """Whether Voi's voice is coming out of the speaker, or about to."""
        return self._playback.is_playing

    def take_microphone_peak(self) -> int:
        """The loudest sample (0 to 32,768) since the last time somebody asked."""
        return self._microphone.take_peak()

    async def send_picture(self, jpeg: bytes) -> None:
        """Show the model one picture. Without a line, it raises ``ProviderError``."""
        if self._connection is None:
            raise voice_provider.ProviderError("not connected", retryable=True)
        await self._connection.send_picture(jpeg)

    async def send_note(self, text: str) -> bool:
        """Deliver a short text update from Voi to the active model connection.

        Returns ``True`` if the update was sent, or ``False`` if the session is
        not connected or sending failed.
        """
        connection = self._connection
        if connection is None or self._end.is_set():
            return False
        async with self._sending:
            if self._connection is not connection or self._end.is_set():
                return False
            try:
                await connection.send_note(text)
            except voice_provider.ProviderError:
                return False
            self._touch()
            return True

    def end(self) -> None:
        """Hang up. This only raises a flag; ``run`` tidies up. Tasks carry on."""
        self._end.set()

    async def mute(self) -> None:
        """Close the mic and bin any audio that has not been sent yet (R01.3).

        Binning matters. Otherwise what you said just before muting would be sent after
        it, which is the opposite of muting.
        """
        if self._muted:
            return
        self._muted = True
        self._microphone.close()
        self._audio.stop_capture()
        if self._connection is not None:
            connection = self._connection
            async with self._sending:
                if self._muted:
                    with contextlib.suppress(voice_provider.ProviderError):
                        await connection.end_audio()

    def unmute(self) -> None:
        """Open the mic again. Only for something the user did on this computer.

        Gemini never gets to call this. If the mic will not open, it raises
        ``AudioUnavailableError`` and you stay muted.
        """
        if self._muted and not self._end.is_set():
            self._start_microphone()
            self._muted = False
            self._touch()

    async def run(self) -> EndReason:
        """Hold the conversation until it ends, then say why it ended.

        The mic opens before we are connected, so you can start talking straight away.
        The ``finally`` part closes everything, however we got there.

        Raises ``AudioUnavailableError`` if the mic or speaker will not open, and
        ``ProviderError`` if redialling cannot help, such as an account with no credit.
        """
        self._touch()
        try:
            if self._end.is_set():
                return EndReason.REQUESTED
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
            for call in [*self._calls.values(), *self._refusals]:
                call.cancel()
            self._on_event(SessionState.CLOSED)
            # A request that has begun is not cut off, but nobody may close the
            # database under it. The time limit for requests ends this wait.
            begun = [answer for answer in self._answers.values() if not answer.done()]
            if begun:
                await asyncio.wait(begun)

    # ------------------------------------------------------------------
    # Connection lifecycle
    # ------------------------------------------------------------------

    async def _converse(self) -> EndReason:
        """Stay on the line. If it drops, redial. If redialling keeps failing, give up.

        Three things race here: the call itself, you hanging up, and the idle timer.
        First one to finish wins.

        A call that delivered something resets the failure count, so a long chat with
        the odd hiccup is never cut off for old sins.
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
        """Open one line and use it until it drops.

        Returns whether the line ever delivered anything. Raises ``ProviderError`` if it
        could not be opened, or was refused in a way that redialling cannot fix.

        The resumption handle is Gemini's "where were we?" ticket. It is used once: a
        bad ticket must not spoil every later attempt.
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
        self._input_incomplete = False
        self._on_event(SessionState.CONNECTED)
        generation = self._playback.interrupt()
        received = False

        async def receive() -> None:
            """Deal with everything Gemini sends, in order."""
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
        """Send your voice, in order, as fast as the line takes it.

        While dialling we keep several seconds of speech. Once that has been sent, the
        queue shrinks: live audio that is five seconds old is not live.
        """
        while True:
            frame = self._microphone.take()
            if frame is None:
                # The speech kept while connecting has been sent.
                self._microphone.set_capacity(self._limits.live_audio)
                frame = await self._microphone.get()
            if self._microphone.take_loss():
                self._input_incomplete = True
            async with self._sending:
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
        """Handle one event from Gemini without waiting for anything.

        No ``await`` in here. If this paused, an "I am being interrupted" message could
        sit in the queue behind it while Voi kept talking over you.

        Takes and returns the playback *generation*: a number that says which answer a
        piece of speech belongs to. After an interruption the number changes, and speech
        with the old number is refused.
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
                | voice_provider.TokensUsed()
            ):
                pass
        if not isinstance(
            event,
            voice_provider.ResumptionHandle
            | voice_provider.GoingAway
            | voice_provider.TokensUsed,
        ):
            self._touch()
        self._on_event(event)
        return generation

    def _start_call(
        self, connection: voice_provider.VoiceConnection, call: voice_provider.ToolCall
    ) -> None:
        """Deal with Gemini's request on the side, so we keep listening meanwhile.

        At most eight at once. More are refused with an answer, because a model that
        hears nothing waits forever. The same request twice at the same time is ignored:
        its first copy will be answered.
        """
        if call.id in self._calls:
            _log.warning("tool call ignored")
            return
        if len(self._calls) >= _MAX_PARALLEL_CALLS:
            _log.warning("tool call refused: too many at once")
            if len(self._refusals) < _MAX_REFUSALS:
                refusal = asyncio.create_task(self._refuse_call(connection, call))
                self._refusals.add(refusal)
                refusal.add_done_callback(self._refusals.discard)
            return
        task = asyncio.create_task(self._answer(connection, call))
        self._calls[call.id] = task
        task.add_done_callback(lambda _task: self._calls.pop(call.id, None))

    @staticmethod
    async def _refuse_call(
        connection: voice_provider.VoiceConnection, call: voice_provider.ToolCall
    ) -> None:
        """Say that there are too many requests at once. Nothing was done."""
        with contextlib.suppress(voice_provider.ProviderError):
            await connection.send_tool_response(
                call,
                {
                    "error": "Too many requests at once. This one was not carried out."
                    " Ask again when the others are done."
                },
            )

    async def _answer(
        self, connection: voice_provider.VoiceConnection, call: voice_provider.ToolCall
    ) -> None:
        """Do a request at most once, and reply on the line that asked.

        - Asked twice, perhaps after a reconnect? It gets the first answer. Nothing runs
          again.
        - Part of your speech got lost? Nothing new is done. "Do not delete it" minus
          the "do not" is a bad day.
        - Cancelled? We stop waiting, but work that has started is left to finish,
          because it may already have been saved. That is what ``shield`` is for.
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
        """Run the handler. If it breaks or takes too long, answer with a plain refusal.

        The log gets only the type of error, since the message could hold something
        private.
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
        """Open the buffer, then the mic that fills it. If the mic fails, shut the
        buffer again.
        """
        self._microphone.open()
        try:
            self._audio.start_capture(self._microphone.push)
        except Exception:
            self._microphone.close()
            raise

    def _touch(self) -> None:
        """Note that something just happened, so the idle timer starts over."""
        self._last_activity = asyncio.get_running_loop().time()

    async def _watch_idle(self) -> None:
        """Finish once nothing has happened for a while.

        Voi talking and requests in progress both count as something happening. Hanging
        up on someone mid-sentence is for exes.

        While the line is down, the clock stands still, for as long as all the redials
        may take. Nobody can be told anything then, so it is not *your* silence.
        """
        loop = asyncio.get_running_loop()
        limits = self._limits
        patience = limits.connect * (len(limits.retry_delays) + 1)
        patience += sum(limits.retry_delays) + 1
        since, down, last_look = self._last_activity, 0.0, loop.time()
        while True:
            now = loop.time()
            if self._playback.is_playing or self._calls:
                self._touch()
            if self._last_activity != since:
                since, down = self._last_activity, 0.0
            elif self._connection is None:
                down = min(down + now - last_look, patience)
            last_look = now
            remaining = since + limits.idle + down - now
            if remaining <= 0:
                return
            await asyncio.sleep(min(remaining, 0.25))


async def _completes_within(awaitable: Awaitable[Any], seconds: float) -> bool:
    """Whether ``awaitable`` finishes within ``seconds``. If not, it gets cancelled."""
    try:
        async with asyncio.timeout(seconds):
            await awaitable
    except TimeoutError:
        return False
    return True
