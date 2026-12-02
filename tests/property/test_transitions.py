"""Tests for :mod:`voi.core.transitions` (property P02).

The expected table is written out again from ``docs/LLD.md`` section 2, so a
mistaken edit to the source table fails here.
"""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from hypothesis import given
from hypothesis import strategies as st

from voi.core.models import Task, TaskStatus
from voi.core.transitions import (
    ALLOWED_TRANSITIONS,
    IllegalTransitionError,
    check_update,
)

_NOW = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)
_ATTEMPT = UUID(int=2)

_EXPECTED = {
    "queued": "running cancelled",
    "running": "blocked completed failed cancelling interrupted",
    "blocked": "running queued cancelling failed interrupted",
    "cancelling": "cancelled interrupted",
    "failed": "queued",
    "interrupted": "queued",
    "completed": "",
    "cancelled": "",
}


def _task(status: TaskStatus, **changes: Any) -> Task:
    """Return a consistent task in ``status``."""
    active = status in {
        TaskStatus.RUNNING,
        TaskStatus.CANCELLING,
        TaskStatus.BLOCKED,
        TaskStatus.INTERRUPTED,
    }
    data: dict[str, Any] = {
        "id": UUID(int=1),
        "title": "t",
        "objective": "o",
        "status": status,
        "active_attempt_id": _ATTEMPT if active else None,
        "completed_at": _NOW if status is TaskStatus.COMPLETED else None,
        "created_at": _NOW,
        "updated_at": _NOW,
    }
    return Task(**(data | changes))


def test_table_matches_specification() -> None:
    """The table is exactly the LLD's list and covers every status."""
    actual = {
        str(old): {str(new) for new in allowed}
        for old, allowed in ALLOWED_TRANSITIONS.items()
    }

    assert actual == {old: set(new.split()) for old, new in _EXPECTED.items()}
    assert set(ALLOWED_TRANSITIONS) == set(TaskStatus)


@given(old=st.sampled_from(TaskStatus), new=st.sampled_from(TaskStatus))
def test_only_listed_status_changes_pass(old: TaskStatus, new: TaskStatus) -> None:
    """Any pair not in the table is refused; terminal tasks never change."""
    legal = str(new) in _EXPECTED[str(old)].split() or (
        old is new and bool(_EXPECTED[str(old)])
    )

    if legal:
        check_update(_task(old), _task(new))
    else:
        with pytest.raises(IllegalTransitionError):
            check_update(_task(old), _task(new))


@pytest.mark.parametrize(
    ("changes", "legal"),
    [
        ({"objective": "new", "revision": 2}, True),
        ({"constraints": ("only open source",), "revision": 2}, True),
        ({"objective": "new"}, False),
        ({"revision": 2}, False),
        ({"objective": "new", "revision": 3}, False),
        ({"id": uuid4()}, False),
        ({"active_attempt_id": uuid4()}, False),
        ({"redirect_pending": True}, True),
    ],
)
def test_changes_within_running(changes: dict[str, Any], legal: bool) -> None:
    """Objective and revision move together; identity and attempt are fixed."""
    old = _task(TaskStatus.RUNNING)

    if legal:
        check_update(old, _task(TaskStatus.RUNNING, **changes))
    else:
        with pytest.raises(IllegalTransitionError):
            check_update(old, _task(TaskStatus.RUNNING, **changes))


def test_redirect_cannot_end_as_cancelled() -> None:
    """Stopping the old attempt of a redirected task must not cancel the task."""
    old = _task(TaskStatus.CANCELLING, redirect_pending=True)

    with pytest.raises(IllegalTransitionError, match="redirected"):
        check_update(old, _task(TaskStatus.CANCELLED))
    check_update(old, _task(TaskStatus.INTERRUPTED, redirect_pending=True))
