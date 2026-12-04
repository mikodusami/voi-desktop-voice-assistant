"""The single writer of authoritative task state.

Every change goes through :meth:`StateStore.transaction` or
:meth:`StateStore.execute`. One transaction commits the new state, its event
and the command's duplicate record together, or none of them (P11). Writers
take turns behind one lock, which must not be held across network calls or
other long work.

Reads use a second, read-only connection, so a status query sees committed
state only and is never blocked by a writer (R05.3).

Each table keeps the full record as JSON, plus the columns that SQL needs for
constraints and lookups. The record is the source; the columns are written from
it in the same statement.

:requirements: R05, R06, R11, R16; properties P02, P03, P04 and P11.
"""

import asyncio
import json
from collections.abc import AsyncIterator, Awaitable, Callable, Collection, Sequence
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from enum import Enum
from pathlib import Path
from typing import Any, Final, Self
from uuid import UUID, uuid4

import aiosqlite
from pydantic import JsonValue

from voi.core import models, transitions
from voi.memory import database

__all__ = [
    "CommandConflictError",
    "CommandOutcome",
    "ConcurrentUpdateError",
    "RecordNotFoundError",
    "ResultOutcome",
    "StateStore",
    "Transaction",
]

_STATUS_EVENTS: Final[dict[models.TaskStatus, models.EventType]] = {
    models.TaskStatus.QUEUED: models.EventType.TASK_QUEUED,
    models.TaskStatus.RUNNING: models.EventType.TASK_RUNNING,
    models.TaskStatus.BLOCKED: models.EventType.TASK_BLOCKED,
    models.TaskStatus.CANCELLING: models.EventType.TASK_CANCELLING,
    models.TaskStatus.CANCELLED: models.EventType.TASK_CANCELLED,
    models.TaskStatus.COMPLETED: models.EventType.TASK_COMPLETED,
    models.TaskStatus.FAILED: models.EventType.TASK_FAILED,
    models.TaskStatus.INTERRUPTED: models.EventType.TASK_INTERRUPTED,
}

_MANAGED_FIELDS: Final[frozenset[str]] = frozenset(
    {"id", "created_at", "updated_at", "state_version"}
)
"""Task fields that only the store may set."""


class RecordNotFoundError(Exception):
    """No record has the given identity."""


class ConcurrentUpdateError(Exception):
    """The record changed after the caller read it. Read it again and retry."""


class CommandConflictError(Exception):
    """A known command ID arrived with a different request (P04)."""


class ResultOutcome(Enum):
    """What happened to a reported execution result."""

    ACCEPTED = "accepted"
    """The result became the task's outcome."""

    DISCARDED = "discarded"
    """Kept as history; the attempt, revision or task state was not current."""

    DUPLICATE = "duplicate"
    """The attempt had already finished, so nothing changed."""


class CommandOutcome:
    """The response to a command.

    :ivar response: The handler's response.
    :ivar replayed: Whether it was recorded by an earlier delivery.
    """

    def __init__(self, response: dict[str, JsonValue], *, replayed: bool) -> None:
        """Store the response and whether it was replayed."""
        self.response = response
        self.replayed = replayed


def _utc_now() -> datetime:
    """Return the current UTC time."""
    return datetime.now(UTC)


def _timestamp(value: datetime) -> str:
    """Return a fixed-width UTC timestamp whose text order is time order."""
    return value.astimezone(UTC).isoformat(timespec="microseconds")


async def _run_to_completion[T](awaitable: Awaitable[T]) -> T:
    """Await ``awaitable`` fully even if the caller is cancelled meanwhile.

    COMMIT and ROLLBACK must not be abandoned halfway: the next writer would
    inherit an open transaction, or a committed change would look failed.

    :param awaitable: The operation to finish.
    :returns: Its result.
    :raises asyncio.CancelledError: After the operation ends, if the caller was
        cancelled while waiting.
    """
    future = asyncio.ensure_future(awaitable)
    cancelled = False
    while not future.done():
        try:
            await asyncio.shield(future)
        except asyncio.CancelledError:
            if future.cancelled():
                raise
            cancelled = True
        except Exception:
            break
    result = future.result()
    if cancelled:
        raise asyncio.CancelledError
    return result


