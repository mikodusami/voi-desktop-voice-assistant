"""Forgets finished jobs, properly.

Voi keeps its history until you say otherwise. Then everything about a job goes: what
you asked for, what came out, its reports, the files made for it and the copies of
changed files. SQLite is told to overwrite what it deletes instead of only losing the
address.

Two things stay. The audit log keeps that decisions were made, without any content. The
household book keeps the amounts, without the job, or the monthly limit could be emptied
by forgetting.

.. warning::

   Voi cannot reach backups such as Time Machine, or what Google and Anthropic keep.

Requirements: R11.2, R11.4, R13.4.
"""

import contextlib
import os
import shutil
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final
from uuid import UUID, uuid4

from voi.core import models
from voi.memory import state_store

__all__ = ["Forgotten", "RetentionError", "can_be_forgotten", "forget"]

_OVER: Final[frozenset[models.TaskStatus]] = frozenset(
    {
        models.TaskStatus.COMPLETED,
        models.TaskStatus.FAILED,
        models.TaskStatus.CANCELLED,
        models.TaskStatus.INTERRUPTED,
    }
)

_STEPS: Final[tuple[str, ...]] = (
    "DELETE FROM artifacts WHERE task_id = ?",
    "DELETE FROM confirmations WHERE task_id = ?",
    "DELETE FROM notices WHERE task_id = ?",
    "DELETE FROM managed_processes WHERE attempt_id IN"
    " (SELECT id FROM execution_attempts WHERE task_id = ?)",
    "DELETE FROM events WHERE task_id = ?",
    # Remembered answers to voice commands, so that a repeated one is not done twice.
    # They can name the job.
    "DELETE FROM processed_commands WHERE instr(response_json, ?) > 0",
    "UPDATE spending SET task_id = NULL WHERE task_id = ?",
    "DELETE FROM permission_grants WHERE task_id = ?",
    "DELETE FROM execution_attempts WHERE task_id = ?",
    "DELETE FROM tasks WHERE id = ?",
)
"""In this order, because most rows point at the ones further down."""


class RetentionError(Exception):
    """A job cannot be forgotten now. The message is safe to show."""


@dataclass(frozen=True)
class Forgotten:
    """What happened: how many jobs are gone, and which of their files are not."""

    jobs: int
    left_behind: tuple[str, ...]
    side_file_kept: bool = False
    """SQLite's side file could not be emptied, because somebody was reading. It is
    emptied later by itself, at the latest when Voi closes."""


def can_be_forgotten(task: models.Task) -> bool:
    """Whether a job is over, with nothing of it possibly still running."""
    return task.status in _OVER and task.active_attempt_id is None


async def forget(
    store: state_store.StateStore,
    task_ids: Sequence[UUID],
    reports: Path,
    results: Path | None = None,
) -> Forgotten:
    """Delete jobs, their reports and their results, all of them or none.

    Files are deleted only inside ``reports``, and folders of results only inside
    ``results`` (next to the reports, unless said otherwise), after the database has
    let go of them. What cannot be deleted is named in the answer.

    Raises ``RetentionError`` if a job is not over yet, and ``RecordNotFoundError`` for
    an unknown one.
    """
    results = results or reports.parent / "results"
    paths: list[str] = []
    attempts: list[str] = []
    await store.overwrite_deleted()
    async with store.transaction("retention", uuid4()) as tx:
        for task_id in task_ids:
            task = await tx.get_task(task_id)
            if not can_be_forgotten(task):
                raise RetentionError(f"a job is still {task.status}")
            paths += [item.path for item in await tx.list_artifacts(task_id)]
            attempts += [str(item.id) for item in await tx.list_attempts(task_id)]
            for step in _STEPS:
                await tx.connection.execute(step, (str(task_id),))
    cleared = await store.shrink_log()
    left = [path for path in paths if not _remove(path, reports)]
    left += [
        str(results / name) for name in attempts if not _remove_folder(name, results)
    ]
    return Forgotten(len(task_ids), tuple(left), side_file_kept=not cleared)


def _remove_folder(name: str, results: Path) -> bool:
    """Delete the results of one attempt. Returns whether nothing of them is left.

    ``name`` is an attempt's ID, so it cannot lead out of ``results``. A link there is
    removed as a link; what it points at is not touched.
    """
    place = results / name
    if not os.path.lexists(place):
        return True
    if os.path.islink(place):
        with contextlib.suppress(OSError):
            os.unlink(place)
    else:
        shutil.rmtree(place, ignore_errors=True)
    return not os.path.lexists(place)


def _remove(path: str, reports: Path) -> bool:
    """Delete one report. Returns whether nothing of it is left."""
    place = os.path.realpath(os.path.dirname(path))
    if place != os.path.realpath(reports):
        return False
    with contextlib.suppress(OSError):
        os.unlink(path)
    return not os.path.lexists(path)
