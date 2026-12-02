"""Tests for :mod:`voi.memory.state_store` against real SQLite files.

:requirements: R05, R06, R11, R16; properties P02, P03, P04 and P11.
"""

import asyncio
import contextlib
import sqlite3
import subprocess
import sys
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import JsonValue
from store_builders import (
    CORRELATION,
    NOW,
    make_attempt,
    make_result,
    make_task,
    start,
)

from voi.core.models import (
    Artifact,
    AttemptStatus,
    Command,
    CommandSource,
    CreateTask,
    EventType,
    Task,
    TaskStatus,
)
from voi.core.transitions import IllegalTransitionError
from voi.memory.database import DatabaseError
from voi.memory.state_store import (
    CommandConflictError,
    ConcurrentUpdateError,
    RecordNotFoundError,
    ResultOutcome,
    StateStore,
    Transaction,
    _run_to_completion,
)


async def _event_types(store: StateStore) -> list[EventType]:
    """Return the type of every committed event, in order."""
    return [event.type for event in await store.events_after(0)]


async def _update(store: StateStore, task: Task, **changes: Any) -> Task:
    """Apply one change in its own transaction."""
    async with store.transaction("test", CORRELATION) as tx:
        return await tx.update_task(task, **changes)


# ---------------------------------------------------------------------------
# Basic storage
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_state_survives_reopening(tmp_path: Path) -> None:
    """Tasks, attempts, artifacts and events are the same after a restart."""
    path = tmp_path / "voi.sqlite3"
    store = await StateStore.open(path)
    task, attempt = await start(store, constraints=("open source only",))
    artifact = Artifact(
        id=uuid4(),
        task_id=task.id,
        attempt_id=attempt.id,
        name="report",
        path="report.md",
        media_type="text/markdown",
        created_at=NOW,
    )
    result = make_result(attempt, artifacts=(artifact,))
    async with store.transaction("test", CORRELATION) as tx:
        assert await tx.record_result(result) is ResultOutcome.ACCEPTED
    before = (await store.get_task(task.id), await store.events_after(0))
    await store.close()

    reopened = await StateStore.open(path)
    try:
        assert (await reopened.get_task(task.id), await reopened.events_after(0)) == (
            before
        )
        assert before[0].status is TaskStatus.COMPLETED
        assert await reopened.list_artifacts(task.id) == (artifact,)
        assert (await reopened.get_attempt(attempt.id)).result == result
    finally:
        await reopened.close()


@pytest.mark.asyncio
async def test_events_describe_each_change(store: StateStore) -> None:
    """Every change has one event with rising sequence and the right details."""
    task, attempt = await start(store)
    await _update(store, task, objective="Changed", revision=2)

    events = await store.events_after(0)

    assert [event.type for event in events] == [
        EventType.TASK_CREATED,
        EventType.TASK_RUNNING,
        EventType.TASK_MODIFIED,
    ]
    assert [event.sequence for event in events] == [1, 2, 3]
    assert [event.revision for event in events] == [1, 1, 2]
    assert events[1].payload.previous_status is TaskStatus.QUEUED
    assert events[1].attempt_id == attempt.id
    assert {event.correlation_id for event in events} == {CORRELATION}
    assert await store.events_after(1, limit=1) == events[1:2]


@pytest.mark.asyncio
async def test_list_tasks_filters_and_limits(store: StateStore) -> None:
    """Only matching statuses are listed, up to the limit."""
    running, _ = await start(store)
    async with store.transaction("test", CORRELATION) as tx:
        queued = [await tx.add_task(make_task()) for _ in range(3)]

    assert await store.list_tasks({TaskStatus.RUNNING}) == (running,)
    assert len(await store.list_tasks()) == 4
    assert len(await store.list_tasks({TaskStatus.QUEUED}, limit=2)) == 2
    assert await store.list_tasks(()) == ()
    assert all(task.status is TaskStatus.QUEUED for task in queued)


