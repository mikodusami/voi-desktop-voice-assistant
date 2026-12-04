"""The task engine: accepts commands, runs tasks and stops them truthfully.

The database is the only source of task state. The orchestrator keeps in memory
just the executions that this process started, so that it can stop them.

Capacity is counted from stored tasks that still hold an attempt. Blocked,
cancelling and unverified executions therefore keep their slot (P01).

How an execution ends:

1. It returns a result, which the store applies only if still current (P03).
2. It is told to stop (cancel, redirect, timeout or shutdown), or it raises. If
   it does not return within the grace period, the executor must verify that it
   has stopped.
3. If that cannot be verified, the task becomes ``INTERRUPTED`` and keeps its
   attempt and capacity until :meth:`Orchestrator.reconcile` succeeds.

Nothing is retried automatically. A task runs again only after an explicit
retry command or a user's redirection.

:requirements: R05, R06, R16; properties P01, P02, P03 and P07.

.. seealso::

   ``docs/LLD.md`` section 2 and ADR-13, ADR-18.
"""

import asyncio
import json
import logging
import sqlite3
from collections import Counter
from collections.abc import Awaitable, Callable, Coroutine, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Final
from uuid import UUID, uuid4

from pydantic import JsonValue

from voi import config
from voi.core import models
from voi.memory import state_store
from voi.orchestration import executor
from voi.security import engine

__all__ = ["CommandResult", "Orchestrator", "cancel_task", "cancel_unfinished"]

_log = logging.getLogger(__name__)

_PRIORITY_ORDER: Final[dict[models.TaskPriority, int]] = {
    models.TaskPriority.URGENT: 0,
    models.TaskPriority.HIGH: 1,
    models.TaskPriority.NORMAL: 2,
    models.TaskPriority.LOW: 3,
}

_UNFINISHED: Final[frozenset[models.TaskStatus]] = frozenset(
    {
        models.TaskStatus.QUEUED,
        models.TaskStatus.RUNNING,
        models.TaskStatus.BLOCKED,
        models.TaskStatus.CANCELLING,
        models.TaskStatus.INTERRUPTED,
    }
)

_MAX_CONSTRAINTS: Final[int] = 50
_MOST_UNREADABLE: Final[int] = 8
_RECORD_SECONDS: Final[float] = 0.5
_RETRY_SECONDS: Final[tuple[float, ...]] = (0.2, 1.0, 5.0)
"""Pauses before recording an end again. A busy database is usually free again soon,
and until the end is recorded, the task keeps its place among the running ones."""
"""How long an emergency stop waits for the database before it stops work anyway."""


class CommandResult(models.Record):
    """The authoritative answer to a command, recorded for duplicates.

    :ivar accepted: Whether the request was carried out or started.
    :ivar status: The task's status when the command committed. A cancellation
        reports ``cancelling`` until the stop has been verified.
    :ivar reason: Why the request was refused.
    :ivar affected: Tasks changed by ``cancel_all``.
    """

    accepted: bool
    task_id: UUID | None = None
    status: models.TaskStatus | None = None
    reason: str | None = None
    affected: tuple[UUID, ...] = ()


@dataclass
class _Execution:
    """An attempt started by this process."""

    attempt: models.ExecutionAttempt
    policy: executor.ExecutorPolicy
    token: executor.CancellationToken = field(
        default_factory=executor.CancellationToken
    )


def _utc_now() -> datetime:
    """Return the current UTC time."""
    return datetime.now(UTC)


def _refuse(reason: str, task: models.Task | None = None) -> CommandResult:
    """Return a refusal, with the task's current status if it is known."""
    return CommandResult(
        accepted=False,
        task_id=task.id if task else None,
        status=task.status if task else None,
        reason=reason,
    )


def _accept(task: models.Task) -> CommandResult:
    """Return an acceptance that reports ``task``."""
    return CommandResult(accepted=True, task_id=task.id, status=task.status)


