"""Runs approved commands and stops them with evidence.

A command is a fixed template from local configuration: an absolute executable
and a complete argument list. No model text becomes an argument and no shell is
involved. Each command runs in its own session with a minimal environment,
bounded output and a time limit.

Stopping escalates from SIGTERM to SIGKILL for the whole process group and then
checks that the group is empty. A process that Voi no longer holds a handle for
is signalled only if its PID *and* start time match the record.

.. warning::

   A process group is not containment. A program that deliberately starts a new
   session leaves the group. If it keeps the output pipe open, the stop is
   reported as unverified; if it closes everything, it cannot be seen. Run only
   trusted projects until the F6 containment probe passes.

:requirements: R06, R07.2, R13, R16; properties P02 and P06.
"""

import asyncio
import contextlib
import logging
import os
import signal
import stat
import tempfile
from collections.abc import Callable, Iterator, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Final, Self
from uuid import UUID, uuid4

from pydantic import Field, model_validator

from voi.core.models import Record, Title, UtcDatetime
from voi.memory.state_store import StateStore
from voi.orchestration.executor import CancellationToken
from voi.runtime.process_identity import process_start
from voi.security.models import AbsolutePath, ExecutionContext, Operation, RiskLevel

__all__ = [
    "CommandError",
    "CommandTemplate",
    "ManagedProcess",
    "ProcessOutcome",
    "ProcessSupervisor",
]

_FORBIDDEN: Final[frozenset[str]] = frozenset(
    {
        "bash",
        "csh",
        "dash",
        "doas",
        "fish",
        "ksh",
        "launchctl",
        "login",
        "osascript",
        "sh",
        "su",
        "sudo",
        "tcsh",
        "zsh",
    }
)
"""Shells and privilege tools, which no template may run (R13.3)."""

_SEARCH_PATH: Final[str] = "/usr/bin:/bin:/usr/sbin:/sbin"
_UNKNOWN: Final[str] = "unknown"
"""The start of a process that was over, or unreadable, before it could be noted."""

_log = logging.getLogger(__name__)


class CommandError(Exception):
    """A command could not be started safely."""


class CommandTemplate(Record):
    """One approved command, taken from local configuration.

    :ivar name: The tool name that a grant must allow.
    :ivar executable: Absolute path of the program.
    :ivar arguments: The complete, fixed argument list.
    :ivar risk: Running project code is at least ``REVERSIBLE``.
    """

    name: Title
    executable: AbsolutePath
    arguments: Annotated[tuple[str, ...], Field(max_length=100)] = ()
    risk: RiskLevel = RiskLevel.REVERSIBLE
    timeout_seconds: float = Field(default=600, gt=0, le=86_400)
    max_output_bytes: int = Field(default=1_000_000, ge=0, le=10_000_000)

    @model_validator(mode="after")
    def _check_command(self) -> Self:
        """Refuse shells, privilege tools and unusable arguments.

        :returns: ``self``.
        :raises ValueError: If the command is never allowed.
        """
        if Path(self.executable).name.casefold() in _FORBIDDEN:
            raise ValueError("shells and privilege tools are not allowed")
        if any("\0" in argument for argument in self.arguments):
            raise ValueError("an argument contains a NUL character")
        return self

    def operation(self, workspace: str) -> Operation:
        """Describe running this command, for the permission engine.

        :param workspace: The absolute working directory.
        :returns: The operation to authorise.
        """
        return Operation(
            tool=self.name,
            risk=self.risk,
            summary=f"run {self.name}",
            reads=(workspace,),
            writes=(workspace,) if self.risk > RiskLevel.READ_ONLY else (),
            arguments=(self.executable, *self.arguments),
        )


class ManagedProcess(Record):
    """A process that Voi started, kept so a later run can recognise it."""

    id: UUID
    attempt_id: UUID
    pid: int = Field(gt=1)
    start_identity: str
    started_at: UtcDatetime


class ProcessOutcome(Record):
    """How a command ended.

    :ivar exit_code: Negative for a signal; ``None`` if it never ended.
    :ivar truncated: Whether output beyond the limit was discarded.
    :ivar stopped: Whether Voi stopped it, by request or by timeout.
    :ivar verified: Whether nothing in its process group is running and nobody
        holds its output open.
    """

    exit_code: int | None
    stdout: bytes
    stderr: bytes
    truncated: bool
    stopped: bool
    timed_out: bool
    verified: bool


def _utc_now() -> datetime:
    """Return the current UTC time."""
    return datetime.now(UTC)


