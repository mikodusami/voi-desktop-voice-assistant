"""Exact identity and safe discovery of macOS processes.

A PID alone proves nothing, because macOS reuses PIDs. Together with the start
time in microseconds it identifies one process. When stopping a supervised
command, Voi also sweeps processes owned by the same user that escaped their
process group (for example via ``setsid``) using parent-tree ancestry, a
per-run ``VOI_RUN_ID`` environment marker, or a working directory inside the
run's private temporary folders.

Requirements: R16.2.
"""

import ctypes
import ctypes.util
import os
import struct
from collections import deque
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Final

__all__ = [
    "ProcessInfo",
    "find_escaped",
    "parse_start",
    "process_cwd",
    "process_env_var",
    "process_group_of",
    "process_start",
    "same_user_processes",
]

_PROC_ALL_PIDS: Final[int] = 1
_PROC_PIDTBSDINFO: Final[int] = 3
_PROC_PIDVNODEPATHINFO: Final[int] = 9
_CTL_KERN: Final[int] = 1
_KERN_PROCARGS2: Final[int] = 49
_VNODEPATHINFO_SIZE: Final[int] = 2352
_CDIR_PATH_OFFSET: Final[int] = 152
_MAXPATHLEN: Final[int] = 1024


class _BsdInfo(ctypes.Structure):
    """``struct proc_bsdinfo`` from ``<sys/proc_info.h>``."""

    _fields_ = (
        ("flags", ctypes.c_uint32),
        ("status", ctypes.c_uint32),
        ("xstatus", ctypes.c_uint32),
        ("pid", ctypes.c_uint32),
        ("ppid", ctypes.c_uint32),
        ("uid", ctypes.c_uint32),
        ("gid", ctypes.c_uint32),
        ("ruid", ctypes.c_uint32),
        ("rgid", ctypes.c_uint32),
        ("svuid", ctypes.c_uint32),
        ("svgid", ctypes.c_uint32),
        ("reserved", ctypes.c_uint32),
        ("comm", ctypes.c_char * 16),
        ("name", ctypes.c_char * 32),
        ("nfiles", ctypes.c_uint32),
        ("pgid", ctypes.c_uint32),
        ("pjobc", ctypes.c_uint32),
        ("tdev", ctypes.c_uint32),
        ("tpgid", ctypes.c_uint32),
        ("nice", ctypes.c_int32),
        ("start_seconds", ctypes.c_uint64),
        ("start_microseconds", ctypes.c_uint64),
    )


@dataclass(frozen=True)
class ProcessInfo:
    """Snapshot of one live macOS process."""

    pid: int
    ppid: int
    pgid: int
    uid: int
    start_seconds: int
    start_microseconds: int

    @property
    def identity(self) -> str:
        """Return the ``seconds.microseconds`` start identity string."""
        return f"{self.start_seconds}.{self.start_microseconds:06d}"

    @property
    def started(self) -> tuple[int, int]:
        """Return ``(seconds, microseconds)`` for exact ordering checks."""
        return (self.start_seconds, self.start_microseconds)


_libproc = ctypes.CDLL(ctypes.util.find_library("proc") or "libproc.dylib")
_libc = ctypes.CDLL(ctypes.util.find_library("c") or "libSystem.B.dylib")


def _info(pid: int) -> _BsdInfo | None:
    """Return kernel information about a process, or ``None`` if there is none."""
    info = _BsdInfo()
    size = ctypes.sizeof(info)
    read = _libproc.proc_pidinfo(
        ctypes.c_int(pid),
        ctypes.c_int(_PROC_PIDTBSDINFO),
        ctypes.c_uint64(0),
        ctypes.byref(info),
        ctypes.c_int(size),
    )
    return info if read == size else None


def parse_start(identity: str) -> tuple[int, int] | None:
    """Parse a ``seconds.microseconds`` start identity back into a tuple."""
    parts = identity.split(".")
    if len(parts) != 2 or not (parts[0].isdigit() and parts[1].isdigit()):
        return None
    return (int(parts[0]), int(parts[1]))


def process_start(pid: int) -> str | None:
    """Return when a process started, as text that identifies it with its PID."""
    info = _info(pid)
    if info is None:
        return None
    return f"{info.start_seconds}.{info.start_microseconds:06d}"


def process_group_of(pid: int) -> int | None:
    """Return a process's group ID, or ``None`` if it cannot be inspected."""
    info = _info(pid)
    return int(info.pgid) if info is not None else None


