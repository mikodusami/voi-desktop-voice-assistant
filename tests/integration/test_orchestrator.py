"""Tests for :mod:`voi.orchestration.orchestrator` with a fake executor.

:requirements: R05, R06, R16; properties P01, P02, P03, P04 and P07.
"""

import asyncio
import inspect
import logging
import sqlite3
import tempfile
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from fake_executor import FakeExecutor
from hypothesis import given, settings
from hypothesis import strategies as st
from store_builders import CORRELATION, NOW, make_attempt, make_task, start

from voi.config import OrchestrationSettings
from voi.core.models import (
    AttemptStatus,
    CancelAllTasks,
    CancelTask,
    Command,
    CommandSource,
    CreateTask,
    ModifyTask,
    RetryTask,
    Task,
    TaskPriority,
    TaskStatus,
)
from voi.memory.state_store import CommandConflictError, StateStore
from voi.orchestration import orchestrator as orchestrator_module
from voi.orchestration.executor import CancellationToken, ExecutorPolicy
from voi.orchestration.orchestrator import CommandResult, Orchestrator
from voi.runtime import supervisor
from voi.security.engine import PermissionEngine
from voi.security.models import GrantTemplate

_Payload = CreateTask | ModifyTask | CancelTask | RetryTask | CancelAllTasks


class Harness:
    """An orchestrator, its fake executor and short helpers."""

    def __init__(self, store: StateStore, **options: Any) -> None:
        """Build an orchestrator with short grace periods.

        ``options`` may override ``settings``, ``policy`` and ``others``.
        """
        self.store = store
        self.executor = FakeExecutor()
        policy = options.get("policy", {})
        clock = options.get("clock", lambda: NOW)
        self.orchestrator = Orchestrator(
            store,
            {
                "fake": ExecutorPolicy(self.executor, **policy),
                **options.get("others", {}),
            },
            "fake",
            OrchestrationSettings(**options.get("settings", {})),
            PermissionEngine(store, options.get("template"), clock=clock),
            grace_seconds=0.02,
            force_seconds=0.02,
            clock=clock,
        )

    async def send(self, payload: _Payload) -> CommandResult:
        """Send a new command."""
        return await self.orchestrator.handle(
            Command(
                id=uuid4(),
                correlation_id=CORRELATION,
                source=CommandSource.VOICE,
                payload=payload,
                created_at=NOW,
            )
        )

    async def create(self, title: str, **fields: Any) -> UUID:
        """Create a task that must be accepted and return its ID."""
        result = await self.send(CreateTask(title=title, objective=title, **fields))
        assert result.accepted, result.reason
        assert result.task_id is not None
        return result.task_id

    async def until(self, condition: Callable[[], Awaitable[bool]]) -> None:
        """Wait until ``condition`` holds."""
        async with asyncio.timeout(5):
            # Conditions read the database, so there is no event to wait for.
            while not await condition():  # noqa: ASYNC110
                await asyncio.sleep(0.001)

    async def reach(self, task_id: UUID, status: TaskStatus) -> Task:
        """Wait until a task has ``status`` and return it."""

        async def reached() -> bool:
            """Check the committed status."""
            return (await self.store.get_task(task_id)).status is status

        await self.until(reached)
        return await self.store.get_task(task_id)

    async def running(self, *titles: str) -> None:
        """Wait until exactly ``titles`` are executing."""

        async def matches() -> bool:
            """Compare the executor's running attempts."""
            return sorted(self.executor.running) == sorted(titles)

        await self.until(matches)


@asynccontextmanager
async def _harness(store: StateStore, **options: Any) -> AsyncIterator[Harness]:
    """Yield a harness and shut it down afterwards."""
    harness = Harness(store, **options)
    try:
        yield harness
    finally:
        harness.executor.killable = True
        await harness.orchestrator.shutdown()


# ---------------------------------------------------------------------------
# Capacity and queueing (R05, P01)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_three_tasks_overlap_and_the_fourth_waits(store: StateStore) -> None:
    """Three tasks run together; the fourth starts when one finishes."""
    async with _harness(store) as h:
        ids = [await h.create(f"work {n}") for n in range(4)]
        await h.running("work 0", "work 1", "work 2")
        assert (await h.orchestrator.get_task(ids[3])).status is TaskStatus.QUEUED

        h.executor.release("work 1")
        await h.reach(ids[1], TaskStatus.COMPLETED)
        await h.running("work 0", "work 2", "work 3")
        assert h.executor.peak == 3