def _group_is_empty(group: int) -> bool:
    """Return whether no process is left in a process group.

    :param group: A process group ID.
    :returns: ``False`` if a member exists or that cannot be determined.
    """
    try:
        os.killpg(group, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        # macOS also reports this for a group that holds only zombies.
        return False
    return False


def _check_executable(path: str) -> None:
    """Raise unless a program is safe to start.

    :param path: Absolute path of the program.
    :raises CommandError: If it is missing, not an executable file, or another
        user could replace its content.
    """
    try:
        status = os.stat(path)
    except OSError:
        raise CommandError("the executable does not exist") from None
    if not stat.S_ISREG(status.st_mode) or not os.access(path, os.X_OK):
        raise CommandError("the executable is not a program")
    if status.st_mode & (stat.S_IWGRP | stat.S_IWOTH) or status.st_uid not in {
        0,
        os.getuid(),
    }:
        raise CommandError("the executable could be changed by another user")
    if Path(os.path.realpath(path)).name.casefold() in _FORBIDDEN:
        raise CommandError("the executable is a shell or privilege tool")


def _check_workspace(path: str) -> None:
    """Raise unless a path is a real folder reached without symbolic links.

    :param path: The absolute working directory.
    :raises CommandError: If it is missing, not a folder or reached by a link.
    """
    if os.path.realpath(path) != path or not os.path.isdir(path):
        raise CommandError("the workspace is not a plain folder")


class _Output:
    """A pipe that is read to its end but keeps only a bounded part.

    Voi owns the pipe instead of using ``asyncio.subprocess.PIPE``: with that,
    ``Process.wait`` does not return until every holder of the pipe has closed
    it, so an escaped child would hide the exit of its parent.
    """

    def __init__(
        self, limit: int, watch: Callable[[bytes], None] = lambda _chunk: None
    ) -> None:
        """Keep at most ``limit`` bytes, and show each new piece to ``watch``."""
        self._limit = limit
        self._watch = watch
        self._stream = asyncio.StreamReader()
        self._transport: asyncio.ReadTransport | None = None
        self.write_end = -1
        self.data = bytearray()
        self.truncated = False

    async def open(self) -> None:
        """Create the pipe. The program inherits :attr:`write_end`."""
        read_end, self.write_end = os.pipe()
        self._transport, _ = await asyncio.get_running_loop().connect_read_pipe(
            lambda: asyncio.StreamReaderProtocol(self._stream),
            os.fdopen(read_end, "rb", buffering=0),
        )

    def close_write_end(self) -> None:
        """Close Voi's copy, so that the pipe ends with its last other holder."""
        if self.write_end >= 0:
            os.close(self.write_end)
            self.write_end = -1

    def close(self) -> None:
        """Release both ends."""
        self.close_write_end()
        if self._transport is not None:
            self._transport.close()

    async def drain(self) -> None:
        """Read until the pipe closes, so that the program never blocks."""
        while chunk := await self._stream.read(65_536):
            room = self._limit - len(self.data)
            self.data += chunk[:room]
            self.truncated |= len(chunk) > room
            try:
                self._watch(chunk)
            except Exception as error:
                # A curious onlooker must not stop the reading, or the program blocks.
                _log.error("watching output failed: %s", type(error).__name__)
                self._watch = lambda _chunk: None


@contextlib.contextmanager
def _handed_over(descriptors: Sequence[int]) -> Iterator[Callable[[], None]]:
    """Yield a function that closes our copies of some files, now or at the end."""
    left = list(descriptors)

    def let_go() -> None:
        """Close them once."""
        while left:
            with contextlib.suppress(OSError):
                os.close(left.pop())

    try:
        yield let_go
    finally:
        let_go()


class ProcessSupervisor:
    """Starts, watches and stops the processes of task attempts."""

    def __init__(
        self,
        store: StateStore,
        *,
        term_seconds: float = 2.0,
        kill_seconds: float = 2.0,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        """Create a supervisor.

        :param store: The open state store.
        :param term_seconds: Time allowed after SIGTERM.
        :param kill_seconds: Time allowed to verify the end after SIGKILL.
        :param clock: Returns the current aware time; replaced in tests.
        """
        self._store = store
        self._term = term_seconds
        self._kill = kill_seconds
        self._clock = clock

    async def run(
        self,
        template: CommandTemplate,
        workspace: str,
        context: ExecutionContext,
        cancellation: CancellationToken,
        environment: Mapping[str, str] | None = None,
        on_output: Callable[[bytes], None] = lambda _chunk: None,
        pass_fds: Sequence[int] = (),
    ) -> ProcessOutcome:
        """Run one authorised command to its end.

        Authorise ``template.operation(workspace)`` immediately before calling
        this.

        :param template: The approved command.
        :param workspace: An authorised, absolute working directory.
        :param context: The execution that owns the process.
        :param cancellation: Stops the command when set.
        :param environment: Extra variables, which are never stored or logged.
            Nothing is inherited from Voi's own environment.
        :param on_output: Shown each piece of standard output as it comes, also what
            is beyond the limit and not kept. It must not wait for anything.
        :param pass_fds: Further open files for the program. This call takes them over
            and closes Voi's copies, whatever happens.
        :returns: What happened, including whether the end is verified.
        :raises CommandError: If nothing was started.
        :raises asyncio.CancelledError: After the process has been stopped, if
            the caller is cancelled.
        """
        with _handed_over(pass_fds) as let_go:
            return await self._start(
                template,
                workspace,
                context,
                cancellation,
                environment,
                on_output,
                pass_fds,
                let_go,
            )

    async def _start(
        self,
        template: CommandTemplate,
        workspace: str,
        context: ExecutionContext,
        cancellation: CancellationToken,
        environment: Mapping[str, str] | None,
        on_output: Callable[[bytes], None],
        pass_fds: Sequence[int],
        let_go: Callable[[], None],
    ) -> ProcessOutcome:
        """Check, start and supervise. See ``run``."""
        _check_executable(template.executable)
        _check_workspace(workspace)
        if cancellation.is_cancelled:
            raise CommandError("the execution is being stopped")
        out = _Output(template.max_output_bytes, on_output)
        err = _Output(template.max_output_bytes)
        # A program may fill its home with gigabytes of caches. Deleting them must not
        # stop everything else in Voi meanwhile, so it happens in a thread.
        folder = tempfile.TemporaryDirectory(prefix="voi-run-")
        home = folder.name
        try:
            try:
                await out.open()
                await err.open()
                try:
                    process = await asyncio.create_subprocess_exec(
                        template.executable,
                        *template.arguments,
                        cwd=workspace,
                        env={
                            "PATH": _SEARCH_PATH,
                            "HOME": home,
                            "TMPDIR": home,
                            "LANG": "en_US.UTF-8",
                            **(environment or {}),
                        },
                        stdin=asyncio.subprocess.DEVNULL,
                        stdout=out.write_end,
                        stderr=err.write_end,
                        start_new_session=True,
                        pass_fds=tuple(pass_fds),
                    )
                    let_go()
                except OSError:
                    raise CommandError("the command could not be started") from None
                out.close_write_end()
                err.close_write_end()
                return await self._supervise(
                    process, (out, err), template, context, cancellation
                )
            finally:
                out.close()
                err.close()
        finally:
            await asyncio.to_thread(folder.cleanup)

    async def _supervise(
        self,
        process: asyncio.subprocess.Process,
        outputs: tuple[_Output, _Output],
        template: CommandTemplate,
        context: ExecutionContext,
        cancellation: CancellationToken,
    ) -> ProcessOutcome:
        """Record, watch and finally verify a started process.

        :param process: The process, which leads its own group.
        :param outputs: Its standard output and standard error.
        :param template: Its command.
        :param context: The execution that owns it.
        :param cancellation: Stops it when set.
        :returns: What happened.
        """
        # At once, before anything else: a command can be over in a blink, and macOS
        # only knows the start time of a process that has not been cleared away yet.
        identity = process_start(process.pid)
        out, err = outputs
        streams = [asyncio.ensure_future(output.drain()) for output in outputs]
        ended = asyncio.ensure_future(process.wait())
        asked = asyncio.ensure_future(cancellation.wait())
        record: ManagedProcess | None = None
        stopped = True
        verified = False
        try:
            record = await self._record(process.pid, identity, context)
            await asyncio.wait(
                {ended, asked},
                timeout=template.timeout_seconds,
                return_when=asyncio.FIRST_COMPLETED,
            )
            stopped = not ended.done()
        finally:
            asked.cancel()
            # Also after a normal exit: children may have been left behind.

            async def finish() -> bool:
                """Stop the group and file the paperwork as one shielded job."""
                done = await self._finish(process.pid, identity, ended, streams)
                if done and record is not None:
                    await self._mark_ended(record)
                return done

            stop = asyncio.ensure_future(finish())
            interrupted = False
            while not stop.done():
                try:
                    await asyncio.shield(stop)
                except asyncio.CancelledError:
                    interrupted = True
            verified = stop.result()
            if interrupted:
                raise asyncio.CancelledError
        return ProcessOutcome(
            exit_code=process.returncode,
            stdout=bytes(out.data),
            stderr=bytes(err.data),
            truncated=out.truncated or err.truncated,
            stopped=stopped,
            timed_out=stopped and not cancellation.is_cancelled,
            verified=verified,
        )

    async def _finish(
        self,
        group: int,
        identity: str | None,
        ended: asyncio.Future[int],
        streams: Sequence[asyncio.Future[None]],
    ) -> bool:
        """Stop a process group that this run started and verify the result.

        :param group: The group, which is also the leader's PID.
        :param identity: The leader's start identity, if it was recorded.
        :param ended: Completes when the leader has been reaped.
        :param streams: The output readers.
        :returns: Whether the group is empty and its output is closed.
        """
        current = process_start(group)
        if ended.done() and current is not None and current != identity:
            # The PID belongs to someone else now, so the old group is gone.
            empty = True
        else:
            empty = await self._stop_group(group, ended)
        await asyncio.wait(streams, timeout=self._kill)
        closed = all(stream.done() for stream in streams)
        for stream in streams:
            stream.cancel()
        if empty:
            # The kernel can empty the group a moment before asyncio hears that the
            # leader exited. Give the news time to arrive.
            await asyncio.wait({ended}, timeout=self._kill)
        return empty and closed and ended.done()

    async def _stop_group(
        self, group: int, ended: asyncio.Future[int] | None = None
    ) -> bool:
        """Send SIGTERM, then SIGKILL, until a group is empty.

        The caller must know that the group belongs to Voi.

        :param group: A process group ID.
        :param ended: The leader's exit, when this process must reap it.
        :returns: Whether the group is empty.
        """
        for number, limit in (
            (signal.SIGTERM, self._term),
            (signal.SIGKILL, self._kill),
        ):
            if _group_is_empty(group):
                return True
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(group, number)
            deadline = asyncio.get_running_loop().time() + limit
            while asyncio.get_running_loop().time() < deadline:
                # The kernel offers no event for "this group became empty".
                await asyncio.sleep(0.01)
                if (ended is None or ended.done()) and _group_is_empty(group):
                    return True
        return _group_is_empty(group)

    async def stop_attempt(self, attempt_id: UUID) -> bool:
        """Stop what an attempt left running, including from an earlier Voi.

        :param attempt_id: The attempt.
        :returns: ``True`` only if none of its recorded processes can be alive.
        """
        verified = True
        for record in await self._unended(attempt_id):
            if await self._stop_recorded(record):
                await self._mark_ended(record)
            else:
                verified = False
        return verified

    async def _stop_recorded(self, record: ManagedProcess) -> bool:
        """Stop one recorded process if it is certain which process it is.

        :param record: The stored record.
        :returns: Whether it has verifiably ended.
        """
        start = process_start(record.pid)
        known = record.start_identity != _UNKNOWN
        if known and start == record.start_identity:
            return await self._stop_group(record.pid)
        if known and start is not None:
            # The PID was reused, which needs the old group to be gone too.
            return True
        # The leader is gone, or it was never known which process it was, so a live
        # one with that number may or may not be ours. Either way nothing is
        # signalled, and it counts as ended only if its group is empty.
        return _group_is_empty(record.pid)

    async def _record(
        self, pid: int, identity: str | None, context: ExecutionContext
    ) -> ManagedProcess:
        """Store a new process's identity.

        :param pid: The process.
        :param identity: Its start, or ``None`` if it was over too fast to tell.
        :param context: The execution that owns it.
        :returns: The stored record.
        """
        record = ManagedProcess(
            id=uuid4(),
            attempt_id=context.attempt_id,
            pid=pid,
            start_identity=identity or _UNKNOWN,
            started_at=self._clock(),
        )
        async with self._store.transaction("supervisor", uuid4()) as tx:
            await tx.connection.execute(
                "INSERT INTO managed_processes (id, attempt_id, ended, record_json)"
                " VALUES (?, ?, 0, ?)",
                (str(record.id), str(record.attempt_id), record.model_dump_json()),
            )
        return record

    async def _mark_ended(self, record: ManagedProcess) -> None:
        """Record that a process has verifiably ended."""
        async with self._store.transaction("supervisor", uuid4()) as tx:
            await tx.connection.execute(
                "UPDATE managed_processes SET ended = 1 WHERE id = ?",
                (str(record.id),),
            )

    async def _unended(self, attempt_id: UUID) -> list[ManagedProcess]:
        """Return an attempt's processes that are not known to have ended."""
        async with self._store.connection.execute(
            "SELECT record_json FROM managed_processes"
            " WHERE attempt_id = ? AND ended = 0",
            (str(attempt_id),),
        ) as cursor:
            return [
                ManagedProcess.model_validate_json(str(row[0])) async for row in cursor
            ]
