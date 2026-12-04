"""Runs approved commands and stops them with evidence.

A command is a fixed template from local configuration: an absolute executable
and a complete argument list. No model text becomes an argument and no shell is
involved. Each command runs in its own session with a minimal environment,
bounded output and a time limit.

Stopping escalates from SIGTERM to SIGKILL for the whole process group and also
sweeps same-user processes that escaped the group (for example via ``setsid``)
using parent-tree ancestry, a per-run ``VOI_RUN_ID`` marker and working
directories inside the run's exclusive temporary folders. Every escaped PID's
start time is re-checked immediately before signalling so a recycled PID is
never touched. A process that Voi no longer holds a handle for is signalled
only if its PID *and* start time match the record (or its recorded run marker).

.. warning::

   Without kernel cgroups on macOS, a hostile process that simultaneously
   double-forks, calls ``setsid``, clears its environment, ``chdir``s out of
   its temporary folders and closes all pipes before Voi sweeps cannot be
   identified by an unprivileged parent. If it keeps an output pipe open, the
   stop is still reported as unverified.

Requirements: R06, R07.2, R13, R16; properties P02 and P06.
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

from voi.core import models
from voi.memory import state_store
from voi.orchestration import executor
from voi.runtime import process_identity, quota
from voi.security import models as security_models

__all__ = [
    "VOI_RUN_ID",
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
VOI_RUN_ID: Final[str] = "VOI_RUN_ID"
"""Harmless per-run tag injected into supervised commands to catch escapes."""

_log = logging.getLogger(__name__)


class CommandError(Exception):
    """A command could not be started safely."""


class CommandTemplate(models.Record):
    """One approved command, taken from local configuration.

    :ivar name: The tool name that a grant must allow.
    :ivar executable: Absolute path of the program.
    :ivar arguments: The complete, fixed argument list.
    :ivar risk: Running project code is at least ``REVERSIBLE``.
    """

    name: models.Title
    executable: security_models.AbsolutePath
    arguments: Annotated[tuple[str, ...], Field(max_length=100)] = ()
    risk: security_models.RiskLevel = security_models.RiskLevel.REVERSIBLE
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

    def operation(self, workspace: str) -> security_models.Operation:
        """Describe running this command, for the permission engine.

        :param workspace: The absolute working directory.
        :returns: The operation to authorise.
        """
        return security_models.Operation(
            tool=self.name,
            risk=self.risk,
            summary=f"run {self.name}",
            reads=(workspace,),
            writes=(workspace,)
            if self.risk > security_models.RiskLevel.READ_ONLY
            else (),
            arguments=(self.executable, *self.arguments),
        )


class ManagedProcess(models.Record):
    """A process that Voi started, kept so a later run can recognise it."""

    id: UUID
    attempt_id: UUID
    pid: int = Field(gt=1)
    start_identity: str
    started_at: models.UtcDatetime
    run_id: str | None = None
    private_roots: tuple[str, ...] = ()


class ProcessOutcome(models.Record):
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
    quota_exceeded: bool = False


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


def _signal_verified(pid: int, expected_start: str, number: signal.Signals) -> None:
    """Signal ``pid`` only if its start time still matches ``expected_start``."""
    if process_identity.process_start(pid) != expected_start:
        return
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.kill(pid, number)


def _prepare_roots(
    folder: str, private_roots: Sequence[str]
) -> tuple[str, tuple[str, ...]]:
    """Resolve the temporary home and any extra exclusive private roots."""
    home = os.path.realpath(folder)
    roots = tuple(
        dict.fromkeys(
            (home, *(os.path.realpath(path) for path in private_roots if path))
        )
    )
    return home, roots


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
        store: state_store.StateStore,
        *,
        term_seconds: float = 2.0,
        kill_seconds: float = 2.0,
        clock: Callable[[], datetime] = _utc_now,
        max_disk_bytes: int = quota.DEFAULT_MAX_BYTES,
        max_disk_entries: int = quota.DEFAULT_MAX_ENTRIES,
        quota_poll_seconds: float = quota.DEFAULT_POLL_SECONDS,
    ) -> None:
        """Create a supervisor.

        ``max_disk_bytes`` and ``max_disk_entries`` cap real allocated disk
        space and total files inside each run's private temporary folders.
        """
        self._store = store
        self._term = term_seconds
        self._kill = kill_seconds
        self._clock = clock
        self._max_disk_bytes = max_disk_bytes
        self._max_disk_entries = max_disk_entries
        self._quota_poll_seconds = quota_poll_seconds

    async def run(
        self,
        template: CommandTemplate,
        workspace: str,
        context: security_models.ExecutionContext,
        cancellation: executor.CancellationToken,
        environment: Mapping[str, str] | None = None,
        on_output: Callable[[bytes], None] = lambda _chunk: None,
        pass_fds: Sequence[int] = (),
        private_roots: Sequence[str] = (),
        stdin: int | None = None,
    ) -> ProcessOutcome:
        """Run one authorised command to its end.

        Authorise ``template.operation(workspace)`` immediately before calling
        this. ``private_roots`` lists any extra exclusive temporary folders
        (such as a job's sandbox room) that only this run may use, never a
        user's real project folder.

        ``stdin`` is the reading end of a pipe that the program gets as its input,
        instead of nothing. Like ``pass_fds``, it is handed over: Voi's copy is closed
        once the program has it, also if the start fails. The caller keeps the writing
        end, and closing that ends the program's input. Stopping works as for any
        program; an open input keeps nothing alive.
        """
        handed = (*pass_fds, *(() if stdin is None else (stdin,)))
        with _handed_over(handed) as let_go:
            return await self._start(
                template,
                workspace,
                context,
                cancellation,
                environment,
                on_output,
                pass_fds,
                private_roots,
                let_go,
                stdin,
            )

    async def _start(
        self,
        template: CommandTemplate,
        workspace: str,
        context: security_models.ExecutionContext,
        cancellation: executor.CancellationToken,
        environment: Mapping[str, str] | None,
        on_output: Callable[[bytes], None],
        pass_fds: Sequence[int],
        private_roots: Sequence[str],
        let_go: Callable[[], None],
        stdin: int | None = None,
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
        home, roots = _prepare_roots(folder.name, private_roots)
        run_id = uuid4().hex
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
                            VOI_RUN_ID: run_id,
                        },
                        stdin=asyncio.subprocess.DEVNULL if stdin is None else stdin,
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
                    process, (out, err), template, context, cancellation, run_id, roots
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
        context: security_models.ExecutionContext,
        cancellation: executor.CancellationToken,
        run_id: str,
        private_roots: tuple[str, ...],
    ) -> ProcessOutcome:
        """Record, watch and finally verify a started process."""
        # At once, before anything else: a command can be over in a blink, and macOS
        # only knows the start time of a process that has not been cleared away yet.
        identity = process_identity.process_start(process.pid)
        out, err = outputs
        streams = [asyncio.ensure_future(output.drain()) for output in outputs]
        ended = asyncio.ensure_future(process.wait())
        asked = asyncio.ensure_future(cancellation.wait())
        quota_hit = asyncio.Event()
        quota_wait = asyncio.ensure_future(quota_hit.wait())
        record: ManagedProcess | None = None
        stopped = True
        verified = False
        try:
            record = await self._record(
                process.pid,
                identity,
                context,
                run_id=run_id,
                private_roots=private_roots,
            )
            async with quota.watch_quota(
                private_roots,
                lambda _reason: quota_hit.set(),
                max_bytes=self._max_disk_bytes,
                max_entries=self._max_disk_entries,
                poll_seconds=self._quota_poll_seconds,
            ):
                await asyncio.wait(
                    {ended, asked, quota_wait},
                    timeout=template.timeout_seconds,
                    return_when=asyncio.FIRST_COMPLETED,
                )
            stopped = not ended.done()
        finally:
            asked.cancel()
            quota_wait.cancel()
            # Also after a normal exit: children may have been left behind.

            async def finish() -> bool:
                """Stop the group and escaped children and file the paperwork."""
                done = await self._finish(
                    process.pid,
                    identity,
                    ended,
                    streams,
                    run_id=run_id,
                    private_roots=private_roots,
                )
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
        exceeded = quota_hit.is_set()
        return ProcessOutcome(
            exit_code=process.returncode,
            stdout=bytes(out.data),
            stderr=bytes(err.data),
            truncated=out.truncated or err.truncated,
            stopped=stopped,
            timed_out=stopped and not cancellation.is_cancelled and not exceeded,
            verified=verified,
            quota_exceeded=exceeded,
        )

    async def _finish(
        self,
        group: int,
        identity: str | None,
        ended: asyncio.Future[int],
        streams: Sequence[asyncio.Future[None]],
        *,
        run_id: str | None = None,
        private_roots: Sequence[str] = (),
    ) -> bool:
        """Stop a process group and any escaped children, then verify the result."""
        leader_start = (
            process_identity.parse_start(identity) if identity is not None else None
        )
        current = process_identity.process_start(group)
        reused = ended.done() and current is not None and current != identity
        if reused:
            # The leader's PID belongs to someone else now, so its old group is gone.
            empty = True
            escaped_clear = await self._stop_escaped(
                group, leader_start, run_id=run_id, private_roots=private_roots
            )
        else:
            empty, escaped_clear = await self._stop_group_and_escaped(
                group,
                ended,
                leader_start,
                run_id=run_id,
                private_roots=private_roots,
            )
        await asyncio.wait(streams, timeout=self._kill)
        closed = all(stream.done() for stream in streams)
        for stream in streams:
            stream.cancel()
        if empty:
            # The kernel can empty the group a moment before asyncio hears that the
            # leader exited. Give the news time to arrive.
            await asyncio.wait({ended}, timeout=self._kill)
        return empty and escaped_clear and closed and ended.done()

    async def _stop_group_and_escaped(
        self,
        group: int,
        ended: asyncio.Future[int] | None,
        leader_start: tuple[int, int] | None,
        *,
        run_id: str | None = None,
        private_roots: Sequence[str] = (),
    ) -> tuple[bool, bool]:
        """Escalate SIGTERM to SIGKILL across the process group and escaped children."""
        tracked: dict[int, str] = {}

        def sweep() -> None:
            """Add any newly spotted escaped processes before signalling."""
            if run_id is None and not private_roots and leader_start is None:
                return
            for pid, pid_start in process_identity.find_escaped(
                group,
                leader_start,
                run_id=run_id,
                private_roots=private_roots,
                known_pids=tracked,
            ):
                tracked.setdefault(pid, pid_start)

        def remaining_escaped() -> list[tuple[int, str]]:
            """Return tracked escaped PIDs whose original process is still alive."""
            alive: list[tuple[int, str]] = []
            for pid, pid_start in list(tracked.items()):
                if process_identity.process_start(pid) == pid_start:
                    alive.append((pid, pid_start))
                else:
                    tracked.pop(pid, None)
            return alive

        sweep()
        for number, limit in (
            (signal.SIGTERM, self._term),
            (signal.SIGKILL, self._kill),
        ):
            sweep()
            group_empty = _group_is_empty(group)
            escaped = remaining_escaped()
            if group_empty and not escaped:
                break
            if not group_empty:
                with contextlib.suppress(ProcessLookupError, PermissionError):
                    os.killpg(group, number)
            for pid, pid_start in escaped:
                _signal_verified(pid, pid_start, number)
            deadline = asyncio.get_running_loop().time() + limit
            while asyncio.get_running_loop().time() < deadline:
                # The kernel offers no event for "this group became empty".
                await asyncio.sleep(0.01)
                if (
                    (ended is None or ended.done())
                    and _group_is_empty(group)
                    and not remaining_escaped()
                ):
                    break
        sweep()
        return _group_is_empty(group), not remaining_escaped()

    async def _stop_escaped(
        self,
        leader_pid: int,
        leader_start: tuple[int, int] | None,
        *,
        run_id: str | None = None,
        private_roots: Sequence[str] = (),
    ) -> bool:
        """Stop escaped processes when the original leader or group is already gone."""
        if run_id is None and not private_roots:
            return True
        tracked: dict[int, str] = {}

        def sweep() -> list[tuple[int, str]]:
            for pid, pid_start in process_identity.find_escaped(
                leader_pid,
                leader_start,
                run_id=run_id,
                private_roots=private_roots,
                known_pids=tracked,
            ):
                tracked.setdefault(pid, pid_start)
            alive: list[tuple[int, str]] = []
            for pid, pid_start in list(tracked.items()):
                if process_identity.process_start(pid) == pid_start:
                    alive.append((pid, pid_start))
                else:
                    tracked.pop(pid, None)
            return alive

        for number, limit in (
            (signal.SIGTERM, self._term),
            (signal.SIGKILL, self._kill),
        ):
            escaped = sweep()
            if not escaped:
                return True
            for pid, pid_start in escaped:
                _signal_verified(pid, pid_start, number)
            deadline = asyncio.get_running_loop().time() + limit
            while asyncio.get_running_loop().time() < deadline:
                await asyncio.sleep(0.01)
                if not sweep():
                    return True
        return not sweep()

    async def _stop_group(
        self, group: int, ended: asyncio.Future[int] | None = None
    ) -> bool:
        """Send SIGTERM, then SIGKILL, until a group is empty."""
        empty, _ = await self._stop_group_and_escaped(group, ended, None)
        return empty

    async def stop_attempt(self, attempt_id: UUID) -> bool:
        """Stop what an attempt left running, including from an earlier Voi."""
        verified = True
        for record in await self._unended(attempt_id):
            if await self._stop_recorded(record):
                await self._mark_ended(record)
            else:
                verified = False
        return verified

    async def _stop_recorded(self, record: ManagedProcess) -> bool:
        """Stop one recorded process and any escaped children if identity is known."""
        start = process_identity.process_start(record.pid)
        known = record.start_identity != _UNKNOWN
        leader_start = process_identity.parse_start(record.start_identity)
        if known and start == record.start_identity:
            empty, escaped_clear = await self._stop_group_and_escaped(
                record.pid,
                None,
                leader_start,
                run_id=record.run_id,
                private_roots=record.private_roots,
            )
            return empty and escaped_clear
        if known and start is not None:
            # The leader's PID was reused, so its old group is gone; still sweep any
            # escaped children that carry this run's marker or private folders.
            return await self._stop_escaped(
                record.pid,
                leader_start,
                run_id=record.run_id,
                private_roots=record.private_roots,
            )
        if known and (record.run_id is not None or record.private_roots):
            escaped_clear = await self._stop_escaped(
                record.pid,
                leader_start,
                run_id=record.run_id,
                private_roots=record.private_roots,
            )
            return _group_is_empty(record.pid) and escaped_clear
        # The leader is gone without a run marker, or it was never known which process
        # it was, so a live one with that number may or may not be ours. Either way
        # nothing is signalled, and it counts as ended only if its group is empty.
        return _group_is_empty(record.pid)

    async def _record(
        self,
        pid: int,
        identity: str | None,
        context: security_models.ExecutionContext,
        *,
        run_id: str | None = None,
        private_roots: tuple[str, ...] = (),
    ) -> ManagedProcess:
        """Store a new process's identity."""
        record = ManagedProcess(
            id=uuid4(),
            attempt_id=context.attempt_id,
            pid=pid,
            start_identity=identity or _UNKNOWN,
            started_at=self._clock(),
            run_id=run_id,
            private_roots=private_roots,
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
