"""How every kind of job hands in its work: a private file, and an honest result.

Requirements: R07.3, R08, R11.2.
"""

import asyncio
import hashlib
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Final
from uuid import uuid4

from voi.core import models

__all__ = ["failed", "finished"]

_SUMMARY: Final[int] = 4_000
"""How much goes into the task record. The file has all of it."""


def failed(
    task: models.Task, attempt: models.ExecutionAttempt, reason: str
) -> models.ExecutionResult:
    """Return a failure with a reason that is fit to be read aloud."""
    return models.ExecutionResult(
        task_id=task.id,
        attempt_id=attempt.id,
        revision=attempt.task_revision,
        success=False,
        summary=reason,
        error=reason,
        finished_at=datetime.now(UTC),
    )


async def finished(
    task: models.Task,
    attempt: models.ExecutionAttempt,
    folder: Path,
    *,
    name: str,
    text: str,
    summary: str,
    side_effect: str,
    verification: str,
) -> models.ExecutionResult:
    """Save the full text as a new private file and return the success.

    ``verification`` says what was really checked. "Nothing" is a respectable answer.
    """
    # A lone surrogate is legal in JSON and cannot be written as UTF-8.
    data = text.encode("utf-8", "replace")
    path = folder / f"{attempt.id}.md"
    await asyncio.to_thread(_save, path, data)
    now = datetime.now(UTC)
    short = summary.encode("utf-8", "replace").decode("utf-8").strip()[:_SUMMARY]
    return models.ExecutionResult(
        task_id=task.id,
        attempt_id=attempt.id,
        revision=attempt.task_revision,
        success=True,
        summary=short,
        artifacts=(
            models.Artifact(
                id=uuid4(),
                task_id=task.id,
                attempt_id=attempt.id,
                name=name,
                path=str(path),
                media_type="text/markdown",
                content_hash=hashlib.sha256(data).hexdigest(),
                created_at=now,
            ),
        ),
        side_effects=(side_effect,),
        verification=verification,
        finished_at=now,
    )


def _save(path: Path, data: bytes) -> None:
    """Write a new report that only this user can read. Never overwrites."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with os.fdopen(
        os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb"
    ) as f:
        f.write(data)