@pytest.mark.asyncio
async def test_queue_order_is_priority_then_submission(store: StateStore) -> None:
    """Higher priority goes first, ties keep submission order, nothing is pre-empted."""
    async with _harness(store, settings={"max_concurrent_tasks": 1}) as h:
        await h.create("work first")
        await h.running("work first")
        for title, priority in (
            ("low", TaskPriority.LOW),
            ("normal-a", TaskPriority.NORMAL),
            ("normal-b", TaskPriority.NORMAL),
            ("high", TaskPriority.HIGH),
            ("urgent", TaskPriority.URGENT),
        ):
            await h.create(f"work {title}", priority=priority)
        assert h.executor.running == ["work first"]
        order = ["first", "urgent", "high", "normal-a", "normal-b", "low"]
        for title in order:
            await h.running(f"work {title}")
            h.executor.release(f"work {title}")
        await h.running()

    assert [task.title for task in h.executor.started] == [f"work {t}" for t in order]


@pytest.mark.asyncio
async def test_executor_limit_does_not_block_other_executors(
    store: StateStore,
) -> None:
    """A full executor is skipped, and tasks behind it still start."""
    other = FakeExecutor()
    async with _harness(
        store, policy={"max_concurrent": 1}, others={"other": ExecutorPolicy(other)}
    ) as h:
        await h.create("work 1")
        waiting = await h.create("work 2")
        await h.create("work 3", preferred_executor="other")
        await h.running("work 1")

        async def other_started() -> bool:
            """Check the second executor."""
            return other.running == ["work 3"]

        await h.until(other_started)
        assert (await store.get_task(waiting)).status is TaskStatus.QUEUED


@pytest.mark.asyncio
async def test_two_executors_can_share_one_limit(store: StateStore) -> None:
    """Reading and editing Claudes count together."""
    other = FakeExecutor()
    shared = ExecutorPolicy(other, max_concurrent=1, counts_as="fake")
    async with _harness(
        store, policy={"max_concurrent": 1}, others={"other": shared}
    ) as h:
        await h.create("work 1")
        await h.running("work 1")
        waiting = await h.create("work 2", preferred_executor="other")
        assert (await store.get_task(waiting)).status is TaskStatus.QUEUED
        h.executor.release("work 1")

        async def other_started() -> bool:
            """Check the second executor."""
            return other.running == ["work 2"]

        await h.until(other_started)


@pytest.mark.asyncio
@pytest.mark.parametrize("queue", [0, 2])
async def test_full_queue_is_refused(store: StateStore, queue: int) -> None:
    """Running slots plus the queue limit are accepted; the next is refused."""
    async with _harness(
        store, settings={"max_concurrent_tasks": 2, "max_queued_tasks": queue}
    ) as h:
        for number in range(2 + queue):
            await h.create(f"work {number}")
        refused = await h.send(CreateTask(title="work x", objective="x"))

        assert (refused.accepted, refused.reason) == (False, "the task queue is full")
        assert len(await h.orchestrator.list_tasks()) == 2 + queue


@pytest.mark.asyncio
async def test_unknown_executor_and_task_are_refused(store: StateStore) -> None:
    """Nothing is created or changed for an unknown target."""
    async with _harness(store) as h:
        unknown = await h.send(
            CreateTask(title="work", objective="x", preferred_executor="nope")
        )
        missing = await h.send(CancelTask(task_id=uuid4()))

        assert (unknown.accepted, unknown.reason) == (False, "no such executor")
        assert (missing.accepted, missing.reason) == (False, "no such task")
        assert await h.orchestrator.list_tasks() == ()
    with pytest.raises(ValueError, match="not registered"):
        Orchestrator(
            store, {}, "fake", OrchestrationSettings(), PermissionEngine(store)
        )


@pytest.mark.asyncio
async def test_duplicate_command_runs_once(store: StateStore) -> None:
    """A redelivered command returns the same task; a reused ID is an error (P04)."""
    async with _harness(store) as h:
        command = Command(
            id=uuid4(),
            correlation_id=CORRELATION,
            source=CommandSource.VOICE,
            payload=CreateTask(title="work", objective="x"),
            created_at=NOW,
        )
        first, second = await asyncio.gather(
            h.orchestrator.handle(command), h.orchestrator.handle(command)
        )
        assert first == second
        assert len(await h.orchestrator.list_tasks()) == 1
        with pytest.raises(CommandConflictError):
            await h.orchestrator.handle(command.evolve(payload=CancelAllTasks()))


# ---------------------------------------------------------------------------
# Cancellation (R06, P02, P07)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["work", "late", "stubborn"])
async def test_cancel_stops_only_its_target(store: StateStore, kind: str) -> None:
    """The reply says ``cancelling``; ``cancelled`` follows the verified stop."""
    async with _harness(store) as h:
        target = await h.create(f"{kind} target")
        other = await h.create("work other")
        await h.running(f"{kind} target", "work other")

        reply = await h.send(CancelTask(task_id=target))
        assert (reply.accepted, reply.status) == (True, TaskStatus.CANCELLING)
        await h.reach(target, TaskStatus.CANCELLED)

        assert h.executor.running == ["work other"]
        assert (await store.get_task(other)).status is TaskStatus.RUNNING
        again = await h.send(CancelTask(task_id=target))
        assert not again.accepted


