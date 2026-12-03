"""The photocopier: gives an agent a copy of your folder, minus the secrets.

The agent never sees the real folder. Whatever it does to the copy, your files are
somewhere else, having a lovely time.

On the Mac's own disk the copies are clones: they share their content with the originals
until somebody changes one of them. So a copy takes no time and no space.

A copy leaves out protected names (``.env``, ``.git``, keys and friends), links, special
files, big files and folders full of other people's code.

.. warning::

   It goes by name, not by content. A password typed inside ``main.py`` gets copied.

Requirements: R09, R10.4, R13.2, R13.3.
"""

import asyncio
import os
import shutil
import tempfile
from collections import deque
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from voi.orchestration import executor
from voi.runtime import quota
from voi.security import files

__all__ = [
    "MAX_FILES",
    "MAX_ROOM_BYTES",
    "MAX_ROOM_ENTRIES",
    "MAX_TOTAL_BYTES",
    "CopyReport",
    "WorkspaceError",
    "copy_folder",
    "empty_room",
    "is_generated",
    "room",
]

MAX_FILES: Final[int] = 5_000
"""Most files in one copy."""

MAX_TOTAL_BYTES: Final[int] = 100 * 1024 * 1024
"""Most bytes in one copy."""

MAX_ROOM_BYTES: Final[int] = quota.DEFAULT_MAX_BYTES
"""Most allocated disk bytes a live room may hold before being stopped (2 GiB)."""

MAX_ROOM_ENTRIES: Final[int] = quota.DEFAULT_MAX_ENTRIES
"""Most files and folders a live room may hold before being stopped."""

_MAX_DEPTH: Final[int] = 40

_SKIPPED: Final[frozenset[str]] = frozenset(
    {
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".hypothesis",
        "dist",
        "build",
        ".ds_store",
    }
)
"""Downloaded or generated things, in lower case, because the Mac does not care about
case either. Nobody has ever found the bug in there."""


_GENERATED: Final[frozenset[str]] = _SKIPPED | {
    *("target", ".build", ".gradle", ".next", ".nuxt", ".svelte-kit", "coverage"),
    *("__pypackages__", ".tox", ".nox", ".cache", "deriveddata", ".dart_tool"),
}


def is_generated(name: str) -> bool:
    """Return whether a folder's name says that a program filled it."""
    return files.plain_name(name) in _GENERATED


class WorkspaceError(Exception):
    """The folder cannot be copied. The message is safe to show."""


@dataclass
class CopyReport:
    """How the copying went.

    - ``copied``: files in the copy.
    - ``left_out``: things skipped on purpose or because they could not be read safely.
    - ``size``: bytes copied.
    - ``partial``: the folder was too big, and only a part was copied.
    """

    copied: int = 0
    left_out: int = 0
    size: int = 0
    partial: bool = False


def copy_folder(source: str, destination: str, *, in_part: bool = False) -> CopyReport:
    """Copy a folder into an existing, empty one.

    Blocks while it works, so call it from a thread. Every file goes through
    ``files.copy_file``, which refuses links even if somebody swaps one in mid-copy.

    Raises ``WorkspaceError`` if the folder cannot be opened or is too big. With
    ``in_part``, a folder that is too big is copied as far as it goes, folder by folder
    from the top, and the report says so. Whoever asks for that must tell the user.
    """
    report = CopyReport()
    try:
        _copy(source, Path(destination), report, in_part)
    except files.FileAccessError as error:
        raise WorkspaceError(f"the folder cannot be copied: {error}") from None
    except OSError:
        raise WorkspaceError("the folder cannot be copied") from None
    return report


