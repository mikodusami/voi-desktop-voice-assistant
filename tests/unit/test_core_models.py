"""Unit tests for :mod:`voi.core.models`.

They cover Voi's own invariants, not Pydantic's field validation.

:requirements: R05, R06, R16; properties P02 and P04.
"""

from datetime import UTC, datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from voi.core.models import (
    Artifact,
    AttemptStatus,
    CancelTask,
    Command,
    CommandSource,
    CreateTask,
    ExecutionAttempt,
    ExecutionResult,
    Task,
    TaskStatus,
)

_NOW = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)
_ID = UUID(int=1)


def _task(**changes: Any) -> Task:
    """Return a queued task with ``changes`` applied."""
    data: dict[str, Any] = {
        "id": _ID,
        "title": "Research",
        "objective": "Compare speech models",
        "created_at": _NOW,
        "updated_at": _NOW,
    }
    return Task(**(data | changes))


def _result(**changes: Any) -> ExecutionResult:
    """Return a successful result with ``changes`` applied."""
    data: dict[str, Any] = {
        "task_id": _ID,
        "attempt_id": UUID(int=2),
        "revision": 1,
        "success": True,
        "summary": "Done",
        "finished_at": _NOW,
    }
    return ExecutionResult(**(data | changes))


def _attempt(**changes: Any) -> ExecutionAttempt:
    """Return a running attempt with ``changes`` applied."""
    data: dict[str, Any] = {
        "id": UUID(int=2),
        "task_id": _ID,
        "task_revision": 1,
        "attempt_number": 1,
        "executor_id": "fake",
        "started_at": _NOW,
    }
    return ExecutionAttempt(**(data | changes))


def _command(payload: CreateTask | CancelTask, **changes: Any) -> Command:
    """Return a CLI command carrying ``payload``."""
    data: dict[str, Any] = {
        "id": _ID,
        "correlation_id": UUID(int=3),
        "source": CommandSource.CLI,
        "payload": payload,
        "created_at": _NOW,
    }
    return Command(**(data | changes))


def test_evolve_revalidates() -> None:
    """A changed copy is checked again, so it cannot become inconsistent."""
    task = _task()

    assert task.evolve(title="New").title == "New"
    assert task.title == "Research"
    with pytest.raises(ValidationError, match="requires an active attempt"):
        task.evolve(status=TaskStatus.RUNNING)
    with pytest.raises(ValidationError):
        task.evolve(statuss=TaskStatus.RUNNING)


@pytest.mark.parametrize("status", list(TaskStatus))
def test_active_attempt_matches_status(status: TaskStatus) -> None:
    """A task cannot look finished while execution may be alive, nor run without one."""
    needs = status in {TaskStatus.RUNNING, TaskStatus.CANCELLING}
    may_have = needs or status in {TaskStatus.BLOCKED, TaskStatus.INTERRUPTED}
    extra = {"completed_at": _NOW} if status is TaskStatus.COMPLETED else {}

    for active, valid in ((None, not needs), (uuid4(), may_have)):
        if valid:
            assert _task(status=status, active_attempt_id=active, **extra)
        else:
            with pytest.raises(ValidationError, match="active attempt"):
                _task(status=status, active_attempt_id=active, **extra)


def test_completed_at_only_when_completed() -> None:
    """The completion time exists exactly for completed tasks."""
    with pytest.raises(ValidationError, match="completed_at"):
        _task(status=TaskStatus.COMPLETED)
    with pytest.raises(ValidationError, match="completed_at"):
        _task(completed_at=_NOW)


def test_terminal_task_cannot_have_pending_redirect() -> None:
    """A finished task has nothing left to redirect."""
    with pytest.raises(ValidationError, match="pending redirect"):
        _task(status=TaskStatus.CANCELLED, redirect_pending=True)


def test_timestamps_are_utc_and_ordered() -> None:
    """Aware times convert to UTC; naive or backwards times are rejected."""
    eastern = _NOW.astimezone(timezone(timedelta(hours=-5)))

    assert _task(created_at=eastern).created_at.utcoffset() == timedelta(0)
    with pytest.raises(ValidationError):
        _task(created_at=_NOW.replace(tzinfo=None))
    with pytest.raises(ValidationError, match="precedes"):
        _task(updated_at=_NOW - timedelta(seconds=1))


def test_result_error_matches_success() -> None:
    """A failure explains itself, and a success carries no error."""
    assert _result(success=False, error="boom").error == "boom"
    with pytest.raises(ValidationError, match="error"):
        _result(success=False)
    with pytest.raises(ValidationError, match="error"):
        _result(error="boom")


@pytest.mark.parametrize("field", ["task_id", "attempt_id"])
def test_result_rejects_foreign_artifact(field: str) -> None:
    """An artifact cannot be credited to another task or attempt."""
    data: dict[str, Any] = {
        "id": uuid4(),
        "task_id": _ID,
        "attempt_id": UUID(int=2),
        "name": "report",
        "path": "report.md",
        "media_type": "text/markdown",
        "created_at": _NOW,
    }

    assert _result(artifacts=(Artifact(**data),)).artifacts
    with pytest.raises(ValidationError, match="another task or attempt"):
        _result(artifacts=(Artifact(**(data | {field: uuid4()})),))


def test_attempt_consistency() -> None:
    """Finish time and result exist only once the attempt has ended."""
    done = {"status": AttemptStatus.SUCCEEDED, "finished_at": _NOW}

    assert _attempt(**done, result=_result()).result == _result()
    with pytest.raises(ValidationError, match="finished_at"):
        _attempt(finished_at=_NOW)
    with pytest.raises(ValidationError, match="finished_at"):
        _attempt(status=AttemptStatus.FAILED)
    with pytest.raises(ValidationError, match="running attempt"):
        _attempt(result=_result())
    with pytest.raises(ValidationError, match="another attempt"):
        _attempt(**done, result=_result(attempt_id=uuid4()))


def test_request_hash_ignores_delivery_details() -> None:
    """Redelivery hashes the same; a different request does not (P04)."""
    payload = CreateTask(title="a", objective="b")
    original = _command(payload).request_hash()
    later = _NOW + timedelta(seconds=5)

    assert (
        _command(payload, correlation_id=uuid4(), created_at=later).request_hash()
        == original
    )
    assert _command(CreateTask(title="a", objective="c")).request_hash() != original
    assert _command(payload, source=CommandSource.VOICE).request_hash() != original


@pytest.mark.parametrize(
    "extra",
    ["id", "status", "permission_grant_id", "revision", "budget", "executor_id"],
)
def test_payload_cannot_set_trusted_fields(extra: str) -> None:
    """A model-proposed payload cannot assign identity, state or permissions."""
    with pytest.raises(ValidationError, match="Extra inputs"):
        CreateTask.model_validate({"title": "a", "objective": "b", extra: "x"})


def test_command_round_trips_and_selects_payload_by_type() -> None:
    """JSON keeps the payload type, and an unknown type is rejected."""
    command = _command(CancelTask(task_id=_ID))

    assert Command.model_validate_json(command.model_dump_json()) == command
    with pytest.raises(ValidationError):
        Command.model_validate_json(
            command.model_dump_json().replace("cancel_task", "run_shell")
        )