@pytest.mark.asyncio
async def test_cancel_queued_task_never_runs(store: StateStore) -> None:
    """A queued task is cancelled at once."""
    async with _harness(store, settings={"max_concurrent_tasks": 1}) as h:
        await h.create("work 1")
        queued = await h.create("work 2")

        assert (await h.send(CancelTask(task_id=queued))).status is TaskStatus.CANCELLED
        h.executor.release("work 1")
        await h.running()
        assert [task.title for task in h.executor.started] == ["work 1"]


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["zombie", "lost"])
async def test_unverified_execution_keeps_its_slot(
    store: StateStore, kind: str
) -> None:
    """An execution that may be alive is never reported as cancelled or failed."""
    async with _harness(store, settings={"max_concurrent_tasks": 1}) as h:
        stuck = await h.create(f"{kind} 1")
        waiting = await h.create("work 2")
        if kind == "zombie":
            await h.running("zombie 1")
            await h.send(CancelTask(task_id=stuck))
        task = await h.reach(stuck, TaskStatus.INTERRUPTED)

        assert task.active_attempt_id is not None
        assert (await store.get_task(waiting)).status is TaskStatus.QUEUED
        for payload in (
            CancelTask(task_id=stuck),
            RetryTask(task_id=stuck),
            CancelAllTasks(),
        ):
            assert not (await h.send(payload)).accepted
        assert (await store.get_task(stuck)) == task

        h.executor.killable = True
        await h.orchestrator.reconcile()
        task = await store.get_task(stuck)
        assert (task.status, task.active_attempt_id) == (TaskStatus.INTERRUPTED, None)
        assert (await h.send(CancelTask(task_id=stuck))).status is TaskStatus.CANCELLED