@pytest.mark.asyncio
async def test_unknown_records_are_reported(store: StateStore) -> None:
    """A missing record is an error, not an empty answer."""
    with pytest.raises(RecordNotFoundError):
        await store.get_task(uuid4())
    with pytest.raises(RecordNotFoundError):
        await store.get_attempt(uuid4())
    with pytest.raises(RecordNotFoundError):
        await _update(store, make_task(), title="x", revision=2)


@pytest.mark.asyncio
async def test_open_refuses_unusable_database(tmp_path: Path) -> None:
    """A newer schema stops startup and leaves no connection thread behind."""
    path = tmp_path / "voi.sqlite3"
    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA user_version = 999")
    connection.close()

    with pytest.raises(DatabaseError, match="newer"):
        await StateStore.open(path)


# ---------------------------------------------------------------------------
# Lifecycle rules (P02)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_new_task_must_be_in_initial_state(store: StateStore) -> None:
    """A task cannot be inserted as already finished or revised."""
    for changes in (
        {"status": TaskStatus.CANCELLED},
        {"revision": 2},
        {"state_version": 2},
        {"redirect_pending": True},
    ):
        with pytest.raises(IllegalTransitionError):
            async with store.transaction("test", CORRELATION) as tx:
                await tx.add_task(make_task(**changes))
    assert await store.list_tasks() == ()


@pytest.mark.asyncio
async def test_cancelled_requires_verified_stop(store: StateStore) -> None:
    """``CANCELLED`` is refused until the attempt is recorded as ended (R06.2)."""
    task, attempt = await start(store)
    task = await _update(store, task, status=TaskStatus.CANCELLING)
    end = {"status": TaskStatus.CANCELLED, "active_attempt_id": None}

    with pytest.raises(IllegalTransitionError, match="has not ended"):
        await _update(store, task, **end)
    assert (await store.get_task(task.id)).status is TaskStatus.CANCELLING

    async with store.transaction("test", CORRELATION) as tx:
        await tx.finish_attempt(attempt.id, AttemptStatus.CANCELLED)
        await tx.update_task(task, **end)
    assert (await store.get_task(task.id)).status is TaskStatus.CANCELLED


@pytest.mark.asyncio
async def test_interrupted_keeps_reservation_until_reconciled(
    store: StateStore,
) -> None:
    """An unverified execution blocks requeueing, then a second attempt can start."""
    task, attempt = await start(store)
    task = await _update(store, task, status=TaskStatus.INTERRUPTED)
    assert task.active_attempt_id == attempt.id
    requeue = {"status": TaskStatus.QUEUED, "active_attempt_id": None}

    with pytest.raises(IllegalTransitionError, match="has not ended"):
        await _update(store, task, **requeue)

    async with store.transaction("test", CORRELATION) as tx:
        await tx.finish_attempt(attempt.id, AttemptStatus.INTERRUPTED)
        task = await tx.update_task(task, **requeue)
        task = await tx.start_attempt(task, make_attempt(task, number=2))
    assert [a.attempt_number for a in await store.list_attempts(task.id)] == [1, 2]


@pytest.mark.asyncio
async def test_start_attempt_rules(store: StateStore) -> None:
    """An attempt must match its task, and only a queued task can start."""
    async with store.transaction("test", CORRELATION) as tx:
        task = await tx.add_task(make_task())
    good = make_attempt(task)

    for bad in (
        good.evolve(task_id=uuid4()),
        good.evolve(task_revision=2),
        good.evolve(attempt_number=2),
        good.evolve(status=AttemptStatus.FAILED, finished_at=NOW),
    ):
        with pytest.raises(IllegalTransitionError, match="does not match"):
            async with store.transaction("test", CORRELATION) as tx:
                await tx.start_attempt(task, bad)

    async with store.transaction("test", CORRELATION) as tx:
        running = await tx.start_attempt(task, good)
    with pytest.raises(ConcurrentUpdateError):
        async with store.transaction("test", CORRELATION) as tx:
            await tx.start_attempt(task, make_attempt(task, number=2))
    with pytest.raises(IllegalTransitionError, match="only a queued"):
        async with store.transaction("test", CORRELATION) as tx:
            await tx.start_attempt(running, make_attempt(task, number=2))
    assert await store.list_attempts(task.id) == (good,)