async def cancel_task(tx: state_store.Transaction, task: models.Task) -> CommandResult:
    """Cancel a task, or start cancelling it if an execution may be alive.

    :param tx: The command's transaction.
    :param task: The stored task.
    :returns: The answer.
    """
    if task.status not in _UNFINISHED:
        return _refuse(f"the task is already {task.status}", task)
    if task.status is models.TaskStatus.CANCELLING:
        if task.redirect_pending:
            task = await tx.update_task(task, redirect_pending=False)
        return _accept(task)
    if task.active_attempt_id is not None:
        if task.status is models.TaskStatus.INTERRUPTED:
            return _refuse("its execution has not been verified as stopped", task)
        return _accept(await tx.update_task(task, status=models.TaskStatus.CANCELLING))
    if task.status is not models.TaskStatus.QUEUED:
        task = await tx.update_task(task, status=models.TaskStatus.QUEUED)
    return _accept(await tx.update_task(task, status=models.TaskStatus.CANCELLED))


async def cancel_unfinished(tx: state_store.Transaction) -> CommandResult:
    """Cancel every unfinished task in one transaction.

    :param tx: The command's transaction.
    :returns: An acceptance listing the tasks that were changed. It is
        refused, with the same list, if an unverified execution remains.
    """
    affected: list[UUID] = []
    unverified = False
    for task in await tx.list_unfinished():
        result = await cancel_task(tx, task)
        if result.accepted:
            affected.append(task.id)
        else:
            unverified = True
    return CommandResult(
        accepted=not unverified,
        reason="some executions have not been verified as stopped"
        if unverified
        else None,
        affected=tuple(affected),
    )