class _Reader:
    """Queries shared by the store and an open transaction."""

    def __init__(self, connection: aiosqlite.Connection) -> None:
        """Read through ``connection``."""
        self._connection = connection

    @property
    def connection(self) -> aiosqlite.Connection:
        """The connection, for stores of other records in the same database.

        In a transaction it can write; otherwise it is read-only.
        """
        return self._connection

    async def _records(self, sql: str, parameters: Sequence[Any]) -> list[str]:
        """Return the first column of every row.

        :param sql: A fixed query whose first column is ``record_json``.
        :param parameters: Values bound to its placeholders.
        :returns: The JSON records.
        """
        async with self._connection.execute(sql, parameters) as cursor:
            return [str(row[0]) async for row in cursor]

    async def get_task(self, task_id: UUID) -> models.Task:
        """Return one task.

        :param task_id: The task's identity.
        :returns: The stored task.
        :raises RecordNotFoundError: If it does not exist.
        """
        rows = await self._records(
            "SELECT record_json FROM tasks WHERE id = ?", (str(task_id),)
        )
        if not rows:
            raise RecordNotFoundError(f"task {task_id}")
        return models.Task.model_validate_json(rows[0])

    async def list_tasks(
        self,
        statuses: Collection[models.TaskStatus] = tuple(models.TaskStatus),
        limit: int = 100,
    ) -> tuple[models.Task, ...]:
        """Return tasks with one of ``statuses``, newest first.

        :param statuses: Statuses to include.
        :param limit: Maximum number of tasks.
        :returns: The stored tasks.
        """
        if set(statuses) == set(models.TaskStatus):
            rows = await self._records(
                "SELECT record_json FROM tasks ORDER BY created_at DESC, id LIMIT ?",
                (limit,),
            )
        else:
            rows = await self._records(
                "SELECT record_json FROM tasks"
                " WHERE status IN (SELECT value FROM json_each(?))"
                " ORDER BY created_at DESC, id LIMIT ?",
                (json.dumps([status.value for status in statuses]), limit),
            )
        return tuple(models.Task.model_validate_json(row) for row in rows)

    async def list_queue(self) -> tuple[models.Task, ...]:
        """Return every queued task in submission order, ignoring priority.

        :returns: The stored tasks.
        """
        rows = await self._records(
            "SELECT record_json FROM tasks WHERE status = 'queued'"
            " ORDER BY created_at, rowid",
            (),
        )
        return tuple(models.Task.model_validate_json(row) for row in rows)

    async def list_live(self) -> tuple[models.Task, ...]:
        """Return every task whose execution may be alive, oldest first.

        :returns: The stored tasks that hold an active attempt.
        """
        rows = await self._records(
            "SELECT record_json FROM tasks WHERE active_attempt_id IS NOT NULL"
            " ORDER BY created_at, rowid",
            (),
        )
        return tuple(models.Task.model_validate_json(row) for row in rows)

    async def list_unfinished(self) -> tuple[models.Task, ...]:
        """Return every queued, live or interrupted task, oldest first.

        :returns: The stored tasks. Failed, completed and cancelled tasks are
            excluded.
        """
        rows = await self._records(
            "SELECT record_json FROM tasks"
            " WHERE status NOT IN ('failed', 'completed', 'cancelled')"
            " ORDER BY created_at, rowid",
            (),
        )
        return tuple(models.Task.model_validate_json(row) for row in rows)

    async def get_attempt(self, attempt_id: UUID) -> models.ExecutionAttempt:
        """Return one execution attempt.

        :param attempt_id: The attempt's identity.
        :returns: The stored attempt.
        :raises RecordNotFoundError: If it does not exist.
        """
        rows = await self._records(
            "SELECT record_json FROM execution_attempts WHERE id = ?",
            (str(attempt_id),),
        )
        if not rows:
            raise RecordNotFoundError(f"attempt {attempt_id}")
        return models.ExecutionAttempt.model_validate_json(rows[0])

    async def list_attempts(self, task_id: UUID) -> tuple[models.ExecutionAttempt, ...]:
        """Return a task's attempts, oldest first.

        :param task_id: The task's identity.
        :returns: The stored attempts.
        """
        rows = await self._records(
            "SELECT record_json FROM execution_attempts"
            " WHERE task_id = ? ORDER BY attempt_number",
            (str(task_id),),
        )
        return tuple(models.ExecutionAttempt.model_validate_json(row) for row in rows)

    async def list_artifacts(self, task_id: UUID) -> tuple[models.Artifact, ...]:
        """Return a task's artifacts, oldest first, from every attempt.

        :param task_id: The task's identity.
        :returns: The stored artifacts.
        """
        rows = await self._records(
            "SELECT record_json FROM artifacts WHERE task_id = ?"
            " ORDER BY created_at, id",
            (str(task_id),),
        )
        return tuple(models.Artifact.model_validate_json(row) for row in rows)

    async def last_sequence(self) -> int:
        """Return the newest event's number, or 0 if nothing has ever happened."""
        async with self.connection.execute(
            "SELECT COALESCE(MAX(sequence), 0) FROM events"
        ) as cursor:
            row = await cursor.fetchone()
        return int(row[0]) if row is not None else 0

    async def events_after(
        self, sequence: int, limit: int = 100
    ) -> tuple[models.Event, ...]:
        """Return committed events that follow ``sequence``, in order.

        :param sequence: The last sequence already seen; 0 for the beginning.
        :param limit: Maximum number of events.
        :returns: The events.
        """
        rows = await self._records(
            "SELECT json_set(record_json, '$.sequence', sequence) FROM events"
            " WHERE sequence > ? ORDER BY sequence LIMIT ?",
            (sequence, limit),
        )
        return tuple(models.Event.model_validate_json(row) for row in rows)