def same_user_processes() -> list[ProcessInfo]:
    """Return live processes owned by this user, excluding PID 1 and Voi itself."""
    needed = _libproc.proc_listpids(_PROC_ALL_PIDS, 0, None, 0)
    if needed <= 0:
        return []
    count = needed // ctypes.sizeof(ctypes.c_int32) + 64
    buffer = (ctypes.c_int32 * count)()
    got = _libproc.proc_listpids(_PROC_ALL_PIDS, 0, buffer, ctypes.sizeof(buffer))
    if got <= 0:
        return []
    uid = os.getuid()
    self_pid = os.getpid()
    found: list[ProcessInfo] = []
    seen: set[int] = set()
    for index in range(got // ctypes.sizeof(ctypes.c_int32)):
        pid = int(buffer[index])
        if pid <= 1 or pid == self_pid or pid in seen:
            continue
        seen.add(pid)
        info = _info(pid)
        if info is None or int(info.uid) != uid:
            continue
        found.append(
            ProcessInfo(
                pid=pid,
                ppid=int(info.ppid),
                pgid=int(info.pgid),
                uid=int(info.uid),
                start_seconds=int(info.start_seconds),
                start_microseconds=int(info.start_microseconds),
            )
        )
    return found


def process_env_var(pid: int, name: str) -> str | None:
    """Return one environment variable from a same-user process, or ``None``.

    Reads ``KERN_PROCARGS2`` via ``sysctl``. Returns ``None`` if the process
    exited, belongs to another user, or does not define ``name``.
    """
    mib = (ctypes.c_int * 3)(_CTL_KERN, _KERN_PROCARGS2, pid)
    size = ctypes.c_size_t(0)
    if _libc.sysctl(mib, 3, None, ctypes.byref(size), None, 0) != 0 or size.value <= 4:
        return None
    buffer = ctypes.create_string_buffer(size.value)
    if _libc.sysctl(mib, 3, buffer, ctypes.byref(size), None, 0) != 0:
        return None
    raw = buffer.raw[: size.value]
    if len(raw) < 4:
        return None
    argc = struct.unpack_from("i", raw, 0)[0]
    if argc < 0:
        return None
    pos = raw.find(b"\x00", 4)
    if pos == -1:
        return None
    while pos < len(raw) and raw[pos] == 0:
        pos += 1
    for _ in range(argc):
        end = raw.find(b"\x00", pos)
        if end == -1:
            return None
        pos = end + 1
    prefix = f"{name}=".encode()
    while pos < len(raw):
        if raw[pos] == 0:
            pos += 1
            continue
        end = raw.find(b"\x00", pos)
        if end == -1:
            break
        entry = raw[pos:end]
        pos = end + 1
        if entry.startswith(prefix):
            return entry[len(prefix) :].decode("utf-8", errors="surrogateescape")
    return None


def process_cwd(pid: int) -> str | None:
    """Return the current working directory of a same-user process, or ``None``."""
    buffer = ctypes.create_string_buffer(_VNODEPATHINFO_SIZE)
    read = _libproc.proc_pidinfo(
        ctypes.c_int(pid),
        ctypes.c_int(_PROC_PIDVNODEPATHINFO),
        ctypes.c_uint64(0),
        buffer,
        ctypes.c_int(_VNODEPATHINFO_SIZE),
    )
    if read != _VNODEPATHINFO_SIZE:
        return None
    raw = buffer.raw[_CDIR_PATH_OFFSET : _CDIR_PATH_OFFSET + _MAXPATHLEN]
    path = raw.split(b"\x00", 1)[0]
    return path.decode("utf-8", errors="surrogateescape") if path else None


def _inside(path: str, roots: Sequence[str]) -> bool:
    """Return whether ``path`` equals or lies inside any real root folder."""
    return any(path == root or path.startswith(root + "/") for root in roots)


def find_escaped(
    leader_pid: int,
    leader_start: tuple[int, int] | None,
    *,
    run_id: str | None = None,
    private_roots: Sequence[str] = (),
    known_pids: Iterable[int] = (),
) -> list[tuple[int, str]]:
    """Find same-user processes belonging to a run that may have left its group.

    Matches only processes started at or after ``leader_start`` (when known)
    using three layers: parent-tree ancestry from ``leader_pid`` or
    ``known_pids``, an exact ``VOI_RUN_ID`` environment match, or a current
    working directory inside one of the run's exclusive ``private_roots``.
    Returns ``(pid, start_identity)`` pairs, excluding ``leader_pid`` itself.
    """
    snapshot = same_user_processes()
    children: dict[int, list[int]] = {}
    by_pid: dict[int, ProcessInfo] = {}
    for proc in snapshot:
        by_pid[proc.pid] = proc
        children.setdefault(proc.ppid, []).append(proc.pid)

    ancestors: set[int] = set()
    queue: deque[int] = deque([leader_pid, *known_pids])
    visited: set[int] = set(queue)
    while queue:
        current = queue.popleft()
        for child in children.get(current, ()):
            if child not in visited:
                visited.add(child)
                ancestors.add(child)
                queue.append(child)

    roots = tuple(root.rstrip("/") for root in private_roots if root)
    known = set(known_pids)
    matched: list[tuple[int, str]] = []
    for proc in snapshot:
        if proc.pid == leader_pid:
            continue
        if leader_start is not None and proc.started < leader_start:
            continue
        if proc.pid in ancestors or proc.pid in known:
            matched.append((proc.pid, proc.identity))
            continue
        if run_id is not None and process_env_var(proc.pid, "VOI_RUN_ID") == run_id:
            matched.append((proc.pid, proc.identity))
            continue
        if roots:
            cwd = process_cwd(proc.pid)
            if cwd is not None and _inside(cwd, roots):
                matched.append((proc.pid, proc.identity))
    return matched
