"""Voice demo: talk to Voi's real task engine, with simulated work.

Run it from the repository root, then say "Hey Voi, research speech models"::

    uv run python experiments/voice_demo/demo.py

Options: ``--type`` reads typed lines instead of the microphone, ``--quiet``
prints replies without speaking, ``--seconds N`` sets how long simulated work
takes, and ``--wake PHRASE`` changes the wake phrase.

What is real: on-device speech recognition, the wake phrase, the orchestrator,
the database and the spoken replies. What is not: the work itself, which only
waits, and the understanding of commands, which is a few fixed patterns. The
full product uses a realtime voice model for that (T06 and T07).

Tasks are kept in a temporary database that is deleted at the end.

:requirements: an experiment for R01, R04, R05, R06 and R15; not a release
    feature.
"""

import argparse
import asyncio
import json
import re
import sys
import tempfile
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import aclosing
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from voi.audio.wake import WakePhrase
from voi.config import ConfigError, default_config_path, load_settings
from voi.core.models import (
    CancelAllTasks,
    CancelTask,
    Command,
    CommandSource,
    CreateTask,
    EventType,
    ExecutionAttempt,
    ExecutionResult,
    ModifyTask,
    Task,
    TaskStatus,
)
from voi.events.bus import EventBus
from voi.memory.state_store import StateStore
from voi.orchestration.executor import CancellationToken, ExecutorPolicy
from voi.orchestration.orchestrator import CommandResult, Orchestrator
from voi.security.engine import PermissionEngine

_REQUEST = re.compile(
    r"(?:please |can you |could you |have claude |ask claude to )*"
    r"((?:research|investigate|find|compare|check|fix|write|run|test|build|review"
    r"|summari[sz]e|look into)\b.+)",
    re.IGNORECASE,
)
_STATUS = re.compile(r"\b(status|progress|what are you doing|what's running)\b", re.I)
_CANCEL_ALL = re.compile(r"(?:cancel|stop) (?:everything|all)\b", re.IGNORECASE)
_CANCEL = re.compile(r"(?:cancel|stop)\b(.*)", re.IGNORECASE)
_CHANGE = re.compile(r"actually\b[, ]*(.+)", re.IGNORECASE)
_FILLER = frozenset({"the", "a", "an", "task", "one", "my", "that", "about"})

_ENDINGS = {
    EventType.TASK_COMPLETED: "has finished",
    EventType.TASK_FAILED: "has failed",
    EventType.TASK_CANCELLED: "was cancelled",
    EventType.TASK_INTERRUPTED: "was interrupted",
}


class SimulatedExecutor:
    """Pretends to work by waiting. It touches nothing."""

    def __init__(self, seconds: float) -> None:
        """Create an executor whose tasks take ``seconds``."""
        self._seconds = seconds
        self._running: set[UUID] = set()

    async def execute(
        self, task: Task, attempt: ExecutionAttempt, cancellation: CancellationToken
    ) -> ExecutionResult:
        """Wait, or stop early when asked."""
        self._running.add(attempt.id)
        try:
            async with asyncio.timeout(self._seconds):
                await cancellation.wait()
        except TimeoutError:
            pass
        finally:
            self._running.discard(attempt.id)
        stopped = cancellation.is_cancelled
        return ExecutionResult(
            task_id=task.id,
            attempt_id=attempt.id,
            revision=attempt.task_revision,
            success=not stopped,
            summary="Simulated work; nothing was done",
            error="stopped on request" if stopped else None,
            finished_at=datetime.now(UTC),
        )

    async def interrupt(self, attempt_id: UUID) -> bool:
        """Return whether the attempt has stopped waiting."""
        return attempt_id not in self._running