class Transaction(_Reader):
    """An open write transaction. Use it only inside its ``async with`` block.

    Every change appends its own event, so state and history cannot disagree.
    """

    def __init__(
        self,
        connection: aiosqlite.Connection,
        clock: Callable[[], datetime],
        source: str,
        correlation_id: UUID,
    ) -> None:
        """Prepare a transaction attributed to ``source`` and ``correlation_id``."""
        super().__init__(connection)
        self._clock = clock
        self._source = source
        self._correlation_id = correlation_id

    async def add_task(self, task: models.Task) -> models.Task:
        """Store a new task.

        :param task: A queued task at revision 1 and state version 1.
        :returns: ``task``.
        :raises IllegalTransitionError: If ``task`` is not in its initial state.
        """
        if (task.status, task.revision, task.state_version) != (
            models.TaskStatus.QUEUED,
            1,
            1,
        ) or task.redirect_pending:
            raise transitions.IllegalTransitionError(
                "a new task must be in its initial state"
            )
        await self._connection.execute(
            "INSERT INTO tasks (id, status, revision, state_version,"
            " active_attempt_id, created_at, record_json)"
            " VALUES (?, ?, ?, ?, NULL, ?, ?)",
            (
                str(task.id),
                task.status.value,
                task.revision,
                task.state_version,
                _timestamp(task.created_at),
                task.model_dump_json(),
            ),
        )
        await self._append(models.EventType.TASK_CREATED, task)
        return task

    async def update_task(self, task: models.Task, **changes: Any) -> models.Task:
        """Apply ``changes`` to a stored task.

        :param task: The task as the caller last read it.
        :param changes: New field values. The store sets ``state_version`` and
            ``updated_at`` itself.
        :returns: The stored successor.
        :raises ConcurrentUpdateError: If the task changed since it was read.
        :raises RecordNotFoundError: If the task does not exist.
        :raises IllegalTransitionError: If the change breaks a lifecycle rule,
            sets a store-managed field, starts an attempt (use
            :meth:`start_attempt`), or releases an attempt that has not
            verifiably ended.
        :raises pydantic.ValidationError: If the result is not a valid task.
        """
        return await self._update_task(task, changes, starting=False)

    async def start_attempt(
        self, task: models.Task, attempt: models.ExecutionAttempt
    ) -> models.Task:
        """Store a new attempt and move its queued task to ``RUNNING``.

        :param task: The task as the caller last read it.
        :param attempt: A running attempt for the task's current revision,
            numbered one above the previous attempt.
        :returns: The running task.
        :raises IllegalTransitionError: If the attempt does not match the task,
            or the task is not queued.
        :raises ConcurrentUpdateError: If the task changed since it was read.
        """
        await self._require_current(task)
        async with self._connection.execute(
            "SELECT COALESCE(MAX(attempt_number), 0) FROM execution_attempts"
            " WHERE task_id = ?",
            (str(task.id),),
        ) as cursor:
            row = await cursor.fetchone()
        previous = int(row[0]) if row is not None else 0
        if (
            attempt.task_id,
            attempt.task_revision,
            attempt.attempt_number,
            attempt.status,
        ) != (task.id, task.revision, previous + 1, models.AttemptStatus.RUNNING):
            raise transitions.IllegalTransitionError("attempt does not match the task")
        if task.status is not models.TaskStatus.QUEUED:
            raise transitions.IllegalTransitionError("only a queued task can start")
        await self._connection.execute(
            "INSERT INTO execution_attempts (id, task_id, task_revision,"
            " attempt_number, status, record_json) VALUES (?, ?, ?, ?, ?, ?)",
            (
                str(attempt.id),
                str(attempt.task_id),
                attempt.task_revision,
                attempt.attempt_number,
                attempt.status.value,
                attempt.model_dump_json(),
            ),
        )
        changes = {"status": models.TaskStatus.RUNNING, "active_attempt_id": attempt.id}
        return await self._update_task(task, changes, starting=True)

    async def finish_attempt(
        self, attempt_id: UUID, status: models.AttemptStatus
    ) -> models.ExecutionAttempt:
        """Record that an attempt has verifiably ended without a result.

        Call this only once the process supervisor has confirmed that the
        execution stopped. The task is not changed.

        :param attempt_id: The attempt that ended.
        :param status: ``FAILED``, ``CANCELLED`` or ``INTERRUPTED``.
        :returns: The finished attempt.
        :raises IllegalTransitionError: If it had already finished, or
            ``status`` is ``RUNNING`` or ``SUCCEEDED``.
        :raises RecordNotFoundError: If the attempt does not exist.
        """
        if status in {models.AttemptStatus.RUNNING, models.AttemptStatus.SUCCEEDED}:
            raise transitions.IllegalTransitionError(
                f"an attempt cannot finish as {status}"
            )
        attempt = await self.get_attempt(attempt_id)
        if attempt.status is not models.AttemptStatus.RUNNING:
            raise transitions.IllegalTransitionError("the attempt has already finished")
        finished = await self._save_finished(
            attempt.evolve(status=status, finished_at=self._clock())
        )
        await self._append(
            models.EventType.ATTEMPT_FINISHED,
            await self.get_task(attempt.task_id),
            finished,
        )
        return finished

    async def record_result(self, result: models.ExecutionResult) -> ResultOutcome:
        """Record what an ended attempt reported, and apply it if still current.

        The result and its artifacts are always kept with the attempt. They
        become the task's outcome only when the attempt is the active one, its
        revision is current, no redirect is pending and the task is running, or
        blocked and the result is a failure. A superseded or cancelling task is
        never completed by a late result (P03).

        :param result: The reported result. The execution must have ended.
        :returns: Whether it was accepted, discarded or a duplicate.
        :raises RecordNotFoundError: If the attempt does not exist.
        :raises IllegalTransitionError: If the result names another task or
            revision than its attempt.
        """
        attempt = await self.get_attempt(result.attempt_id)
        if (attempt.task_id, attempt.task_revision) != (
            result.task_id,
            result.revision,
        ):
            raise transitions.IllegalTransitionError(
                "result does not match its attempt"
            )
        if attempt.status is not models.AttemptStatus.RUNNING:
            return ResultOutcome.DUPLICATE

        finished = await self._save_finished(
            attempt.evolve(
                status=(
                    models.AttemptStatus.SUCCEEDED
                    if result.success
                    else models.AttemptStatus.FAILED
                ),
                finished_at=result.finished_at,
                result=result,
            )
        )
        await self._connection.executemany(
            "INSERT INTO artifacts (id, task_id, attempt_id, created_at,"
            " record_json) VALUES (?, ?, ?, ?, ?)",
            [
                (
                    str(artifact.id),
                    str(artifact.task_id),
                    str(artifact.attempt_id),
                    _timestamp(artifact.created_at),
                    artifact.model_dump_json(),
                )
                for artifact in result.artifacts
            ],
        )

        task = await self.get_task(result.task_id)
        applies = task.status is models.TaskStatus.RUNNING or (
            task.status is models.TaskStatus.BLOCKED and not result.success
        )
        if (
            not applies
            or task.redirect_pending
            or task.active_attempt_id != attempt.id
            or task.revision != result.revision
        ):
            await self._append(models.EventType.RESULT_DISCARDED, task, finished)
            return ResultOutcome.DISCARDED

        await self._append(models.EventType.ATTEMPT_FINISHED, task, finished)
        changes: dict[str, Any] = {
            "status": models.TaskStatus.COMPLETED
            if result.success
            else models.TaskStatus.FAILED,
            "active_attempt_id": None,
        }
        if result.success:
            changes["completed_at"] = self._clock()
        await self._update_task(task, changes, starting=False)
        return ResultOutcome.ACCEPTED

    async def _require_current(self, task: models.Task) -> models.Task:
        """Return the stored task if it equals the caller's copy.

        :param task: The task as the caller last read it.
        :returns: The stored task.
        :raises ConcurrentUpdateError: If the task changed since it was read.
        :raises RecordNotFoundError: If the task does not exist.
        """
        stored = await self.get_task(task.id)
        if stored != task:
            raise ConcurrentUpdateError(f"task {task.id} changed since it was read")
        return stored

    async def _update_task(
        self, task: models.Task, changes: dict[str, Any], *, starting: bool
    ) -> models.Task:
        """Validate and store a change, then append its event.

        :param task: The task as the caller last read it.
        :param changes: New field values.
        :param starting: Whether :meth:`start_attempt` is the caller.
        :returns: The stored successor.
        """
        if managed := _MANAGED_FIELDS & changes.keys():
            raise transitions.IllegalTransitionError(
                f"the store manages {sorted(managed)}"
            )
        stored = await self._require_current(task)
        updated = stored.evolve(
            **changes,
            state_version=stored.state_version + 1,
            updated_at=max(self._clock(), stored.updated_at),
        )
        transitions.check_update(stored, updated)
        if updated.status is models.TaskStatus.RUNNING and (
            stored.status is models.TaskStatus.QUEUED and not starting
        ):
            raise transitions.IllegalTransitionError(
                "use start_attempt to run a queued task"
            )
        if stored.active_attempt_id is not None and updated.active_attempt_id is None:
            attempt = await self.get_attempt(stored.active_attempt_id)
            if attempt.status is models.AttemptStatus.RUNNING:
                raise transitions.IllegalTransitionError(
                    "the active attempt has not ended"
                )

        await self._connection.execute(
            "UPDATE tasks SET status = ?, revision = ?, state_version = ?,"
            " active_attempt_id = ?, record_json = ? WHERE id = ?",
            (
                updated.status.value,
                updated.revision,
                updated.state_version,
                str(updated.active_attempt_id) if updated.active_attempt_id else None,
                updated.model_dump_json(),
                str(updated.id),
            ),
        )
        kind = (
            models.EventType.TASK_MODIFIED
            if updated.status is stored.status
            else _STATUS_EVENTS[updated.status]
        )
        await self._append(kind, updated, previous=stored.status)
        return updated

    async def _save_finished(
        self, attempt: models.ExecutionAttempt
    ) -> models.ExecutionAttempt:
        """Store an attempt that has just finished.

        :param attempt: The finished attempt.
        :returns: ``attempt``.
        """
        await self._connection.execute(
            "UPDATE execution_attempts SET status = ?, record_json = ? WHERE id = ?",
            (attempt.status.value, attempt.model_dump_json(), str(attempt.id)),
        )
        return attempt

    async def _append(
        self,
        kind: models.EventType,
        task: models.Task,
        attempt: models.ExecutionAttempt | None = None,
        *,
        previous: models.TaskStatus | None = None,
    ) -> None:
        """Append an event about ``task`` to the history.

        :param kind: The event type.
        :param task: The task after the change.
        :param attempt: The attempt concerned, if the event is about one.
        :param previous: The task's status before the change.
        """
        event = models.Event(
            id=uuid4(),
            sequence=1,  # Placeholder; events_after supplies the real sequence.
            type=kind,
            correlation_id=self._correlation_id,
            task_id=task.id,
            revision=attempt.task_revision if attempt else task.revision,
            attempt_id=attempt.id if attempt else task.active_attempt_id,
            source=self._source,
            payload=models.EventPayload(
                previous_status=previous,
                status=task.status,
                attempt_status=attempt.status if attempt else None,
            ),
            occurred_at=self._clock(),
        )
        await self._connection.execute(
            "INSERT INTO events (id, task_id, record_json) VALUES (?, ?, ?)",
            (str(event.id), str(event.task_id), event.model_dump_json()),
        )