@pytest.mark.asyncio
async def test_update_cannot_bypass_start_attempt(store: StateStore) -> None:
    """A task cannot run on an attempt that was never stored."""
    async with store.transaction("test", CORRELATION) as tx:
        task = await tx.add_task(make_task())

    with pytest.raises(IllegalTransitionError, match="use start_attempt"):
        await _update(store, task, status=TaskStatus.RUNNING, active_attempt_id=uuid4())


@pytest.mark.asyncio
@pytest.mark.parametrize("field", ["id", "created_at", "updated_at", "state_version"])
async def test_store_managed_fields_are_refused(store: StateStore, field: str) -> None:
    """Callers cannot forge identity, versions or times."""
    task, _ = await start(store)

    with pytest.raises(IllegalTransitionError, match="the store manages"):
        await _update(store, task, **{field: getattr(task, field)})


@pytest.mark.asyncio
async def test_finish_attempt_rules(store: StateStore) -> None:
    """Success needs a result, and an attempt finishes once."""
    _, attempt = await start(store)

    for status in (AttemptStatus.RUNNING, AttemptStatus.SUCCEEDED):
        with pytest.raises(IllegalTransitionError, match="cannot finish as"):
            async with store.transaction("test", CORRELATION) as tx:
                await tx.finish_attempt(attempt.id, status)
    async with store.transaction("test", CORRELATION) as tx:
        await tx.finish_attempt(attempt.id, AttemptStatus.FAILED)
    with pytest.raises(IllegalTransitionError, match="already finished"):
        async with store.transaction("test", CORRELATION) as tx:
            await tx.finish_attempt(attempt.id, AttemptStatus.CANCELLED)


# ---------------------------------------------------------------------------
# Results and fencing (P03)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_failed_result_fails_the_task(store: StateStore) -> None:
    """A current failure is accepted, from running or blocked."""
    for block in (False, True):
        task, attempt = await start(store)
        if block:
            await _update(store, task, status=TaskStatus.BLOCKED)
        async with store.transaction("test", CORRELATION) as tx:
            outcome = await tx.record_result(make_result(attempt, success=False))
        assert outcome is ResultOutcome.ACCEPTED
        assert (await store.get_task(task.id)).status is TaskStatus.FAILED


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "changes",
    [
        {"objective": "Changed", "revision": 2},
        {"status": TaskStatus.CANCELLING},
        {"status": TaskStatus.BLOCKED},
        {"status": TaskStatus.INTERRUPTED},
        {"redirect_pending": True},
    ],
    ids=["revised", "cancelling", "blocked-success", "interrupted", "redirecting"],
)
async def test_result_that_is_not_current_is_history_only(
    store: StateStore, changes: dict[str, Any]
) -> None:
    """A late success never completes a task that has moved on."""
    task, attempt = await start(store)
    task = await _update(store, task, **changes)

    async with store.transaction("test", CORRELATION) as tx:
        outcome = await tx.record_result(make_result(attempt))

    assert outcome is ResultOutcome.DISCARDED
    assert await store.get_task(task.id) == task
    assert (await store.get_attempt(attempt.id)).result == make_result(attempt)
    assert (await _event_types(store))[-1] is EventType.RESULT_DISCARDED


@pytest.mark.asyncio
async def test_result_from_superseded_attempt_is_a_duplicate(
    store: StateStore,
) -> None:
    """Attempt 1 reporting after attempt 2 started changes nothing."""
    task, first = await start(store)
    task = await _update(store, task, status=TaskStatus.INTERRUPTED)
    async with store.transaction("test", CORRELATION) as tx:
        await tx.finish_attempt(first.id, AttemptStatus.INTERRUPTED)
        task = await tx.update_task(
            task, status=TaskStatus.QUEUED, active_attempt_id=None
        )
        task = await tx.start_attempt(task, make_attempt(task, number=2))
    events = await store.events_after(0)

    async with store.transaction("test", CORRELATION) as tx:
        assert await tx.record_result(make_result(first)) is ResultOutcome.DUPLICATE

    assert await store.get_task(task.id) == task
    assert await store.events_after(0) == events