@asynccontextmanager
async def room(
    source: str,
    *,
    in_part: bool = False,
    cancellation: executor.CancellationToken | None = None,
    max_bytes: int = MAX_ROOM_BYTES,
    max_entries: int = MAX_ROOM_ENTRIES,
    poll_seconds: float = quota.DEFAULT_POLL_SECONDS,
) -> AsyncIterator[tuple[str, CopyReport]]:
    """Build a private room with a copy of a folder, and demolish it afterwards.

    Inside are ``work`` with the copy and ``home`` for scribbles. The path is the real
    one, because macOS compares real paths and its temp folder is behind a link.
    When ``cancellation`` is given, a background watchdog stops the job if the room
    crosses ``max_bytes`` or ``max_entries``.

    Raises ``WorkspaceError`` if the folder cannot be copied, has nothing to copy, or
    the live room exceeds its disk quota.
    """
    place = _new_room()
    try:
        for name in ("home", "work"):
            (Path(place) / name).mkdir(mode=0o700)
        copying = asyncio.ensure_future(
            asyncio.to_thread(copy_folder, source, f"{place}/work", in_part=in_part)
        )
        try:
            report = await asyncio.shield(copying)
        except asyncio.CancelledError:
            # A thread cannot be stopped, so wait before pulling down the room.
            await asyncio.gather(copying, return_exceptions=True)
            raise
        if report.copied == 0:
            raise WorkspaceError(
                "the folder is too big; choose a smaller one"
                if report.partial
                else "the folder has no files to read"
            )
        if cancellation is None:
            yield place, report
        else:
            async with quota.watch_quota(
                (place,),
                lambda _reason: cancellation.cancel(),
                max_bytes=max_bytes,
                max_entries=max_entries,
                poll_seconds=poll_seconds,
            ) as violations:
                yield place, report
            if violations:
                raise WorkspaceError(f"room {violations[0]}")
    finally:
        await asyncio.to_thread(shutil.rmtree, place, ignore_errors=True)


@asynccontextmanager
async def empty_room(
    *,
    cancellation: executor.CancellationToken | None = None,
    max_bytes: int = MAX_ROOM_BYTES,
    max_entries: int = MAX_ROOM_ENTRIES,
    poll_seconds: float = quota.DEFAULT_POLL_SECONDS,
) -> AsyncIterator[str]:
    """Build a private room without any copy, and demolish it afterwards.

    When ``cancellation`` is given, a background watchdog stops the job if the room
    crosses ``max_bytes`` or ``max_entries`` and raises ``WorkspaceError``.
    """
    place = _new_room()
    try:
        for name in ("home", "work"):
            (Path(place) / name).mkdir(mode=0o700)
        if cancellation is None:
            yield place
        else:
            async with quota.watch_quota(
                (place,),
                lambda _reason: cancellation.cancel(),
                max_bytes=max_bytes,
                max_entries=max_entries,
                poll_seconds=poll_seconds,
            ) as violations:
                yield place
            if violations:
                raise WorkspaceError(f"room {violations[0]}")
    finally:
        await asyncio.to_thread(shutil.rmtree, place, ignore_errors=True)


def _new_room() -> str:
    """Make an empty private folder and return its real path."""
    return os.path.realpath(tempfile.mkdtemp(prefix="voi-room-"))


def _copy(source: str, destination: Path, report: CopyReport, in_part: bool) -> None:
    """Copy a folder level by level, so that what is near the top comes first."""
    waiting: deque[tuple[str, Path, int]] = deque([(source, destination, 0)])
    while waiting:
        folder, target, depth = waiting.popleft()
        if depth > _MAX_DEPTH:
            if not in_part:
                raise WorkspaceError("the folder is nested too deeply")
            report.partial = True
            continue
        # Refuses a link anywhere on the way, also one that has just been swapped in.
        for name, is_folder in files.scan_directory(folder):
            path = f"{folder}/{name}"
            if files.plain_name(name) in _SKIPPED or files.is_protected(name):
                report.left_out += 1
            elif is_folder:
                (target / name).mkdir(mode=0o700)
                waiting.append((path, target / name, depth + 1))
            elif not _copy_one(path, target / name, report):
                if not in_part:
                    raise WorkspaceError("the folder is too big; choose a smaller one")
                report.partial = True
                return


def _copy_one(path: str, target: Path, report: CopyReport) -> bool:
    """Copy one file if there is room. Returns whether there was."""
    if report.copied >= MAX_FILES:
        return False
    try:
        size = files.copy_file(path, str(target))
    except files.FileAccessError:
        report.left_out += 1
        return True
    if report.size + size > MAX_TOTAL_BYTES:
        target.unlink()
        return False
    report.copied += 1
    report.size += size
    return True