class StateStore(_Reader):
    """Authoritative store of tasks, attempts, events and processed commands.

    Create it with :meth:`open` and release it with :meth:`close`.
    """

    def __init__(
        self,
        writer: aiosqlite.Connection,
        reader: aiosqlite.Connection,
        clock: Callable[[], datetime],
    ) -> None:
        """Wrap two open connections. Use :meth:`open` instead."""
        super().__init__(reader)
        self._writer = writer
        self._clock = clock
        self._write_lock = asyncio.Lock()
        self._on_commit: Callable[[], None] = lambda: None

    @classmethod
    async def open(
        cls, path: Path, *, clock: Callable[[], datetime] = _utc_now
    ) -> Self:
        """Open the database at ``path``, creating or migrating it as needed.

        :param path: Database file.
        :param clock: Returns the current aware time; replaced in tests.
        :returns: A ready store.
        :raises voi.memory.database.DatabaseError: If it cannot be used.
        """
        writer = await database.open_connection(path)
        try:
            await database.migrate(writer)
            reader = await database.open_connection(path, read_only=True)
        except BaseException:
            await writer.close()
            raise
        return cls(writer, reader, clock)

    async def close(self) -> None:
        """Wait for the current writer, then close both connections."""
        async with self._write_lock:
            await self._connection.close()
            await self._writer.close()

    def set_commit_listener(self, listener: Callable[[], None]) -> None:
        """Set the function called after each commit, such as an event bus wake-up.

        :param listener: Must return quickly and not raise.
        """
        self._on_commit = listener

    async def overwrite_deleted(self) -> None:
        """From now on, overwrite deleted content with zeros instead of leaving it."""
        async with self._write_lock:
            await self._writer.execute("PRAGMA secure_delete = ON")

    async def shrink_log(self) -> bool:
        """Empty SQLite's side file, which can still hold deleted content.

        Returns whether that worked. Another program that is reading can prevent it for
        now. Then SQLite does it later by itself.
        """
        async with (
            self._write_lock,
            self._writer.execute("PRAGMA wal_checkpoint(TRUNCATE)") as rows,
        ):
            row = await rows.fetchone()
        # The first number is 1 when a reader was in the way.
        return row is not None and row[0] == 0

    @asynccontextmanager
    async def transaction(
        self, source: str, correlation_id: UUID
    ) -> AsyncIterator[Transaction]:
        """Open a write transaction that commits only if the block succeeds.

        Any exception, including cancellation, rolls everything back. If
        cancellation arrives during COMMIT, the commit finishes first and the
        cancellation is raised afterwards.

        :param source: Component making the change, recorded in its events.
        :param correlation_id: Links the events to the originating request.
        :yields: The transaction.
        """
        committed = False

        async def noting_success(commit: Awaitable[object]) -> None:
            """Finish COMMIT and remember it, even if the caller was cancelled."""
            nonlocal committed
            await commit
            committed = True

        async with self._write_lock:
            try:
                await _run_to_completion(self._writer.execute("BEGIN IMMEDIATE"))
                yield Transaction(self._writer, self._clock, source, correlation_id)
                await _run_to_completion(noting_success(self._writer.execute("COMMIT")))
            finally:
                if self._writer.in_transaction:
                    await _run_to_completion(self._writer.rollback())
                elif committed:
                    self._on_commit()

    async def execute(
        self,
        command: models.Command,
        handler: Callable[[Transaction], Awaitable[dict[str, JsonValue]]],
    ) -> CommandOutcome:
        """Run ``handler`` at most once for a command and record its response.

        The handler's changes and the duplicate record commit together. If the
        handler raises, nothing is recorded and the command may be sent again.

        :param command: The command, whose ID is stable across redelivery.
        :param handler: Makes the changes and returns a JSON response. It must
            not perform external side effects.
        :returns: The new response, or the recorded one for a duplicate.
        :raises CommandConflictError: If the ID was used for another request.
        """
        request_hash = command.request_hash()
        async with self.transaction(
            command.source.value, command.correlation_id
        ) as transaction:
            async with self._writer.execute(
                "SELECT request_hash, response_json FROM processed_commands"
                " WHERE id = ?",
                (str(command.id),),
            ) as cursor:
                row = await cursor.fetchone()
            if row is not None:
                if row[0] != request_hash:
                    raise CommandConflictError(f"command {command.id} was reused")
                return CommandOutcome(json.loads(row[1]), replayed=True)
            response = await handler(transaction)
            await self._writer.execute(
                "INSERT INTO processed_commands"
                " (id, request_hash, response_json, processed_at)"
                " VALUES (?, ?, ?, ?)",
                (
                    str(command.id),
                    request_hash,
                    json.dumps(response),
                    _timestamp(self._clock()),
                ),
            )
        return CommandOutcome(response, replayed=False)