@pytest.mark.asyncio
async def test_result_must_match_its_attempt(store: StateStore) -> None:
    """A result cannot claim another task or a newer revision."""
    _, attempt = await start(store)
    other, _ = await start(store)

    for bad in (
        make_result(attempt, task_id=other.id),
        make_result(attempt, revision=2),
    ):
        with pytest.raises(IllegalTransitionError, match="does not match"):
            async with store.transaction("test", CORRELATION) as tx:
                await tx.record_result(bad)
    assert (await store.get_attempt(attempt.id)).status is AttemptStatus.RUNNING


# ---------------------------------------------------------------------------
# Commands (P04)
# ---------------------------------------------------------------------------


def _create_command(**changes: Any) -> Command:
    """Return a create-task command."""
    data: dict[str, Any] = {
        "id": uuid4(),
        "correlation_id": CORRELATION,
        "source": CommandSource.VOICE,
        "payload": CreateTask(title="Research", objective="Compare"),
        "created_at": NOW,
    }
    return Command(**(data | changes))


async def _create(tx: Transaction) -> dict[str, JsonValue]:
    """Create one task and return its ID."""
    task = await tx.add_task(make_task())
    return {"task_id": str(task.id)}


@pytest.mark.asyncio
async def test_duplicate_command_returns_recorded_response(store: StateStore) -> None:
    """Concurrent and later duplicates create one task and get the same answer."""
    command = _create_command()

    outcomes = await asyncio.gather(*(store.execute(command, _create) for _ in "12345"))
    redelivered = command.evolve(correlation_id=uuid4())
    outcomes.append(await store.execute(redelivered, _create))

    assert len(await store.list_tasks()) == 1
    assert len({str(outcome.response) for outcome in outcomes}) == 1
    assert [outcome.replayed for outcome in outcomes].count(False) == 1


@pytest.mark.asyncio
async def test_reused_command_id_is_rejected(store: StateStore) -> None:
    """The same ID with a different request changes nothing."""
    command = _create_command()
    await store.execute(command, _create)
    other = command.evolve(payload=CreateTask(title="Other", objective="Other"))

    with pytest.raises(CommandConflictError):
        await store.execute(other, _create)
    assert len(await store.list_tasks()) == 1


@pytest.mark.asyncio
async def test_failed_command_can_be_retried(store: StateStore) -> None:
    """A handler error rolls back its work and does not consume the ID."""
    command = _create_command()

    async def fail(tx: Transaction) -> dict[str, JsonValue]:
        """Create a task, then fail."""
        await _create(tx)
        raise RuntimeError("handler failed")

    with pytest.raises(RuntimeError, match="handler failed"):
        await store.execute(command, fail)
    assert await store.list_tasks() == ()
    assert not (await store.execute(command, _create)).replayed


# ---------------------------------------------------------------------------
# Atomicity (P11)
# ---------------------------------------------------------------------------


async def _finish_task(store: StateStore, task: Task) -> None:
    """Complete ``task`` with an artifact, inside one command."""
    assert task.active_attempt_id is not None
    attempt = await store.get_attempt(task.active_attempt_id)
    artifact = Artifact(
        id=uuid4(),
        task_id=task.id,
        attempt_id=attempt.id,
        name="report",
        path="report.md",
        media_type="text/markdown",
        created_at=NOW,
    )

    async def handler(tx: Transaction) -> dict[str, JsonValue]:
        """Record the successful result."""
        outcome = await tx.record_result(make_result(attempt, artifacts=(artifact,)))
        return {"outcome": outcome.value}

    await store.execute(_create_command(), handler)


