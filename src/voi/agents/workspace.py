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
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from voi.security import files

__all__ = [
    "MAX_FILES",
    "MAX_TOTAL_BYTES",
    "CopyReport",
    "WorkspaceError",
    "copy_folder",
    "empty_room",
    "room",
]

MAX_FILES: Final[int] = 5_000
"""Most files in one copy."""

MAX_TOTAL_BYTES: Final[int] = 100 * 1024 * 1024
"""Most bytes in one copy."""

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


class WorkspaceError(Exception):
    """The folder cannot be copied. The message is safe to show."""


@dataclass
class CopyReport:
    """How the copying went.

    - ``copied``: files in the copy.
    - ``left_out``: things skipped on purpose or because they could not be read safely.
    - ``size``: bytes copied.
    """

    copied: int = 0
    left_out: int = 0
    size: int = 0


def copy_folder(source: str, destination: str) -> CopyReport:
    """Copy a folder into an existing, empty one.

    Blocks while it works, so call it from a thread. Every file goes through
    ``files.copy_file``, which refuses links even if somebody swaps one in mid-copy.

    Raises ``WorkspaceError`` if the folder cannot be opened or is too big. Half a
    project would give confident nonsense, so there is no "copied some of it".
    """
    report = CopyReport()
    try:
        _copy(source, Path(destination), report, 0)
    except files.FileAccessError as error:
        raise WorkspaceError(f"the folder cannot be copied: {error}") from None
    except OSError:
        raise WorkspaceError("the folder cannot be copied") from None
    return report


@asynccontextmanager
async def room(source: str) -> AsyncIterator[tuple[str, CopyReport]]:
    """Build a private room with a copy of a folder, and demolish it afterwards.

    Inside are ``work`` with the copy and ``home`` for scribbles. The path is the real
    one, because macOS compares real paths and its temp folder is behind a link.

    Raises ``WorkspaceError`` if the folder cannot be copied or has nothing to copy.
    """
    place = _new_room()
    try:
        for name in ("home", "work"):
            (Path(place) / name).mkdir(mode=0o700)
        copying = asyncio.ensure_future(
            asyncio.to_thread(copy_folder, source, f"{place}/work")
        )
        try:
            report = await asyncio.shield(copying)
        except asyncio.CancelledError:
            # A thread cannot be stopped, so wait before pulling down the room.
            await asyncio.gather(copying, return_exceptions=True)
            raise
        if report.copied == 0:
            raise WorkspaceError("the folder has no files to read")
        yield place, report
    finally:
        await asyncio.to_thread(shutil.rmtree, place, ignore_errors=True)


@asynccontextmanager
async def empty_room() -> AsyncIterator[str]:
    """Build a private room without any copy, and demolish it afterwards."""
    place = _new_room()
    try:
        for name in ("home", "work"):
            (Path(place) / name).mkdir(mode=0o700)
        yield place
    finally:
        await asyncio.to_thread(shutil.rmtree, place, ignore_errors=True)


def _new_room() -> str:
    """Make an empty private folder and return its real path."""
    return os.path.realpath(tempfile.mkdtemp(prefix="voi-room-"))


def _copy(source: str, destination: Path, report: CopyReport, depth: int) -> None:
    """Copy one level and go down into its folders."""
    if depth > _MAX_DEPTH:
        raise WorkspaceError("the folder is nested too deeply")
    # Refuses a link anywhere on the way, also one that has just been swapped in.
    for name, is_folder in files.scan_directory(source):
        path = f"{source}/{name}"
        if files.plain_name(name) in _SKIPPED or files.is_protected(name):
            report.left_out += 1
            continue
        if is_folder:
            (destination / name).mkdir(mode=0o700)
            _copy(path, destination / name, report, depth + 1)
            continue
        if report.copied >= MAX_FILES:
            raise WorkspaceError("the folder is too big; choose a smaller one")
        try:
            size = files.copy_file(path, str(destination / name))
        except files.FileAccessError:
            report.left_out += 1
            continue
        report.copied += 1
        report.size += size
        if report.size > MAX_TOTAL_BYTES:
            raise WorkspaceError("the folder is too big; choose a smaller one")