class DemoAssistant:
    """Turns utterances into engine commands and engine events into speech."""

    def __init__(
        self,
        orchestrator: Orchestrator,
        bus: EventBus,
        wake_phrase: str,
        speak: Callable[[str], Awaitable[None]],
    ) -> None:
        """Connect the assistant to an engine and a voice."""
        self._orchestrator = orchestrator
        self._bus = bus
        self._wake = WakePhrase(wake_phrase)
        self._speak = speak
        self._awaiting_command = False

    async def hear(self, utterance: str) -> None:
        """Respond to one utterance if it is addressed to Voi.

        :param utterance: Transcribed speech.
        """
        if self._awaiting_command and utterance.strip(" .!?").lower() == "yes":
            return  # Without headphones the microphone hears Voi's own "Yes?".
        command = self._wake.command_in(utterance)
        if command is None and self._awaiting_command:
            command = utterance
        self._awaiting_command = command == ""
        if command is not None:
            await self._speak(await self._respond(command) if command else "Yes?")

    async def announce(self) -> None:
        """Speak when a task ends or restarts, until cancelled."""
        async with aclosing(self._bus.subscribe(0)) as events:
            async for event in events:
                title = (await self._orchestrator.get_task(event.task_id)).title
                if event.type is EventType.TASK_RUNNING and event.revision > 1:
                    await self._speak(f"Restarted with your change: {title}.")
                elif event.type is EventType.TASK_INTERRUPTED and not event.attempt_id:
                    continue  # A step of a redirect; the restart is announced.
                elif ending := _ENDINGS.get(event.type):
                    await self._speak(f"The simulated task, {title}, {ending}.")

    async def _respond(self, text: str) -> str:
        """Carry out a command and return the reply.

        :param text: The words after the wake phrase.
        :returns: A sentence based on what the engine committed.
        """
        text = text.rstrip(" .!?")
        if _STATUS.search(text):
            return await self._status()
        if _CANCEL_ALL.match(text):
            result = await self._send(CancelAllTasks())
            return f"Cancelling {len(result.affected)}."
        if match := _CANCEL.match(text):
            task, question = await self._find(match[1])
            if task is None:
                return question
            result = await self._send(CancelTask(task_id=task.id))
            return f"Cancelling: {task.title}." if result.accepted else "I could not."
        if match := _CHANGE.match(text):
            task, question = await self._find("")
            if task is None:
                return question
            await self._send(ModifyTask(task_id=task.id, instruction=match[1]))
            return f"Changing: {task.title}."
        if match := _REQUEST.match(text):
            return await self._create(match[1])
        return "I did not start anything. Ask me to research, check or compare."

    async def _create(self, request: str) -> str:
        """Create a task and report whether it runs or waits."""
        title = (request[0].lower() + request[1:])[:200]
        result = await self._send(CreateTask(title=title, objective=request))
        if result.task_id is None:
            return f"I could not accept that: {result.reason}."
        task = await self._orchestrator.get_task(result.task_id)
        verb = "Queued" if task.status is TaskStatus.QUEUED else "Started"
        return f"{verb}: {title}."

    async def _status(self) -> str:
        """Describe the committed state of unfinished tasks."""
        tasks = await self._unfinished()
        if not tasks:
            return "Nothing is running."
        queued = sum(task.status is TaskStatus.QUEUED for task in tasks)
        names = "; ".join(f"{task.title}, {task.status}" for task in tasks)
        return f"{len(tasks) - queued} running, {queued} queued. {names}."

    async def _find(self, words: str) -> tuple[Task | None, str]:
        """Return the only unfinished task matching ``words``, or a question."""
        wanted = set(re.findall(r"\w+", words.lower())) - _FILLER
        matches = [
            task
            for task in await self._unfinished()
            if wanted <= set(re.findall(r"\w+", task.title.lower()))
        ]
        if len(matches) == 1:
            return matches[0], ""
        if matches:
            return None, "Which one? " + "; ".join(task.title for task in matches) + "."
        return None, "I found no unfinished task like that."

    async def _unfinished(self) -> Sequence[Task]:
        """Return unfinished tasks, oldest first."""
        ended = {TaskStatus.COMPLETED, TaskStatus.CANCELLED, TaskStatus.FAILED}
        tasks = await self._orchestrator.list_tasks()
        return [task for task in reversed(tasks) if task.status not in ended]

    async def _send(
        self, payload: CreateTask | ModifyTask | CancelTask | CancelAllTasks
    ) -> CommandResult:
        """Send one command to the engine."""
        return await self._orchestrator.handle(
            Command(
                id=uuid4(),
                correlation_id=uuid4(),
                source=CommandSource.VOICE,
                payload=payload,
                created_at=datetime.now(UTC),
            )
        )