@pytest.mark.asyncio
async def test_a_busy_database_does_not_cost_a_place(
    store: StateStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Recording the end is tried again, with the result, and the next task starts."""
    monkeypatch.setattr(orchestrator_module, "_RETRY_SECONDS", (0.01, 0.01, 0.01))
    real = Orchestrator._settle
    busy = [2]

    async def settle(self: Orchestrator, *parts: Any) -> None:
        """Be busy twice, as SQLite says it."""
        if busy[0]:
            busy[0] -= 1
            raise sqlite3.OperationalError("database is locked")
        await real(self, *parts)

    monkeypatch.setattr(Orchestrator, "_settle", settle)
    async with _harness(store, settings={"max_concurrent_tasks": 1}) as h:
        first = await h.create("work 1")
        second = await h.create("work 2")
        await h.running("work 1")
        h.executor.release("work 1")
        assert (await h.reach(first, TaskStatus.COMPLETED)).active_attempt_id is None
        await h.running("work 2")
        assert busy == [0]
        h.executor.release("work 2")
        await h.reach(second, TaskStatus.COMPLETED)


@pytest.mark.asyncio
async def test_hanging_forced_stop_is_not_trusted(store: StateStore) -> None:
    """A forced stop that never answers counts as "not stopped"."""
    async with _harness(store) as h:
        target = await h.create("hang")
        await h.running("hang")
        await h.send(CancelTask(task_id=target))

        assert (
            await h.reach(target, TaskStatus.INTERRUPTED)
        ).active_attempt_id is not None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("kind", "status"),
    [("liar", TaskStatus.CANCELLED), ("immortal", TaskStatus.INTERRUPTED)],
)
async def test_false_claim_of_a_stop_is_checked(
    store: StateStore, kind: str, status: TaskStatus
) -> None:
    """Whatever the executor claims, code that is still running is not stopped."""
    async with _harness(store) as h:
        target = await h.create(kind)
        await h.running(kind)
        await h.send(CancelTask(task_id=target))
        try:
            task = await h.reach(target, status)
            still_running = h.executor.running == [kind]
        finally:
            # Otherwise a failure here would leave the event loop unable to close.
            h.executor.release(kind)

        assert still_running == (kind == "immortal")
        assert (task.active_attempt_id is not None) == still_running
        await h.running()


@pytest.mark.asyncio
async def test_cancel_all(store: StateStore) -> None:
    """Running and queued tasks are cancelled; finished ones are left alone."""
    async with _harness(store, settings={"max_concurrent_tasks": 2}) as h:
        done = await h.create("work done")
        h.executor.release("work done")
        await h.reach(done, TaskStatus.COMPLETED)
        ids = [await h.create(f"work {n}") for n in range(4)]

        reply = await h.send(CancelAllTasks())

        assert reply.accepted
        assert set(reply.affected) == set(ids)
        for task_id in ids:
            await h.reach(task_id, TaskStatus.CANCELLED)
        assert (await store.get_task(done)).status is TaskStatus.COMPLETED


# ---------------------------------------------------------------------------
# Redirection (R06.3, P03)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["work", "late", "stubborn"])
async def test_redirect_restarts_with_new_revision(
    store: StateStore, kind: str
) -> None:
    """The old attempt stops first, its result is history, then revision 2 runs."""
    async with _harness(store) as h:
        task_id = await h.create(kind)
        await h.running(kind)

        reply = await h.send(ModifyTask(task_id=task_id, instruction="Use OAuth"))
        assert (reply.accepted, reply.status) == (True, TaskStatus.CANCELLING)

        async def restarted() -> bool:
            """Check that the second attempt has begun."""
            return len(h.executor.started) == 2

        await h.until(restarted)
        assert h.executor.peak == 1
        assert h.executor.started[1].constraints == ("Use OAuth",)
        assert h.executor.started[1].objective == kind
        h.executor.release(kind)
        await h.reach(task_id, TaskStatus.COMPLETED)

        first, second = await store.list_attempts(task_id)
        assert (first.task_revision, second.task_revision) == (1, 2)
        assert second.status is AttemptStatus.SUCCEEDED


@pytest.mark.asyncio
async def test_cancel_during_redirect_wins(store: StateStore) -> None:
    """Cancelling while the old attempt is stopping prevents the restart."""
    async with _harness(store) as h:
        task_id = await h.create("stubborn")
        await h.running("stubborn")
        await h.send(ModifyTask(task_id=task_id, instruction="Change"))
        await h.send(CancelTask(task_id=task_id))
        await h.reach(task_id, TaskStatus.CANCELLED)

        assert len(h.executor.started) == 1
        late = await h.send(ModifyTask(task_id=task_id, instruction="Again"))
        assert not late.accepted


@pytest.mark.asyncio
async def test_unverified_redirect_does_not_restart(store: StateStore) -> None:
    """If the old attempt may be alive, the new revision must not start."""
    async with _harness(store) as h:
        task_id = await h.create("zombie")
        await h.running("zombie")
        await h.send(ModifyTask(task_id=task_id, instruction="Change"))
        task = await h.reach(task_id, TaskStatus.INTERRUPTED)

        assert (task.revision, task.redirect_pending) == (2, False)
        assert len(h.executor.started) == 1


@pytest.mark.asyncio
async def test_redirect_without_time_left_fails_unstarted(
    store: StateStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Out of time means out of time: nothing starts, and the next task gets a go."""
    now = NOW

    def clock() -> Any:
        """Return the adjustable time."""
        return now

    monkeypatch.setattr(store, "_clock", clock)
    limits = {"max_concurrent_tasks": 1, "default_task_timeout_seconds": 60}
    async with _harness(store, settings=limits, clock=clock) as h:
        task_id = await h.create("stubborn")
        await h.running("stubborn")
        await h.create("work next")
        now = NOW + timedelta(seconds=61)
        await h.send(ModifyTask(task_id=task_id, instruction="Use OAuth"))

        task = await h.reach(task_id, TaskStatus.FAILED)
        await h.running("work next")

        assert [started.title for started in h.executor.started] == [
            "stubborn",
            "work next",
        ]
        assert (task.revision, task.active_attempt_id) == (2, None)
        _, second = await store.list_attempts(task_id)
        assert second.status is AttemptStatus.FAILED
        assert second.finished_at == second.started_at


@pytest.mark.asyncio
async def test_modify_queued_task_and_limits(store: StateStore) -> None:
    """A queued task is revised in place, up to 50 instructions."""
    async with _harness(store, settings={"max_concurrent_tasks": 1}) as h:
        running = await h.create("work 1")
        queued = await h.create("work 2", constraints=("c",) * 49)

        reply = await h.send(ModifyTask(task_id=queued, instruction="last"))
        assert reply.status is TaskStatus.QUEUED
        assert (await store.get_task(queued)).revision == 2
        over = await h.send(ModifyTask(task_id=queued, instruction="more"))
        assert over.reason == "the task has too many instructions"
        await h.running("work 1")
        await h.send(CancelTask(task_id=running))
        during = await h.send(ModifyTask(task_id=running, instruction="x"))
        assert not during.accepted


# ---------------------------------------------------------------------------
# Failures, timeouts and retry (R16, P07)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["crash", "wrong"])
async def test_failure_is_isolated_and_can_be_retried(
    store: StateStore, kind: str, caplog: pytest.LogCaptureFixture
) -> None:
    """A broken attempt fails its own task only, and is not retried by itself."""
    with caplog.at_level(logging.DEBUG):
        async with _harness(store) as h:
            other = await h.create("work other")
            broken = await h.create(kind)
            await h.reach(broken, TaskStatus.FAILED)

            assert (await store.get_task(other)).status is TaskStatus.RUNNING
            assert len(await store.list_attempts(broken)) == 1
            assert (await h.send(RetryTask(task_id=broken))).accepted

            async def failed_again() -> bool:
                """Check that the second attempt has ended."""
                attempts = await store.list_attempts(broken)
                return [a.status for a in attempts] == [AttemptStatus.FAILED] * 2

            await h.until(failed_again)
            assert not (await h.send(RetryTask(task_id=other))).accepted
    assert "secret-in-message" not in caplog.text


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("kind", "status"),
    [
        ("work", TaskStatus.FAILED),
        ("stubborn", TaskStatus.FAILED),
        ("zombie", TaskStatus.INTERRUPTED),
    ],
)
async def test_attempt_timeout(
    store: StateStore, kind: str, status: TaskStatus
) -> None:
    """A timeout fails the task once stopped, or interrupts it if unverified."""
    async with _harness(store, policy={"attempt_timeout_seconds": 0.01}) as h:
        await h.reach(await h.create(kind), status)


