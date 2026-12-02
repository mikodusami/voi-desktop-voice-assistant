"""``voi start --foreground``: spoken conversation with a development trigger.

Press Enter to start or end a conversation, ``m`` to mute or unmute, and ``q``
to quit. The wake phrase replaces the trigger in T08, and delegation to real
executors arrives with T07. Until then the model can only list stored tasks and
end the conversation.

:requirements: R01.3, R02, R03, R13.4, R14; ADR-15.
"""

import asyncio
import contextlib
from collections.abc import AsyncIterator, Callable, Mapping
from importlib import resources
from typing import Any, Final

from voi.audio.backend import AudioBackend, AudioUnavailableError
from voi.audio.mic_check import QUIET_PEAK
from voi.memory.state_store import StateStore
from voi.security.engine import PermissionEngine
from voi.voice.provider import (
    InputText,
    OutputText,
    ProviderError,
    ToolCall,
    TurnComplete,
    VoiceEvent,
    VoiceProvider,
)
from voi.voice.session import SessionLimits, SessionState, VoiceSession

__all__ = ["TOOLS", "Foreground", "load_instruction"]

TOOLS: Final[tuple[Mapping[str, Any], ...]] = (
    {
        "name": "list_tasks",
        "description": "List the user's most recent tasks with their real status.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "end_conversation",
        "description": "Stop listening. Tasks keep running.",
        "parameters": {"type": "object", "properties": {}},
    },
)
"""Functions offered to the model. Neither changes a task."""


def load_instruction() -> str:
    """Return Voi's version-controlled system instruction."""
    return (resources.files("voi.voice") / "instruction.md").read_text(encoding="utf-8")


class Foreground:
    """Runs conversations one at a time from simple local commands."""

    def __init__(
        self,
        store: StateStore,
        provider: VoiceProvider,
        audio: AudioBackend,
        permissions: PermissionEngine,
        show: Callable[[str], None],
        *,
        limits: SessionLimits | None = None,
        latch_seconds: float = 0.25,
        silence_seconds: float = 5.0,
    ) -> None:
        """Connect the parts.

        :param store: The open state store.
        :param provider: Opens model connections.
        :param audio: The sound hardware.
        :param permissions: Holds the emergency latch.
        :param show: Prints one line for the user.
        :param limits: Conversation time limits.
        :param latch_seconds: How often the emergency latch is read.
        :param silence_seconds: When to warn about a microphone that hears
            nothing.
        """
        self._store = store
        self._provider = provider
        self._audio = audio
        self._permissions = permissions
        self._show = show
        self._limits = limits
        self._latch_seconds = latch_seconds
        self._silence_seconds = silence_seconds
        self._session: VoiceSession | None = None
        self._running: asyncio.Task[None] | None = None
        self._said: list[str] = []

    async def run(self, commands: AsyncIterator[str]) -> None:
        """Obey local commands until ``q`` or the end of input.

        :param commands: Lines typed by the user.
        """
        self._show("Enter: start or end talking.  m: mute.  q: quit.")
        watcher = asyncio.create_task(self._watch_latch())
        try:
            async for line in commands:
                match line.strip().lower():
                    case "q":
                        break
                    case "m":
                        await self._toggle_mute()
                    case "":
                        await self._toggle_conversation()
                    case _:
                        self._show("Unknown command. Use Enter, m or q.")
        finally:
            watcher.cancel()
            await asyncio.gather(watcher, return_exceptions=True)
            await self._stop()

    async def _toggle_conversation(self) -> None:
        """Start a conversation, or end the current one."""
        if self._session is not None:
            await self._stop()
            return
        if await self._permissions.emergency_engaged():
            self._show("Emergency stop is active. Run: voi emergency-reset")
            return
        self._session = VoiceSession(
            self._provider,
            self._audio,
            self._handle_tool,
            limits=self._limits,
            on_event=self._report,
        )
        self._running = asyncio.create_task(self._converse(self._session))

    async def _converse(self, session: VoiceSession) -> None:
        """Run one conversation and say how it ended."""
        listener = asyncio.create_task(self._warn_if_silent(session))
        try:
            reason = await session.run()
            self._show(f"Conversation over ({reason.value}). Tasks are unaffected.")
        except (AudioUnavailableError, ProviderError) as error:
            self._show(f"Conversation failed: {error}.")
        except Exception as error:
            self._show(f"Conversation failed unexpectedly ({type(error).__name__}).")
        finally:
            listener.cancel()
            self._session = None

    async def _warn_if_silent(self, session: VoiceSession) -> None:
        """Explain a microphone that has heard nothing since it was opened."""
        await asyncio.sleep(self._silence_seconds)
        if not session.is_muted and session.take_microphone_peak() <= QUIET_PEAK:
            self._show("I cannot hear anything. Press q, then run: voi mic-check")

    async def _stop(self) -> None:
        """End the current conversation and wait until the microphone is closed."""
        if self._session is not None:
            self._session.end()
        if self._running is not None:
            await asyncio.gather(self._running, return_exceptions=True)
            self._running = None

    async def _toggle_mute(self) -> None:
        """Mute or unmute the current conversation."""
        session = self._session
        if session is None:
            self._show("The microphone is already closed.")
        elif not session.is_muted:
            await session.mute()
            self._show("Muted. The microphone is closed.")
        else:
            try:
                session.unmute()
                self._show("Listening again.")
            except AudioUnavailableError as error:
                self._show(f"Still muted: {error}.")

    async def _watch_latch(self) -> None:
        """Stop all audio whenever the emergency latch is engaged (R14)."""
        while True:
            if self._session is not None and (
                await self._permissions.emergency_engaged()
            ):
                self._show("Emergency stop: the microphone and speech are off.")
                await self._stop()
            await asyncio.sleep(self._latch_seconds)

    async def _handle_tool(self, call: ToolCall) -> Mapping[str, Any]:
        """Perform an offered function and refuse every other.

        :param call: The model's request.
        :returns: Committed facts or an error.
        """
        if call.arguments:
            return {"error": "This function takes no arguments."}
        match call.name:
            case "list_tasks":
                tasks = await self._store.list_tasks(limit=20)
                return {
                    "tasks": [
                        {"title": task.title, "status": task.status.value}
                        for task in tasks
                    ]
                }
            case "end_conversation":
                if self._session is not None:
                    # Leave a moment for the answer to a goodbye.
                    asyncio.get_running_loop().call_later(2.0, self._session.end)
                return {"ok": True}
            case _:
                return {"error": "There is no such function."}

    def _report(self, event: VoiceEvent | SessionState) -> None:
        """Print state changes and the transcript. Nothing is stored."""
        match event:
            case SessionState():
                self._show(f"[{event.value}]")
            case InputText():
                self._show(f"You: {event.text.strip()}")
            case OutputText():
                self._said.append(event.text)
            case TurnComplete() if self._said:
                self._show(f"Voi: {''.join(self._said).strip()}")
                self._said.clear()
            case _:
                pass


async def typed_commands(read: Callable[[], str]) -> AsyncIterator[str]:
    """Yield typed lines until input ends.

    :param read: Returns the next line, or ``""`` at the end of input.
    :yields: Each line.
    """
    with contextlib.suppress(EOFError):
        while line := await asyncio.to_thread(read):
            yield line
