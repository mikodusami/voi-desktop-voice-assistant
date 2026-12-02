"""Exact identity of a macOS process.

A PID alone proves nothing, because macOS reuses PIDs. Together with the start
time in microseconds it identifies one process.

:requirements: R16.2.
"""

import ctypes
import ctypes.util
from typing import Final

__all__ = ["process_group_of", "process_start"]

_PROC_PIDTBSDINFO: Final[int] = 3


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


_libproc = ctypes.CDLL(ctypes.util.find_library("proc") or "libproc.dylib")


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


def process_start(pid: int) -> str | None:
    """Return when a process started, as text that identifies it with its PID.

    :param pid: A process ID.
    :returns: ``"seconds.microseconds"``, or ``None`` if no such process can be
        inspected.
    """
    info = _info(pid)
    if info is None:
        return None
    return f"{info.start_seconds}.{info.start_microseconds:06d}"


def process_group_of(pid: int) -> int | None:
    """Return a process's group ID, or ``None`` if it cannot be inspected.

    :param pid: A process ID.
    :returns: The process group ID.
    """
    info = _info(pid)
    return int(info.pgid) if info is not None else None