@pytest.mark.asyncio
async def test_retry_refused_when_budget_or_queue_is_used_up(
    store: StateStore,
) -> None:
    """Execution time adds up across attempts, and a retry needs a queue place."""
    now = NOW

    def clock() -> Any:
        """Return the adjustable time."""
        return now

    limits = {"max_concurrent_tasks": 1, "max_queued_tasks": 0}
    async with _harness(store, settings=limits, clock=clock) as h:
        failed = await h.create("crash")
        await h.reach(failed, TaskStatus.FAILED)
        await h.create("work")
        full = await h.send(RetryTask(task_id=failed))
        assert full.reason == "the task queue is full"

    budget = {"default_task_timeout_seconds": 1}
    async with _harness(store, settings=budget) as h:
        task_id = await h.create("crash budget")
        await h.reach(task_id, TaskStatus.FAILED)
        (attempt,) = await store.list_attempts(task_id)
        assert attempt.finished_at is not None
        spent = attempt.evolve(started_at=attempt.finished_at.replace(year=2025))
        async with store.transaction("test", CORRELATION) as tx:
            await tx._save_finished(spent)
        refused = await h.send(RetryTask(task_id=task_id))
        assert refused.reason == "the task's time budget is used up"


@pytest.mark.asyncio
async def test_storage_failure_does_not_kill_the_engine(
    store: StateStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If an end cannot be recorded, even after trying again, the task stays live
    until reconciled."""
    monkeypatch.setattr(orchestrator_module, "_RETRY_SECONDS", (0.01, 0.01))
    async with _harness(store) as h:
        task_id = await h.create("work")
        await h.running("work")
        with monkeypatch.context() as patch:

            def broken(*_args: object) -> Any:
                """Fail as a broken database would."""
                raise OSError("disk")

            patch.setattr(store, "transaction", broken)
            h.executor.release("work")
            await h.until(lambda: _is_idle(h))
        assert (await store.get_task(task_id)).status is TaskStatus.RUNNING

        await h.orchestrator.reconcile()
        task = await store.get_task(task_id)
        assert (task.status, task.active_attempt_id) == (TaskStatus.INTERRUPTED, None)


@pytest.mark.asyncio
async def test_one_unresolvable_task_does_not_block_the_others(
    store: StateStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A storage error while reconciling one task leaves the rest resolved."""
    first, _ = await start(store, executor_id="fake", title="work 1")
    second, _ = await start(store, executor_id="fake", title="work 2")
    real = store.get_attempt

    async def flaky(attempt_id: UUID) -> Any:
        """Fail for the first task only."""
        if attempt_id == first.active_attempt_id:
            raise OSError("disk")
        return await real(attempt_id)

    async with _harness(store) as h:
        monkeypatch.setattr(store, "get_attempt", flaky)
        await h.orchestrator.reconcile()

        assert (await store.get_task(first.id)).active_attempt_id is not None
        assert (await store.get_task(second.id)).active_attempt_id is None


@pytest.mark.asyncio
async def test_token_reports_cancellation() -> None:
    """An executor can poll the token or wait for it."""
    token = CancellationToken()
    assert not token.is_cancelled
    token.cancel()
    await token.wait()
    assert token.is_cancelled


# ---------------------------------------------------------------------------
# Permissions and emergency stop (R12.3, R14, P12)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_task_without_usable_grant_never_starts(store: StateStore) -> None:
    """A queued task whose permission is gone fails, instead of blocking the queue."""
    async with _harness(store, settings={"max_concurrent_tasks": 1}) as h:
        await h.create("work 1")
        queued = await h.create("work 2")
        async with store.transaction("test", CORRELATION) as tx:
            await h.orchestrator._permissions.revoke_grant(
                tx, await tx.get_task(queued)
            )
        h.executor.release("work 1")
        await h.until(lambda: _is_idle(h))

        assert (await store.get_task(queued)).status is TaskStatus.FAILED
        assert [task.title for task in h.executor.started] == ["work 1"]
        assert not (await h.send(RetryTask(task_id=queued))).accepted


@pytest.mark.asyncio
async def test_revoking_stops_the_execution(store: StateStore) -> None:
    """Revocation cancels the running task and blocks a retry of a failed one."""
    async with _harness(store) as h:
        running = await h.create("work")
        failed = await h.create("crash")
        await h.reach(failed, TaskStatus.FAILED)

        assert (await h.orchestrator.revoke_permission(running)).accepted
        await h.reach(running, TaskStatus.CANCELLED)
        assert not (await h.orchestrator.revoke_permission(failed)).accepted
        refused = await h.send(RetryTask(task_id=failed))
        assert refused.reason == "its permission has expired or was revoked"


@pytest.mark.asyncio
async def test_execution_does_not_outlive_its_grant(store: StateStore) -> None:
    """When the permission runs out, the execution is stopped."""
    template = GrantTemplate(lifetime_seconds=1)
    async with _harness(store, template=template) as h:
        task_id = await h.create("work")

        assert await h.reach(task_id, TaskStatus.FAILED)


@pytest.mark.asyncio
async def test_emergency_stop_blocks_and_stops(store: StateStore) -> None:
    """Everything stops, new work is refused, and only a reset allows more."""
    async with _harness(store, settings={"max_concurrent_tasks": 1}) as h:
        running = await h.create("work 1")
        queued = await h.create("work 2")
        await h.running("work 1")
        await h.orchestrator.emergency_stop()

        await h.reach(running, TaskStatus.CANCELLED)
        await h.reach(queued, TaskStatus.CANCELLED)
        refused = await h.send(CreateTask(title="work 3", objective="x"))
        assert refused.reason == "emergency stop is active"
        assert (await h.send(CancelAllTasks())).accepted

        await h.orchestrator._permissions.reset_emergency()
        await h.create("work 4")
        assert [task.title for task in h.executor.started] == ["work 1", "work 4"]


@pytest.mark.asyncio
async def test_a_slow_database_does_not_delay_the_stop(store: StateStore) -> None:
    """Work is told to stop within half a second, even if recording takes longer."""
    async with _harness(store) as h:
        await h.create("work 1")
        await h.running("work 1")
        real = h.orchestrator._permissions.engage_emergency
        let_go = asyncio.Event()

        async def slow() -> None:
            """Be a database that is busy."""
            await let_go.wait()
            await real()

        h.orchestrator._permissions.engage_emergency = slow  # type: ignore[method-assign]
        stopping = asyncio.ensure_future(h.orchestrator.emergency_stop())
        execution = next(iter(h.orchestrator._executions.values()))
        async with asyncio.timeout(2):
            await execution.token.wait()
        assert not stopping.done()
        let_go.set()
        await stopping


@pytest.mark.asyncio
async def test_nothing_starts_before_the_latch_is_noticed(store: StateStore) -> None:
    """A slot that frees up under an engaged latch is not filled."""
    async with _harness(store, settings={"max_concurrent_tasks": 1}) as h:
        await h.create("work 1")
        queued = await h.create("work 2")
        await h.orchestrator._permissions.engage_emergency()
        h.executor.release("work 1")
        await h.until(lambda: _is_idle(h))

        assert (await store.get_task(queued)).status is TaskStatus.QUEUED


@pytest.mark.asyncio
async def test_emergency_stop_from_another_process(
    store: StateStore, tmp_path: Path
) -> None:
    """A latch stored by ``voi emergency-stop`` is noticed, every time."""
    async with _harness(store) as h:
        watcher = asyncio.ensure_future(h.orchestrator.watch_emergency(0.005))
        other_store = await StateStore.open(tmp_path / "voi.sqlite3")
        other = PermissionEngine(other_store)
        try:
            for title in ("work 1", "work 2"):
                task_id = await h.create(title)
                await h.running(title)
                await other.engage_emergency()
                await h.reach(task_id, TaskStatus.CANCELLED)
                await other.reset_emergency()
                await asyncio.sleep(0.03)
        finally:
            watcher.cancel()
            await other_store.close()


@pytest.mark.asyncio
async def test_emergency_stop_works_when_the_database_fails(
    store: StateStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Executions stop and new work stays blocked even if nothing can be saved."""
    async with _harness(store) as h:
        await h.create("work")
        await h.running("work")
        with monkeypatch.context() as patch:

            def broken(*_args: object) -> Any:
                """Fail as a broken database would."""
                raise OSError("disk")

            patch.setattr(store, "transaction", broken)
            await h.orchestrator.emergency_stop()
            await h.running()
        refused = await h.send(CreateTask(title="work", objective="x"))
        assert refused.reason == "emergency stop is active"


@pytest.mark.asyncio
async def test_a_hiccup_is_not_an_emergency(
    store: StateStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An unreadable latch blocks and finally stops work, but presses no button."""
    async with _harness(store) as h:
        permissions = h.orchestrator._permissions
        watcher = asyncio.ensure_future(h.orchestrator.watch_emergency(0.002))
        await h.create("work 1")
        await h.running("work 1")
        with monkeypatch.context() as patch:

            async def broken(*_args: object) -> bool:
                """Fail as a busy database would."""
                raise OSError("disk")

            patch.setattr(permissions, "_latched", broken)
            refused = await h.send(CreateTask(title="work", objective="x"))
            assert refused.reason == "emergency stop is active"
            await h.running()  # Nobody could have stopped it, so it was stopped.
        assert not await permissions.emergency_engaged()
        await h.create("work 2")
        await h.running("work 2")
        watcher.cancel()


@pytest.mark.asyncio
async def test_task_without_its_executor_does_not_block_the_queue(
    store: StateStore,
) -> None:
    """Claude was switched off meanwhile: the job fails and can be retried later."""
    other = FakeExecutor()
    async with _harness(
        store,
        settings={"max_concurrent_tasks": 1},
        others={"other": ExecutorPolicy(other)},
    ) as h:
        await h.create("work 1")
        queued = await h.create("work 2", preferred_executor="other")
        del h.orchestrator._executors["other"]
        h.executor.release("work 1")
        await h.reach(queued, TaskStatus.FAILED)
        retry = await h.send(RetryTask(task_id=queued))
        assert "not available" in (retry.reason or "")
    assert other.started == []


@pytest.mark.asyncio
async def test_correcting_a_failed_task_starts_it_again(store: StateStore) -> None:
    """ "No, do it like this" after a failure means: try again like this."""
    async with _harness(store) as h:
        failed = await h.create("crash")
        await h.reach(failed, TaskStatus.FAILED)
        reply = await h.send(ModifyTask(task_id=failed, instruction="Gently"))
        assert (reply.accepted, reply.status) == (True, TaskStatus.QUEUED)
        await h.until(lambda: _is_idle(h))
        assert [task.revision for task in h.executor.started] == [1, 2]
        await h.orchestrator.revoke_permission(failed)
        refused = await h.send(ModifyTask(task_id=failed, instruction="x"))
        assert refused.reason == "its permission has expired or was revoked"


def test_a_clock_set_back_gives_no_extra_time() -> None:
    """An attempt that "ended before it began" took no time, not less than none."""
    task = make_task()
    attempt = make_attempt(task).evolve(
        status=AttemptStatus.FAILED, finished_at=NOW - timedelta(hours=1)
    )
    left = orchestrator_module._remaining_seconds(task, (attempt,))
    assert left == task.budget.max_duration_seconds


async def _is_idle(harness: Harness) -> bool:
    """Return whether the orchestrator has no executions or jobs left."""
    return not harness.orchestrator._executions and not harness.orchestrator._jobs


# ---------------------------------------------------------------------------
# Restart, shutdown and abandoned callers (R16)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_restart_never_replays(store: StateStore) -> None:
    """Live tasks of an earlier process become interrupted; queued ones start."""
    old, _ = await start(store, executor_id="fake", title="work old")
    unknown, _ = await start(store, executor_id="gone", title="work unknown")
    previous = Harness(store, settings={"max_concurrent_tasks": 2})
    queued = await store.get_task(await previous.create("work queued"))
    assert queued.status is TaskStatus.QUEUED
    async with _harness(store) as h:
        await h.orchestrator.reconcile()
        await h.running("work queued")

        verified = await store.get_task(old.id)
        unverified = await store.get_task(unknown.id)
        assert (verified.status, verified.active_attempt_id) == (
            TaskStatus.INTERRUPTED,
            None,
        )
        assert unverified.status is TaskStatus.INTERRUPTED
        assert unverified.active_attempt_id is not None
        assert (await store.get_task(queued.id)).status is TaskStatus.RUNNING


@pytest.mark.asyncio
async def test_shutdown_records_how_each_execution_ended(store: StateStore) -> None:
    """Stopped work is released, unverified work is kept, and nothing new starts."""
    h = Harness(store)
    stopped = await h.create("work 1")
    stuck = await h.create("zombie 2")
    await h.create("late 3")
    queued = await h.create("work 4")
    await h.running("work 1", "zombie 2", "late 3")

    async with asyncio.timeout(5):
        await h.orchestrator.shutdown()

    assert (await store.get_task(stopped)).active_attempt_id is None
    assert (await store.get_task(stuck)).active_attempt_id is not None
    statuses = {task.title: task.status for task in await store.list_tasks()}
    assert statuses == {
        "work 1": TaskStatus.INTERRUPTED,
        "zombie 2": TaskStatus.INTERRUPTED,
        "late 3": TaskStatus.INTERRUPTED,
        "work 4": TaskStatus.QUEUED,
    }
    assert queued not in {task.id for task in h.executor.started}
    refused = await h.send(CreateTask(title="work", objective="x"))
    assert refused.reason == "Voi is shutting down"


@pytest.mark.asyncio
async def test_shutdown_stops_work_when_the_database_fails(
    store: StateStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Executions are told to stop even if their state cannot be saved."""
    h = Harness(store)
    await h.create("work")
    await h.running("work")

    def broken(*_args: object) -> Any:
        """Fail as a broken database would."""
        raise OSError("disk")

    monkeypatch.setattr(store, "transaction", broken)
    with pytest.raises(OSError, match="disk"):
        await h.orchestrator.shutdown()

    assert h.executor.running == []


@pytest.mark.asyncio
async def test_abandoned_caller_does_not_abandon_the_command(
    store: StateStore,
) -> None:
    """If the voice session drops mid-request, the cancellation still happens."""
    async with _harness(store) as h:
        task_id = await h.create("work")
        await h.running("work")
        request = asyncio.ensure_future(h.send(CancelTask(task_id=task_id)))
        await asyncio.sleep(0)
        request.cancel()

        await h.reach(task_id, TaskStatus.CANCELLED)


# ---------------------------------------------------------------------------
# Random traces (P01, P02, P03, P07)
# ---------------------------------------------------------------------------

_STEPS = st.lists(
    st.tuples(
        st.sampled_from(
            ["create", "create", "cancel", "modify", "retry", "release", "all", "wait"]
        ),
        st.sampled_from(["work", "late", "stubborn", "crash", "wrong", "zombie"]),
        st.integers(min_value=0, max_value=7),
    ),
    min_size=5,
    max_size=25,
)


async def _run_trace(steps: list[tuple[str, str, int]]) -> None:
    """Apply random commands, then check that everything can be wound down."""
    with tempfile.TemporaryDirectory() as directory:
        store = await StateStore.open(Path(directory) / "db")
        h = Harness(store, settings={"max_concurrent_tasks": 2, "max_queued_tasks": 4})
        ids: list[UUID] = []
        titles: list[str] = []
        try:
            for action, kind, index in steps:
                if action == "create":
                    title = f"{kind} {len(ids)}"
                    made = await h.send(CreateTask(title=title, objective="x"))
                    if made.task_id is not None:
                        ids.append(made.task_id)
                        titles.append(title)
                elif action == "all":
                    await h.send(CancelAllTasks())
                elif action == "wait":
                    await asyncio.sleep(0.005)
                elif ids:
                    target = ids[index % len(ids)]
                    if action == "cancel":
                        await h.send(CancelTask(task_id=target))
                    elif action == "modify":
                        await h.send(ModifyTask(task_id=target, instruction="x"))
                    elif action == "retry":
                        await h.send(RetryTask(task_id=target))
                    else:
                        h.executor.release(titles[index % len(ids)])
                assert len(await store.list_live()) <= 2
                assert len(h.executor.running) <= 2

            h.executor.killable = True
            await h.send(CancelAllTasks())
            await h.until(lambda: _is_idle(h))
            await h.orchestrator.reconcile()
            await h.send(CancelAllTasks())
            await h.until(lambda: _is_idle(h))

            assert await store.list_unfinished() == ()
            assert await store.list_live() == ()
            assert h.executor.peak <= 2
            for task_id in ids:
                task = await store.get_task(task_id)
                attempts = await store.list_attempts(task_id)
                accepted = [a for a in attempts if a.status is AttemptStatus.SUCCEEDED]
                if task.status is TaskStatus.COMPLETED:
                    assert accepted[-1] == attempts[-1]
                    assert attempts[-1].task_revision == task.revision
        finally:
            await h.orchestrator.shutdown()
            await store.close()


@settings(max_examples=60, deadline=None)
@given(steps=_STEPS)
def test_random_commands_keep_invariants(steps: list[tuple[str, str, int]]) -> None:
    """Capacity holds throughout, and every task can always be wound down."""
    asyncio.run(_run_trace(steps))


def test_forced_stops_get_time_to_happen() -> None:
    """The orchestrator waits longer than the supervisor needs to force a stop.

    Otherwise it would give up just before the supervisor's SIGKILL, and a program
    that ignores SIGTERM would keep running and keep its place.
    """

    def default(function: Any, name: str) -> float:
        """Return a parameter's default."""
        value = inspect.signature(function).parameters[name].default
        assert isinstance(value, float)
        return value

    stop = supervisor.ProcessSupervisor.__init__
    needed = default(stop, "term_seconds") + default(stop, "kill_seconds")
    assert default(Orchestrator.__init__, "force_seconds") > needed + 1
