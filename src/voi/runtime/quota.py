"""Disk-space watchdog for Voi's private rooms and temporary run homes.

A rogue command inside a locked room cannot escape onto your Mac, but without a
disk ceiling it could still fill your drive with scratch files or an inode bomb.
This module measures real allocated disk blocks (``st_blocks * 512``) and total
entry counts across one or more exclusive temporary folders and trips a callback
the instant either ceiling is crossed.

Requirements: R09, R13.2.
"""

import asyncio
import contextlib
import os
from collections import deque
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Final

__all__ = [
    "DEFAULT_MAX_BYTES",
    "DEFAULT_MAX_ENTRIES",
    "DEFAULT_POLL_SECONDS",
    "Usage",
    "measure_roots",
    "watch_quota",
]

DEFAULT_MAX_BYTES: Final[int] = 2 * 1024 * 1024 * 1024
"""Default maximum allocated disk bytes per room or supervised run (2 GiB)."""

DEFAULT_MAX_ENTRIES: Final[int] = 50_000
"""Default maximum files and folders per room or supervised run."""

DEFAULT_POLL_SECONDS: Final[float] = 0.5
"""How often the background watchdog measures disk usage."""


@dataclass(frozen=True)
class Usage:
    """Measured disk usage across one or more roots."""

    bytes_used: int
    entries: int
    exceeded: str | None = None


def _top_roots(roots: Sequence[str]) -> tuple[str, ...]:
    """Deduplicate real paths and drop roots already contained inside another root."""
    real = sorted({os.path.realpath(path).rstrip("/") for path in roots if path})
    kept: list[str] = []
    for path in real:
        if any(path == parent or path.startswith(parent + "/") for parent in kept):
            continue
        kept.append(path)
    return tuple(kept)


def measure_roots(
    roots: Sequence[str],
    *,
    max_bytes: int = DEFAULT_MAX_BYTES,
    max_entries: int = DEFAULT_MAX_ENTRIES,
) -> Usage:
    """Measure allocated bytes and entries across ``roots``, stopping early on overflow.

    Uses ``lstat`` (never follows symbolic links) and ``st_blocks * 512`` so
    sparse files do not cause false alarms while real SSD writes are counted
    accurately. Hard-linked files are counted once per ``(st_dev, st_ino)``.
    """
    bytes_used = 0
    entries = 0
    seen_inodes: set[tuple[int, int]] = set()
    pending: deque[str] = deque(_top_roots(roots))

    while pending:
        folder = pending.popleft()
        try:
            scanner = os.scandir(folder)
        except OSError:
            continue
        with scanner:
            for item in scanner:
                entries += 1
                if entries > max_entries:
                    return Usage(
                        bytes_used,
                        entries,
                        "disk quota exceeded (file count limit)",
                    )
                try:
                    info = item.stat(follow_symlinks=False)
                except OSError:
                    continue
                if item.is_dir(follow_symlinks=False):
                    pending.append(item.path)
                    continue
                if info.st_nlink > 1:
                    inode = (info.st_dev, info.st_ino)
                    if inode in seen_inodes:
                        continue
                    seen_inodes.add(inode)
                bytes_used += max(int(info.st_blocks) * 512, 0)
                if bytes_used > max_bytes:
                    return Usage(
                        bytes_used,
                        entries,
                        "disk quota exceeded (size limit)",
                    )
    return Usage(bytes_used, entries, None)


@asynccontextmanager
async def watch_quota(
    roots: Sequence[str],
    on_exceeded: Callable[[str], None],
    *,
    max_bytes: int = DEFAULT_MAX_BYTES,
    max_entries: int = DEFAULT_MAX_ENTRIES,
    poll_seconds: float = DEFAULT_POLL_SECONDS,
) -> AsyncIterator[list[str]]:
    """Poll ``roots`` in a worker thread and trigger ``on_exceeded`` on overflow."""
    violations: list[str] = []
    targets = _top_roots(roots)

    async def monitor() -> None:
        while True:
            await asyncio.sleep(poll_seconds)
            usage = await asyncio.to_thread(
                measure_roots,
                targets,
                max_bytes=max_bytes,
                max_entries=max_entries,
            )
            if usage.exceeded is not None:
                violations.append(usage.exceeded)
                on_exceeded(usage.exceeded)
                return

    task: asyncio.Task[None] | None = (
        asyncio.create_task(monitor()) if targets else None
    )
    try:
        yield violations
    finally:
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
