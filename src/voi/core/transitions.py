"""Rules for changing a task. Pure functions with no I/O.

The state store applies :func:`check_update` to every stored change, so no
caller can commit an illegal one (P02).

:requirements: R05, R06, R16; property P02.

.. seealso::

   ``docs/LLD.md`` section 2 (transition list and redirection).
"""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from voi.core import models

__all__ = ["ALLOWED_TRANSITIONS", "IllegalTransitionError", "check_update"]

ALLOWED_TRANSITIONS: Final[Mapping[models.TaskStatus, frozenset[models.TaskStatus]]] = (
    MappingProxyType(
        {
            models.TaskStatus.QUEUED: frozenset(
                {models.TaskStatus.RUNNING, models.TaskStatus.CANCELLED}
            ),
            models.TaskStatus.RUNNING: frozenset(
                {
                    models.TaskStatus.BLOCKED,
                    models.TaskStatus.COMPLETED,
                    models.TaskStatus.FAILED,
                    models.TaskStatus.CANCELLING,
                    models.TaskStatus.INTERRUPTED,
                }
            ),
            models.TaskStatus.BLOCKED: frozenset(
                {
                    models.TaskStatus.RUNNING,
                    models.TaskStatus.QUEUED,
                    models.TaskStatus.CANCELLING,
                    models.TaskStatus.FAILED,
                    models.TaskStatus.INTERRUPTED,
                }
            ),
            models.TaskStatus.CANCELLING: frozenset(
                {models.TaskStatus.CANCELLED, models.TaskStatus.INTERRUPTED}
            ),
            models.TaskStatus.FAILED: frozenset({models.TaskStatus.QUEUED}),
            models.TaskStatus.INTERRUPTED: frozenset({models.TaskStatus.QUEUED}),
            models.TaskStatus.COMPLETED: frozenset(),
            models.TaskStatus.CANCELLED: frozenset(),
        }
    )
)
"""Every legal status change (``docs/LLD.md`` section 2)."""


class IllegalTransitionError(Exception):
    """A requested change breaks the task lifecycle rules."""


def check_update(old: models.Task, new: models.Task) -> None:
    """Raise unless ``new`` is a legal successor of ``old``.

    Whether an attempt has really ended is not visible here; the state store
    checks that against the attempt record.

    :param old: The stored task.
    :param new: The proposed task.
    :raises IllegalTransitionError: If the identity changes, the task is
        terminal, the status change is not allowed, a pending redirect would
        end as cancelled, the objective and revision do not change together,
        or an attempt is attached other than by starting a queued task.
    """
    if (
        old.id,
        old.created_at,
        old.folder,
        old.context,
        old.continues,
        old.needs,
        old.sites,
        old.permission_grant_id,
        old.executor_id,
        old.budget,
    ) != (
        new.id,
        new.created_at,
        new.folder,
        new.context,
        new.continues,
        new.needs,
        new.sites,
        new.permission_grant_id,
        new.executor_id,
        new.budget,
    ):
        raise IllegalTransitionError("a task's identity cannot change")
    allowed = ALLOWED_TRANSITIONS[old.status]
    if not allowed:
        raise IllegalTransitionError(f"a {old.status} task cannot change")
    if new.status is not old.status and new.status not in allowed:
        raise IllegalTransitionError(f"{old.status} -> {new.status} is not allowed")
    if old.redirect_pending and new.status is models.TaskStatus.CANCELLED:
        raise IllegalTransitionError("a task being redirected cannot end as cancelled")

    objective_changed = (old.title, old.objective, old.constraints) != (
        new.title,
        new.objective,
        new.constraints,
    )
    if new.revision != old.revision + int(objective_changed):
        raise IllegalTransitionError(
            "the revision must rise by one exactly when the objective changes"
        )

    starting = (
        old.status is models.TaskStatus.QUEUED
        and new.status is models.TaskStatus.RUNNING
    )
    if (
        new.active_attempt_id is not None
        and new.active_attempt_id != old.active_attempt_id
        and not starting
    ):
        raise IllegalTransitionError("only starting a queued task attaches an attempt")
