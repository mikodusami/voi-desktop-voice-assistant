"""Builders shared by the state-store and event-bus tests."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from voi.core.models import ExecutionAttempt, ExecutionResult, Task
from voi.memory.state_store import StateStore

NOW = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)
CORRELATION = UUID(int=99)


def make_task(**changes: Any) -> Task:
    """Return a new queued task."""
    data: dict[str, Any] = {
        "id": uuid4(),
        "title": "Research",
        "objective": "Compare speech models",
        "created_at": NOW,
        "updated_at": NOW,
    }
    return Task(**(data | changes))


def make_attempt(task: Task, number: int = 1) -> ExecutionAttempt:
    """Return a running attempt for the task's current revision."""
    return ExecutionAttempt(
        id=uuid4(),
        task_id=task.id,
        task_revision=task.revision,
        attempt_number=number,
        executor_id="fake",
        started_at=NOW,
    )


def make_result(
    attempt: ExecutionAttempt, *, success: bool = True, **changes: Any
) -> ExecutionResult:
    """Return the result an executor would report for ``attempt``."""
    data: dict[str, Any] = {
        "task_id": attempt.task_id,
        "attempt_id": attempt.id,
        "revision": attempt.task_revision,
        "success": success,
        "summary": "Finished",
        "error": None if success else "boom",
        "finished_at": NOW,
    }
    return ExecutionResult(**(data | changes))


async def start(store: StateStore, **changes: Any) -> tuple[Task, ExecutionAttempt]:
    """Store a task, start its first attempt and return both."""
    task = make_task(**changes)
    attempt = make_attempt(task)
    async with store.transaction("test", CORRELATION) as tx:
        task = await tx.start_attempt(await tx.add_task(task), attempt)
    return task, attempt