class Voice:
    """Prints replies and speaks them one at a time."""

    def __init__(self, *, quiet: bool) -> None:
        """Create a voice; ``quiet`` prints only."""
        self._quiet = quiet
        self._lock = asyncio.Lock()

    async def speak(self, text: str) -> None:
        """Print ``text`` and say it with the Mac's local voice."""
        print(f"Voi: {text}", flush=True)
        if not self._quiet:
            async with self._lock:
                # The text is read from stdin, so it can never be an option.
                say = await asyncio.create_subprocess_exec(
                    "/usr/bin/say", "-f", "-", stdin=asyncio.subprocess.PIPE
                )
                await say.communicate(text.encode())


async def typed_lines() -> AsyncIterator[str]:
    """Yield lines from standard input until it closes."""
    while line := await asyncio.to_thread(sys.stdin.readline):
        yield line.strip()


async def spoken_lines(folder: Path) -> AsyncIterator[str]:
    """Build the Swift listener in ``folder`` and yield what it hears.

    :param folder: A private temporary directory.
    :yields: One transcribed utterance at a time.
    :raises RuntimeError: If the listener cannot be built.
    """
    source = Path(__file__).with_name("Listener.swift")
    main = folder / "main.swift"  # Swift allows top-level code only in main.swift.
    main.write_bytes(source.read_bytes())
    program = folder / "listener"
    print("Building the listener (a few seconds)...", flush=True)
    build = await asyncio.create_subprocess_exec(
        "/usr/bin/xcrun", "swiftc", "-suppress-warnings", main, "-o", program
    )
    if await build.wait() != 0:
        raise RuntimeError("the Swift listener could not be built")
    listener = await asyncio.create_subprocess_exec(
        program, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE
    )
    output = listener.stdout
    try:
        while output is not None and (line := await output.readline()):
            yield str(json.loads(line)["text"])
    finally:
        if listener.returncode is None:
            listener.terminate()
        await listener.wait()


async def run(options: argparse.Namespace, wake_phrase: str) -> None:
    """Run the demo until input ends or it is interrupted."""
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        store = await StateStore.open(folder / "demo.sqlite3")
        bus = EventBus(store.events_after)
        store.set_commit_listener(bus.notify)
        orchestrator = Orchestrator(
            store,
            {"simulated": ExecutorPolicy(SimulatedExecutor(options.seconds))},
            "simulated",
            load_settings(default_config_path(Path.home())).orchestration,
            PermissionEngine(store),
        )
        voice = Voice(quiet=options.quiet)
        assistant = DemoAssistant(orchestrator, bus, wake_phrase, voice.speak)
        announcer = asyncio.create_task(assistant.announce())
        print("SIMULATED WORK: tasks only wait; nothing is researched or changed.")
        print(f'Say "{wake_phrase}, research speech models". Press Ctrl+C to stop.')
        try:
            lines = typed_lines() if options.type else spoken_lines(folder)
            async for line in lines:
                print(f"Heard: {line}", flush=True)
                await assistant.hear(line)
        finally:
            announcer.cancel()
            await asyncio.gather(announcer, return_exceptions=True)
            await orchestrator.shutdown()
            await store.close()


def main() -> None:
    """Parse the options and run the demo."""
    parser = argparse.ArgumentParser(description="Voi voice demo (simulated work)")
    parser.add_argument("--type", action="store_true", help="type instead of speaking")
    parser.add_argument("--quiet", action="store_true", help="print, do not speak")
    parser.add_argument("--seconds", type=float, default=20, help="length of a task")
    parser.add_argument("--wake", help="wake phrase; default: audio.wake_word")
    options = parser.parse_args()
    try:
        configured = load_settings(default_config_path(Path.home())).audio.wake_word
        asyncio.run(run(options, options.wake or configured))
    except KeyboardInterrupt:
        print("\nStopped.")
    except (ConfigError, RuntimeError, ValueError) as error:
        sys.exit(f"Cannot start: {error}")


if __name__ == "__main__":
    main()
