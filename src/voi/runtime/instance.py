"""Makes sure that there is only one Voi.

Two Voi's would share one microphone, one database and one set of jobs, and argue. So a
running one holds a lock on a small file. macOS lets go of it when the program ends,
however badly it ends, so there is never an old lock to clean up.

Requirements: R14.3, R16.2.
"""

import contextlib
import fcntl
import os
from collections.abc import Iterator
from pathlib import Path

__all__ = ["AlreadyRunningError", "is_running", "only_one"]


class AlreadyRunningError(Exception):
    """Another Voi has the lock."""


def _path(home: Path) -> Path:
    """Return the lock file."""
    return home / "Library" / "Application Support" / "Voi" / "voi.lock"


@contextlib.contextmanager
def only_one(home: Path) -> Iterator[None]:
    """Hold the lock during the ``with`` block. Raises ``AlreadyRunningError``."""
    path = _path(home)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Closed on exec, so that no program Voi starts keeps the lock alive.
    descriptor = os.open(
        path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600
    )
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise AlreadyRunningError("Voi is already running") from None
        yield
    finally:
        os.close(descriptor)


def is_running(home: Path) -> bool:
    """Return whether another Voi has the lock right now."""
    try:
        with only_one(home):
            return False
    except AlreadyRunningError:
        return True