async def _snapshot(store: StateStore, task: Task) -> list[object]:
    """Return everything ``_finish_task`` may change, from committed state."""
    async with store._connection.execute(
        "SELECT count(*) FROM processed_commands"
    ) as cursor:
        commands = await cursor.fetchone()
    return [
        await store.get_task(task.id),
        await store.list_attempts(task.id),
        await store.list_artifacts(task.id),
        await store.events_after(0),
        tuple(commands or ()),
    ]


def _intercept_writes(
    monkeypatch: pytest.MonkeyPatch, store: StateStore, hook: Callable[[int], None]
) -> list[str]:
    """Call ``hook(n)`` before the writer's n-th statement; return the statements."""
    statements: list[str] = []
    real = store._writer.execute

    def execute(sql: str, parameters: Any = ()) -> Any:
        """Record the statement, run the hook, then execute it."""
        statements.append(sql)
        hook(len(statements))
        return real(sql, parameters)

    monkeypatch.setattr(store._writer, "execute", execute)
    return statements


@pytest.mark.asyncio
async def test_failure_at_any_statement_changes_nothing(
    store: StateStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Whichever statement fails, including COMMIT, no partial state remains."""
    task, _ = await start(store)
    before = await _snapshot(store, task)
    failing = 0

    while True:
        failing += 1

        def fail(number: int, target: int = failing) -> None:
            """Fail the chosen statement, as a full disk would."""
            if number == target:
                raise sqlite3.OperationalError("database or disk is full")

        with monkeypatch.context() as patch:
            statements = _intercept_writes(patch, store, fail)
            try:
                await _finish_task(store, task)
            except sqlite3.OperationalError:
                assert not store._writer.in_transaction
                assert await _snapshot(store, task) == before
            else:
                break

    assert failing == len(statements) + 1
    assert statements[0] == "BEGIN IMMEDIATE"
    assert statements[-1] == "COMMIT"
    assert (await store.get_task(task.id)).status is TaskStatus.COMPLETED


@pytest.mark.asyncio
async def test_cancellation_at_any_statement_is_all_or_nothing(
    store: StateStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cancelling the caller leaves either the old or the complete new state."""
    target = 0
    committed = 0
    while True:
        target += 1
        task, _ = await start(store)
        before = await _snapshot(store, task)

        def cancel(number: int, at: int = target) -> None:
            """Request cancellation of the worker at the chosen statement."""
            if number == at:
                worker = asyncio.current_task()
                assert worker is not None
                worker.cancel()

        with monkeypatch.context() as patch:
            statements = _intercept_writes(patch, store, cancel)
            try:
                await asyncio.ensure_future(_finish_task(store, task))
            except asyncio.CancelledError:
                assert not store._writer.in_transaction
            else:
                assert target > len(statements)
                break
        if statements[-1] == "COMMIT" and target == len(statements):
            committed += 1
            assert (await store.get_task(task.id)).status is TaskStatus.COMPLETED
            assert len(await store.list_artifacts(task.id)) == 1
        else:
            assert await _snapshot(store, task) == before

    assert committed == 1


@pytest.mark.asyncio
async def test_rejected_commit_rolls_back(store: StateStore) -> None:
    """If SQLite refuses COMMIT itself, the store recovers for the next writer."""
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        async with store.transaction("test", CORRELATION) as tx:
            task = await tx.add_task(make_task())
            await tx._connection.execute(
                "UPDATE tasks SET status = 'running', active_attempt_id = 'missing'"
                " WHERE id = ?",
                (str(task.id),),
            )

    assert await store.list_tasks() == ()
    await start(store)
    assert len(await store.list_tasks()) == 1


@pytest.mark.asyncio
async def test_cancellation_while_begin_is_queued(store: StateStore) -> None:
    """A BEGIN that runs after its caller was cancelled is still rolled back."""
    release = threading.Event()
    await store._writer.create_function("pause", 0, lambda: release.wait(10))
    blocker = asyncio.ensure_future(store._writer.execute("SELECT pause()"))
    worker = asyncio.ensure_future(start(store))
    await asyncio.sleep(0.01)  # Both are now queued behind the blocked thread.
    worker.cancel()
    await asyncio.sleep(0.01)
    release.set()
    await blocker

    with pytest.raises(asyncio.CancelledError):
        await worker
    assert not store._writer.in_transaction
    await start(store)
    assert len(await store.list_tasks()) == 1


@pytest.mark.asyncio
async def test_run_to_completion_passes_on_inner_cancellation() -> None:
    """Cancelling the operation itself ends the wait instead of looping."""
    operation = asyncio.ensure_future(asyncio.sleep(10))
    asyncio.get_running_loop().call_soon(operation.cancel)

    with pytest.raises(asyncio.CancelledError):
        async with asyncio.timeout(5):
            await _run_to_completion(operation)


@pytest.mark.asyncio
async def test_readers_never_see_uncommitted_state(store: StateStore) -> None:
    """Status queries during a transaction return the last committed state."""
    async with store.transaction("test", CORRELATION) as tx:
        task = await tx.add_task(make_task())
        assert await tx.get_task(task.id) == task
        assert await store.list_tasks() == ()
        assert await store.events_after(0) == ()
    assert await store.list_tasks() == (task,)


@pytest.mark.asyncio
async def test_commit_listener_runs_after_commit_only(store: StateStore) -> None:
    """The listener sees committed state and is not told about a rollback."""
    calls: list[str] = []
    store.set_commit_listener(lambda: calls.append("commit"))

    with pytest.raises(RuntimeError):
        async with store.transaction("test", CORRELATION) as tx:
            await tx.add_task(make_task())
            raise RuntimeError("abandon")
    assert calls == []
    await start(store)
    assert calls == ["commit"]


@pytest.mark.asyncio
async def test_commit_listener_ignores_a_refused_begin(store: StateStore) -> None:
    """No transaction, no announcement: nobody cheers for a race never run."""
    calls: list[str] = []
    store.set_commit_listener(lambda: calls.append("commit"))
    await store._writer.execute("PRAGMA busy_timeout = 0")
    async with store.connection.execute("PRAGMA database_list") as cursor:
        row = await cursor.fetchone()
    assert row is not None

    with contextlib.closing(sqlite3.connect(row[2], isolation_level=None)) as other:
        other.execute("BEGIN IMMEDIATE")
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            async with store.transaction("test", CORRELATION):
                pass

    assert calls == []


@pytest.mark.asyncio
async def test_commit_listener_hears_a_commit_that_was_cancelled(
    store: StateStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The caller was cancelled, but the data landed, so subscribers must know."""
    calls: list[str] = []
    store.set_commit_listener(lambda: calls.append("commit"))
    real = store._writer.execute

    def execute(sql: str, *args: Any) -> Any:
        """Cancel the caller at the worst possible moment."""
        if sql == "COMMIT":
            writing.cancel()
        return real(sql, *args)

    async def write() -> None:
        """Add one task."""
        async with store.transaction("test", CORRELATION) as tx:
            await tx.add_task(make_task())

    monkeypatch.setattr(store._writer, "execute", execute)
    writing = asyncio.ensure_future(write())
    with pytest.raises(asyncio.CancelledError):
        await writing

    assert len(await store.list_tasks()) == 1
    assert calls == ["commit"]


_CRASH = """
import asyncio, os, sys
from pathlib import Path
from store_builders import CORRELATION, make_task, start
from voi.memory.state_store import StateStore

async def main():
    store = await StateStore.open(Path(sys.argv[1]))
    await start(store)
    async with store.transaction("test", CORRELATION) as tx:
        await tx.add_task(make_task())
        os._exit(42)

asyncio.run(main())
"""


def test_process_crash_keeps_only_committed_state(tmp_path: Path) -> None:
    """Killing the process inside a transaction loses that transaction only."""
    path = tmp_path / "voi.sqlite3"
    crashed = subprocess.run(  # noqa: S603 (fixed script, this interpreter)
        [sys.executable, "-c", _CRASH, str(path)],
        env={"PYTHONPATH": str(Path(__file__).parents[1] / "support")},
        timeout=30,
        check=False,
    )
    assert crashed.returncode == 42

    async def check() -> None:
        """Reopen the database and inspect it."""
        store = await StateStore.open(path)
        try:
            (task,) = await store.list_tasks()
            assert task.status is TaskStatus.RUNNING
            assert len(await store.events_after(0)) == 2
        finally:
            await store.close()

    asyncio.run(check())


# ---------------------------------------------------------------------------
# Random traces (P02, P03, P11)
# ---------------------------------------------------------------------------

_OPERATIONS = st.lists(
    st.tuples(
        st.sampled_from(
            ["start", "result", "stale-result", "finish", "revise", "redirect", "move"]
        ),
        st.sampled_from(TaskStatus),
        st.booleans(),
    ),
    min_size=5,
    max_size=40,
)


async def _apply(
    store: StateStore, task: Task, operation: tuple[str, TaskStatus, bool]
) -> None:
    """Try one operation; illegal ones raise and must change nothing."""
    name, status, flag = operation
    attempts = await store.list_attempts(task.id)
    async with store.transaction("test", CORRELATION) as tx:
        if name == "start":
            await tx.start_attempt(task, make_attempt(task, len(attempts) + 1))
        elif name == "revise":
            await tx.update_task(task, objective="New", revision=task.revision + 1)
        elif name == "redirect":
            await tx.update_task(task, redirect_pending=flag)
        elif name == "move":
            release = {"active_attempt_id": None} if flag else {}
            done = {"completed_at": NOW} if status is TaskStatus.COMPLETED else {}
            await tx.update_task(task, status=status, **release, **done)
        elif attempts:
            chosen = attempts[0] if name == "stale-result" else attempts[-1]
            if name == "finish":
                await tx.finish_attempt(chosen.id, AttemptStatus.CANCELLED)
            else:
                await tx.record_result(make_result(chosen, success=flag))


async def _check_trace(operations: list[tuple[str, TaskStatus, bool]]) -> None:
    """Run a trace on a new database, checking the invariants after each step."""
    with tempfile.TemporaryDirectory() as directory:
        store = await StateStore.open(Path(directory) / "db", clock=lambda: NOW)
        try:
            async with store.transaction("test", CORRELATION) as tx:
                task = await tx.add_task(make_task())
            for operation in operations:
                events = await store.events_after(0, limit=1000)
                try:
                    await _apply(store, task, operation)
                except (IllegalTransitionError, ValueError):
                    assert await store.get_task(task.id) == task
                    assert await store.events_after(0, limit=1000) == events
                    continue
                new = await store.get_task(task.id)
                attempts = await store.list_attempts(task.id)
                running = [a for a in attempts if a.status is AttemptStatus.RUNNING]

                if task.status in {TaskStatus.CANCELLED, TaskStatus.COMPLETED}:
                    assert new == task
                assert new.revision >= task.revision
                # Capacity stays held for as long as an execution may be alive.
                assert all(a.id == new.active_attempt_id for a in running)
                if new != task:
                    last = (await store.events_after(0, limit=1000))[-1]
                    assert last.payload.status is new.status
                    assert new.state_version == task.state_version + 1
                if operation[0] in {"result", "stale-result"} and new != task:
                    assert attempts[-1].task_revision == task.revision
                    assert attempts[-1].id == task.active_attempt_id
                task = new
        finally:
            await store.close()


@settings(max_examples=100, deadline=None)
@given(operations=_OPERATIONS)
def test_random_traces_keep_invariants(
    operations: list[tuple[str, TaskStatus, bool]],
) -> None:
    """No sequence of operations breaks the lifecycle, fencing or history."""
    asyncio.run(_check_trace(operations))
