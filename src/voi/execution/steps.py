"""A small board where workers pin what they are doing, for the live map.

It lives in memory only and keeps the newest steps of the newest jobs. Each note says
who wrote it. Voi's own notes are facts. A worker's notes are what the worker reports,
and the map says so.

.. important::

   Notes are for your eyes. Nothing in Voi reads them to decide anything, and they never
   reach the voice model.

Requirements: R13.1, R17.9.
"""

import time
from collections import OrderedDict, deque
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any, Final, Literal
from uuid import UUID

__all__ = ["KINDS", "Step", "StepBoard", "safe_place"]

Kind = Literal[
    "read", "search", "edit", "write", "run", "copy", "compare", "web", "open", "think"
]
KINDS: Final[frozenset[str]] = frozenset(Kind.__args__)  # type: ignore[attr-defined]
"""Every kind of step there is. Anything else is not shown."""

_MOST_STEPS: Final[int] = 200
_MOST_JOBS: Final[int] = 50
_LONGEST: Final[int] = 160


@dataclass(frozen=True)
class Step:
    """One note. ``reported`` says that the worker claims it, and ``place`` names a
    file.

    ``at`` is when, in seconds since 1970.
    """

    kind: str
    place: str
    reported: bool
    at: float


def safe_place(path: object, root: str = "") -> str:
    """Return a file's name below ``root``, fit to be shown, or nothing.

    The path comes from an agent. Only a plain relative name survives: nothing outside
    the folder, no ``..``, no invisible characters.
    """
    if not isinstance(path, str) or not path or len(path) > 4096:
        return ""
    place = PurePosixPath(path)
    if place.is_absolute():
        if not root or not place.is_relative_to(root):
            return ""
        place = place.relative_to(root)
    if ".." in place.parts or any(not c.isprintable() for c in str(place)):
        return ""
    name = str(place)
    if name == ".":
        return ""
    return name if len(name) <= _LONGEST else f"...{name[-_LONGEST + 3 :]}"


class StepBoard:
    """The board. Use it from the event loop's thread."""

    def __init__(
        self,
        changed: Callable[[], None] = lambda: None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        """Start empty. ``changed`` is called after each new note."""
        self.changed = changed
        self._clock = clock
        self._jobs: OrderedDict[UUID, deque[Step]] = OrderedDict()
        self._counts: dict[UUID, int] = {}

    def note(
        self, task_id: UUID, kind: str, place: str = "", *, reported: bool = False
    ) -> None:
        """Pin a note. Unknown kinds are ignored, and the oldest notes fall off."""
        if kind not in KINDS:
            return
        notes = self._jobs.setdefault(task_id, deque(maxlen=_MOST_STEPS))
        self._jobs.move_to_end(task_id)
        notes.append(Step(kind, place, reported, self._clock()))
        self._counts[task_id] = self._counts.get(task_id, 0) + 1
        while len(self._jobs) > _MOST_JOBS:
            old, _ = self._jobs.popitem(last=False)
            del self._counts[old]
        self.changed()

    def of(self, task_id: UUID, most: int = 20) -> tuple[Step, ...]:
        """Return a job's newest notes, oldest first. ``most`` of 0 gives none."""
        if most <= 0:
            return ()
        return tuple(self._jobs.get(task_id, ()))[-most:]

    def count(self, task_id: UUID) -> int:
        """Return how many notes a job has had, also those that fell off."""
        return self._counts.get(task_id, 0)

    def describe(self, task_id: UUID, most: int = 20) -> list[dict[str, Any]]:
        """Return a job's newest notes for the app."""
        return [
            {
                "kind": step.kind,
                "place": step.place,
                "reported": step.reported,
                "at": round(step.at, 1),
            }
            for step in self.of(task_id, most)
        ]