class Orchestrator:
    """Owns task lifecycle.

    Call :meth:`reconcile` once at startup, before the first command, and
    :meth:`shutdown` before closing the store.

    :thread safety: Not thread-safe. Use it from the event loop's thread.
    """

    def __init__(
        self,
        store: state_store.StateStore,
        executors: Mapping[str, executor.ExecutorPolicy],
        default_executor: str,
        settings: config.OrchestrationSettings,
        permissions: engine.PermissionEngine,
        *,
        grace_seconds: float = 5.0,
        force_seconds: float = 6.0,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        """Create an orchestrator.

        :param store: The open state store.
        :param executors: Executors by ID.
        :param default_executor: Used when a request names none.
        :param settings: Capacity, queue and time limits.
        :param permissions: Issues each task's grant and holds the emergency
            latch.
        :param grace_seconds: How long an execution may take to stop by itself.
        :param force_seconds: How long a forced, verified stop may take. It must be
            longer than the process supervisor's polite wait plus its forced wait
            (2 + 2 seconds), or the waiting would end just before the forced stop
            and leave a stubborn program running.
        :param clock: Returns the current aware time; replaced in tests.
        :raises ValueError: If ``default_executor`` is not in ``executors``.
        """
        if default_executor not in executors:
            raise ValueError("default_executor is not registered")
        self._store = store
        self._executors = dict(executors)
        self._default_executor = default_executor
        self._settings = settings
        self._permissions = permissions
        self._grace = grace_seconds
        self._force = force_seconds
        self._clock = clock
        self._executions: dict[UUID, _Execution] = {}
        self._jobs: set[asyncio.Task[Any]] = set()
        self._closing = False

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    async def handle(self, command: models.Command) -> CommandResult:
        """Carry out a command at most once and return without waiting for work.

        If the caller is cancelled, a command that has begun still finishes.

        :param command: The command, whose ID is stable across redelivery.
        :returns: The answer, or the recorded answer for a duplicate.
        :raises voi.memory.state_store.CommandConflictError: If the ID was used
            for a different request.
        """
        if self._closing:
            return _refuse("Voi is shutting down")
        return await asyncio.shield(self._spawn(self._handle(command)))

    async def get_task(self, task_id: UUID) -> models.Task:
        """Return a task's committed state (R05.3).

        :param task_id: The task's identity.
        :returns: The stored task.
        :raises voi.memory.state_store.RecordNotFoundError: If it is unknown.
        """
        return await self._store.get_task(task_id)

    async def list_tasks(self, limit: int = 100) -> tuple[models.Task, ...]:
        """Return committed tasks, newest first.

        :param limit: Maximum number of tasks.
        :returns: The stored tasks.
        """
        return await self._store.list_tasks(limit=limit)

    async def reconcile(self) -> None:
        """Resolve executions that this process did not start.

        After a restart the database may say that a task is running. That is
        not evidence. Each such task is marked ``INTERRUPTED`` and its executor
        is asked to stop it and verify the stop. Nothing is run again (R16.2).
        Queued tasks, which were never left running, are then scheduled.

        It may be called again later to retry stops that could not be verified.
        """
        for task in await self._mark_interrupted(self._executions):
            policy = self._executors.get(task.executor_id or "")
            attempt_id = task.active_attempt_id
            if policy is None or attempt_id is None:
                continue
            try:
                if await self._verify_stopped(policy, attempt_id):
                    await self._settle(await self._store.get_attempt(attempt_id), None)
            except Exception as error:
                _log.error("attempt not reconciled: %s", type(error).__name__)
        await self._pump()

    async def revoke_permission(self, task_id: UUID) -> CommandResult:
        """Withdraw a task's authority and cancel it (R12.3).

        :param task_id: The task's identity.
        :returns: The result of the cancellation. The grant is revoked even if
            the task had already ended.
        :raises voi.memory.state_store.RecordNotFoundError: If it is unknown.
        """
        return await asyncio.shield(self._spawn(self._revoke(task_id)))

    async def _revoke(self, task_id: UUID) -> CommandResult:
        """Revoke and cancel in one transaction, then signal the execution."""
        async with self._store.transaction("orchestrator", uuid4()) as tx:
            task = await tx.get_task(task_id)
            await self._permissions.revoke_grant(tx, task)
            result = await cancel_task(tx, task)
        await self._signal_cancelling()
        await self._pump()
        return result

    async def emergency_stop(self) -> None:
        """Block all new work and stop every execution (R14.2).

        Works without any network. Executions are told to stop even if the
        database cannot be written. Only a local reset allows work again.
        """
        await asyncio.shield(self._spawn(self._emergency_stop()))

    async def _emergency_stop(self) -> None:
        """Engage the latch, cancel stored tasks and signal every execution.

        The database is written first, so that each job is recorded as cancelled. But a
        busy database can take seconds, and the stop must not wait for that: after
        ``_RECORD_SECONDS`` the executions are told anyway, and the writing goes on.
        """

        async def record() -> None:
            """Latch and cancel in the database."""
            await self._permissions.engage_emergency()
            async with self._store.transaction("emergency", uuid4()) as tx:
                await cancel_unfinished(tx)

        recording = asyncio.ensure_future(record())
        try:
            await asyncio.wait({recording}, timeout=_RECORD_SECONDS)
            for execution in self._executions.values():
                execution.token.cancel()
            await recording
        except Exception as error:
            _log.error("emergency stop not recorded: %s", type(error).__name__)
        finally:
            for execution in self._executions.values():
                execution.token.cancel()

    async def watch_emergency(self, interval_seconds: float = 0.25) -> None:
        """Stop everything whenever another process engages the latch.

        ``voi emergency-stop`` writes the latch to the database, so it needs
        neither the voice connection nor a reply from this process. Run this
        until shutdown.

        A latch that cannot be read is not a pressed button. New work is refused anyway
        while it cannot be read. If that goes on for a while, running work is told to
        stop too, but nothing is latched: when the database is back, Voi is back.

        :param interval_seconds: How often the latch is read.
        """
        handled = False
        unreadable = 0
        while True:
            engaged = await self._permissions.read_latch()
            unreadable = unreadable + 1 if engaged is None else 0
            if unreadable == _MOST_UNREADABLE:
                _log.error("the emergency latch stays unreadable; stopping work")
                for execution in self._executions.values():
                    execution.token.cancel()
            if engaged and not handled:
                await self.emergency_stop()
            if engaged is not None:
                handled = engaged
            await asyncio.sleep(interval_seconds)

    async def shutdown(self) -> None:
        """Refuse new work, stop every execution and record how each one ended.

        Returns after about the grace and force periods at most. Executions
        that could not be verified stay ``INTERRUPTED`` with their attempt.
        """
        self._closing = True
        try:
            await self._mark_interrupted(())
        finally:
            # Work must be told to stop even if the database has failed.
            for execution in self._executions.values():
                execution.token.cancel()
            while self._jobs:
                await asyncio.wait(self._jobs)

    # ------------------------------------------------------------------
    # Commands
    # ------------------------------------------------------------------

    async def _handle(self, command: models.Command) -> CommandResult:
        """Run one command, then signal stops and fill free capacity.

        :param command: The command.
        :returns: The recorded answer.
        """
        payload = command.payload

        async def apply(transaction: state_store.Transaction) -> dict[str, JsonValue]:
            """Dispatch on the payload type inside the command's transaction."""
            if not isinstance(
                payload, models.CancelTask | models.CancelAllTasks
            ) and await self._permissions.emergency_engaged(transaction):
                return _refuse("emergency stop is active").model_dump(mode="json")
            match payload:
                case models.CreateTask():
                    result = await self._create(transaction, payload)
                case models.ModifyTask():
                    result = await self._on_task(
                        transaction,
                        payload.task_id,
                        lambda task: self._modify(
                            transaction, task, payload.instruction
                        ),
                    )
                case models.CancelTask():
                    result = await self._on_task(
                        transaction,
                        payload.task_id,
                        lambda task: cancel_task(transaction, task),
                    )
                case models.RetryTask():
                    result = await self._on_task(
                        transaction,
                        payload.task_id,
                        lambda task: self._retry(transaction, task),
                    )
                case models.CancelAllTasks():
                    result = await cancel_unfinished(transaction)
            return result.model_dump(mode="json")

        outcome = await self._store.execute(command, apply)
        await self._signal_cancelling()
        await self._pump()
        return CommandResult.model_validate_json(json.dumps(outcome.response))

    async def _on_task(
        self,
        transaction: state_store.Transaction,
        task_id: UUID,
        action: Callable[[models.Task], Awaitable[CommandResult]],
    ) -> CommandResult:
        """Apply ``action`` to a task, refusing an unknown one.

        :param transaction: The command's transaction.
        :param task_id: The task's identity.
        :param action: What to do with the stored task.
        :returns: The answer.
        """
        try:
            task = await transaction.get_task(task_id)
        except state_store.RecordNotFoundError:
            return _refuse("no such task")
        return await action(task)

    async def _create(
        self, tx: state_store.Transaction, payload: models.CreateTask
    ) -> CommandResult:
        """Queue a new task, or refuse it if the executor or capacity is missing.

        :param tx: The command's transaction.
        :param payload: The request.
        :returns: The answer.
        """
        executor_id = payload.preferred_executor or self._default_executor
        if executor_id not in self._executors:
            return _refuse("no such executor")
        if not await self._has_room(tx):
            return _refuse("the task queue is full")
        now = self._clock()
        try:
            grant = self._permissions.new_grant(
                uuid4(),
                payload.folder,
                self._executors[executor_id].allowance,
                payload.sites,
            )
        except ValueError as error:
            return _refuse(str(error))
        task = await tx.add_task(
            models.Task(
                id=grant.task_id,
                permission_grant_id=grant.id,
                title=payload.title,
                objective=payload.objective,
                constraints=payload.constraints,
                priority=payload.priority,
                executor_id=executor_id,
                folder=payload.folder,
                context=payload.context,
                continues=payload.continues,
                needs=payload.needs,
                sites=payload.sites,
                input_tasks=payload.input_tasks,
                budget=models.ExecutionBudget(
                    max_duration_seconds=self._settings.default_task_timeout_seconds,
                    max_tool_calls=self._executors[executor_id].max_tool_calls or 50,
                ),
                created_at=now,
                updated_at=now,
            )
        )
        await self._permissions.add_grant(tx, grant)
        return _accept(task)

    async def _modify(
        self, tx: state_store.Transaction, task: models.Task, instruction: str
    ) -> CommandResult:
        """Add an instruction as a new revision, restarting a live execution.

        The original objective is kept and the instruction is added to its
        constraints. A live task moves to ``CANCELLING`` with a pending
        redirect; the new revision is queued once the stop is verified. A failed
        task is queued again, under the same conditions as a retry.

        :param tx: The command's transaction.
        :param task: The stored task.
        :param instruction: The user's correction.
        :returns: The answer.
        """
        if task.status not in _UNFINISHED | {models.TaskStatus.FAILED}:
            return _refuse(f"the task is already {task.status}", task)
        if task.status is models.TaskStatus.CANCELLING and not task.redirect_pending:
            return _refuse("the task is being cancelled", task)
        if len(task.constraints) >= _MAX_CONSTRAINTS:
            return _refuse("the task has too many instructions", task)
        changes: dict[str, Any] = {
            "constraints": (*task.constraints, instruction),
            "revision": task.revision + 1,
        }
        if task.active_attempt_id and task.status in {
            models.TaskStatus.RUNNING,
            models.TaskStatus.BLOCKED,
        }:
            changes |= {
                "status": models.TaskStatus.CANCELLING,
                "redirect_pending": True,
            }
        elif task.status is models.TaskStatus.FAILED:
            if (reason := await self._no_restart(tx, task)) is not None:
                return _refuse(reason, task)
            changes["status"] = models.TaskStatus.QUEUED
        return _accept(await tx.update_task(task, **changes))

    async def _retry(
        self, tx: state_store.Transaction, task: models.Task
    ) -> CommandResult:
        """Queue a failed or interrupted task again at the user's request.

        :param tx: The command's transaction.
        :param task: The stored task.
        :returns: The answer.
        """
        if task.status not in {models.TaskStatus.FAILED, models.TaskStatus.INTERRUPTED}:
            return _refuse(f"a {task.status} task cannot be retried", task)
        if task.active_attempt_id is not None:
            return _refuse("its execution has not been verified as stopped", task)
        if (reason := await self._no_restart(tx, task)) is not None:
            return _refuse(reason, task)
        return _accept(await tx.update_task(task, status=models.TaskStatus.QUEUED))

    async def _no_restart(
        self, tx: state_store.Transaction, task: models.Task
    ) -> str | None:
        """Return why a task that has ended cannot be queued again, or ``None``."""
        if task.executor_id not in self._executors:
            return "whoever did this kind of work is not available now"
        if await self._permissions.grant_seconds_left(tx, task) <= 0:
            return "its permission has expired or was revoked"
        if _remaining_seconds(task, await tx.list_attempts(task.id)) <= 0:
            return "the task's time budget is used up"
        if not await self._has_room(tx):
            return "the task queue is full"
        return None

    async def _has_room(self, tx: state_store.Transaction) -> bool:
        """Return whether one more task can start now or wait in the queue.

        :param tx: The command's transaction.
        :returns: ``True`` if the task may be accepted.
        """
        free = self._settings.max_concurrent_tasks - len(await tx.list_live())
        queued = len(await tx.list_queue())
        return queued < max(free, 0) + self._settings.max_queued_tasks

    # ------------------------------------------------------------------
    # Scheduling and execution
    # ------------------------------------------------------------------

    async def _pump(self) -> None:
        """Start queued tasks until capacity or the queue runs out.

        A storage failure is logged, not raised: the command or execution that
        triggered the call has already committed.
        """
        try:
            while (started := await self._start_next()) is not None:
                self._spawn(self._run(*started))
        except Exception as error:
            _log.error("scheduling failed: %s", type(error).__name__)

    def _group(self, executor_id: str | None) -> str | None:
        """Return the name under which an executor's live attempts are counted."""
        policy = self._executors.get(executor_id or "")
        return (policy.counts_as if policy else None) or executor_id

    async def _start_next(self) -> tuple[_Execution, models.Task, float] | None:
        """Move the best eligible task to ``RUNNING``.

        Capacity is checked in the transaction that starts the attempt, so
        concurrent calls cannot exceed it (P01). A task whose executor is busy
        or missing does not hold back the tasks behind it.

        :returns: The execution, its task and its time limit in seconds, or
            ``None`` if nothing can start.
        """
        async with self._store.transaction("orchestrator", uuid4()) as tx:
            live = await tx.list_live()
            if self._closing or len(live) >= self._settings.max_concurrent_tasks:
                return None
            if await self._permissions.emergency_engaged(tx):
                return None
            in_use = Counter(self._group(task.executor_id) for task in live)
            queue = sorted(
                await tx.list_queue(), key=lambda task: _PRIORITY_ORDER[task.priority]
            )
            for task in queue:
                policy = self._executors.get(task.executor_id or "")
                if (
                    policy is not None
                    and policy.max_concurrent is not None
                    and in_use[self._group(task.executor_id)] >= policy.max_concurrent
                ):
                    continue
                authority = await self._permissions.grant_seconds_left(tx, task)
                previous = await tx.list_attempts(task.id)
                attempt = models.ExecutionAttempt(
                    id=uuid4(),
                    task_id=task.id,
                    task_revision=task.revision,
                    attempt_number=len(previous) + 1,
                    executor_id=task.executor_id or "",
                    started_at=self._clock(),
                )
                running = await tx.start_attempt(task, attempt)
                if (
                    policy is not None
                    and authority > 0
                    and _remaining_seconds(task, previous) > 0
                ):
                    break
                # It can never start: out of time, its permission is gone, or nobody
                # does this kind of work now. Waiting would block a place in the queue
                # for ever. Failing is legal only for a running task, so it "runs" for
                # zero seconds on paper and no executor is ever called. The user can
                # retry it.
                await tx.finish_attempt(attempt.id, models.AttemptStatus.FAILED)
                await tx.update_task(
                    running, status=models.TaskStatus.FAILED, active_attempt_id=None
                )
            else:
                return None
        # No await since COMMIT: nobody can cancel the task before it is listed.
        execution = _Execution(attempt, policy)
        self._executions[attempt.id] = execution
        # An execution must not outlive the permission it runs under (R12.3).
        limit = min(_remaining_seconds(task, previous), authority)
        if policy.attempt_timeout_seconds is not None:
            limit = min(limit, policy.attempt_timeout_seconds)
        return execution, running, max(limit, 0.0)

    async def _run(
        self, execution: _Execution, task: models.Task, limit: float
    ) -> None:
        """Perform an attempt, record how it ended and free its capacity.

        An error here affects this task only (P07).

        :param execution: The execution to run.
        :param task: The running task.
        :param limit: Time limit in seconds.
        """
        attempt = execution.attempt
        try:
            ended, result = await self._execute(execution, task, limit)
            if not ended:
                await self._mark_unverified(attempt)
                return
            await self._record_end(attempt, result)
        except Exception as error:
            _log.error("attempt not recorded: %s", type(error).__name__)
        finally:
            del self._executions[attempt.id]
            await self._pump()

    async def _execute(
        self, execution: _Execution, task: models.Task, limit: float
    ) -> tuple[bool, models.ExecutionResult | None]:
        """Run the executor and, when needed, stop it and verify the stop.

        :param execution: The execution to run.
        :param task: The running task.
        :param limit: Time limit in seconds.
        :returns: ``(ended, result)``. ``ended`` is ``True`` only if the
            execution has verifiably ended.
        """
        attempt, token = execution.attempt, execution.token
        work = asyncio.ensure_future(
            execution.policy.executor.execute(task, attempt, token)
        )
        stop = asyncio.ensure_future(token.wait())
        await asyncio.wait(
            {work, stop}, timeout=limit, return_when=asyncio.FIRST_COMPLETED
        )
        if not work.done():
            token.cancel()
            await asyncio.wait({work}, timeout=self._grace)
        stop.cancel()
        if (result := _result_of(work)) is not None:
            return True, result

        verified = await self._verify_stopped(execution.policy, attempt.id)
        if not work.done():
            work.cancel()
            await asyncio.wait({work}, timeout=self._force)
        result = _result_of(work)
        return result is not None or (verified and work.done()), result

    async def _verify_stopped(
        self, policy: executor.ExecutorPolicy, attempt_id: UUID
    ) -> bool:
        """Ask an executor to force a stop, treating any doubt as "not stopped".

        :param policy: The executor.
        :param attempt_id: The attempt to stop.
        :returns: Whether the executor verified the stop in time.
        """
        check = asyncio.ensure_future(policy.executor.interrupt(attempt_id))
        await asyncio.wait({check}, timeout=self._force)
        if not check.done():
            check.cancel()
            return False
        if check.cancelled() or check.exception() is not None:
            return False
        return check.result() is True

    # ------------------------------------------------------------------
    # Recording how executions end
    # ------------------------------------------------------------------

    async def _record_end(
        self, attempt: models.ExecutionAttempt, result: models.ExecutionResult | None
    ) -> None:
        """Record a verified end, waiting out a busy database for a while.

        A result that cannot be stored for another reason is dropped, and the end is
        recorded without it: the stop is still a fact. If the end can never be
        recorded, the next ``reconcile`` finds the task and frees its place.

        :param attempt: The attempt, which has verifiably ended.
        :param result: What it reported, if anything.
        """
        for pause in (*_RETRY_SECONDS, None):
            try:
                try:
                    await self._settle(attempt, result)
                except sqlite3.Error:
                    raise  # Busy or broken. The result may be fine.
                except Exception as error:
                    if result is None:
                        raise
                    _log.error("result rejected: %s", type(error).__name__)
                    await self._settle(attempt, None)
                return
            except Exception as error:
                if pause is None:
                    raise
                _log.warning("end not recorded yet: %s", type(error).__name__)
                await asyncio.sleep(pause)

    async def _settle(
        self, attempt: models.ExecutionAttempt, result: models.ExecutionResult | None
    ) -> None:
        """Record a verified end and move the task to where it belongs.

        The committed state decides races: if a cancellation committed first, a
        late success is kept as history and the task is still cancelled.

        :param attempt: The attempt, which has verifiably ended.
        :param result: What it reported, if anything.
        """
        async with self._store.transaction("orchestrator", uuid4()) as tx:
            if result is not None:
                if result.attempt_id != attempt.id:
                    raise ValueError("the executor returned another attempt's result")
                if await tx.record_result(result) is state_store.ResultOutcome.ACCEPTED:
                    return
            task = await tx.get_task(attempt.task_id)
            if result is None:
                await tx.finish_attempt(
                    attempt.id,
                    {
                        models.TaskStatus.CANCELLING: models.AttemptStatus.CANCELLED,
                        models.TaskStatus.INTERRUPTED: models.AttemptStatus.INTERRUPTED,
                    }.get(task.status, models.AttemptStatus.FAILED),
                )
            if task.status is models.TaskStatus.INTERRUPTED:
                await tx.update_task(task, active_attempt_id=None)
            elif task.status is not models.TaskStatus.CANCELLING:
                await tx.update_task(
                    task, status=models.TaskStatus.FAILED, active_attempt_id=None
                )
            elif task.redirect_pending:
                task = await tx.update_task(
                    task,
                    status=models.TaskStatus.INTERRUPTED,
                    active_attempt_id=None,
                    redirect_pending=False,
                )
                await tx.update_task(task, status=models.TaskStatus.QUEUED)
            else:
                await tx.update_task(
                    task, status=models.TaskStatus.CANCELLED, active_attempt_id=None
                )

    async def _mark_unverified(self, attempt: models.ExecutionAttempt) -> None:
        """Record that an execution could not be verified as stopped.

        :param attempt: The attempt, which keeps its capacity.
        """
        async with self._store.transaction("orchestrator", uuid4()) as tx:
            task = await tx.get_task(attempt.task_id)
            if task.status is not models.TaskStatus.INTERRUPTED:
                await tx.update_task(
                    task, status=models.TaskStatus.INTERRUPTED, redirect_pending=False
                )

    async def _mark_interrupted(self, except_attempts: Any) -> tuple[models.Task, ...]:
        """Mark live tasks ``INTERRUPTED``, apart from some attempts.

        :param except_attempts: A container of attempt IDs to leave alone.
        :returns: Every live task not excluded, as stored afterwards.
        """
        marked: list[models.Task] = []
        async with self._store.transaction("orchestrator", uuid4()) as tx:
            for task in await tx.list_live():
                if task.active_attempt_id in except_attempts:
                    continue
                if task.status is not models.TaskStatus.INTERRUPTED:
                    task = await tx.update_task(
                        task,
                        status=models.TaskStatus.INTERRUPTED,
                        redirect_pending=False,
                    )
                marked.append(task)
        return tuple(marked)

    async def _signal_cancelling(self) -> None:
        """Tell this process's executions to stop if their task is cancelling."""
        for task in await self._store.list_live():
            execution = self._executions.get(task.active_attempt_id or UUID(int=0))
            if execution and task.status is models.TaskStatus.CANCELLING:
                execution.token.cancel()

    def _spawn[T](self, work: Coroutine[Any, Any, T]) -> asyncio.Task[T]:
        """Start ``work`` and keep it referenced until it ends.

        :param work: The coroutine to run.
        :returns: Its task.
        """
        job = asyncio.create_task(work)
        self._jobs.add(job)
        job.add_done_callback(self._jobs.discard)
        return job


def _result_of(
    work: asyncio.Future[models.ExecutionResult],
) -> models.ExecutionResult | None:
    """Return a finished execution's result, or ``None`` if it has none.

    :param work: The executor's future.
    :returns: The result if it returned one; ``None`` if it is still running,
        raised or was cancelled.
    """
    if not work.done() or work.cancelled():
        return None
    if (error := work.exception()) is not None:
        # The message may contain user content or credentials.
        _log.error("executor raised %s", type(error).__name__)
        return None
    result = work.result()
    return result if isinstance(result, models.ExecutionResult) else None


def _remaining_seconds(
    task: models.Task, attempts: tuple[models.ExecutionAttempt, ...]
) -> float:
    """Return how much of a task's time budget its attempts have left.

    Only execution time counts, not time spent queued or interrupted.

    :param task: The task.
    :param attempts: Its finished attempts.
    :returns: Seconds left; negative if the budget is overspent.
    """
    used = sum(
        (
            # The clock can be set back meanwhile. That must not add time.
            max(attempt.finished_at - attempt.started_at, timedelta())
            for attempt in attempts
            if attempt.finished_at is not None
        ),
        timedelta(),
    )
    return task.budget.max_duration_seconds - used.total_seconds()
