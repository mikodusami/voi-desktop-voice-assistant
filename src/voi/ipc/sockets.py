"""Private sockets: doors inside this Mac that only this user can open.

A socket is a file that two programs talk through. Both of Voi's doors, the one for the
Swift app and the one for the terminal, need the same three checks: is the caller the
same user, is somebody already using the door, and did a crashed Voi leave it behind?

Requirements: R13.4, R14.1, R17.5.
"""

import asyncio
import contextlib
import os
import stat
import struct
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Final

__all__ = ["SocketError", "is_same_user", "open_private"]

_LOCAL_PEERCRED: Final[int] = 1
_XUCRED_VERSION: Final[int] = 0
"""The only layout of macOS's answer that Voi knows how to read."""
_MAX_PATH: Final[int] = 103


class SocketError(Exception):
    """The door cannot be opened. The message is safe to show."""


def is_same_user(writer: asyncio.StreamWriter) -> bool:
    """Ask macOS which user is at the other end. Any doubt means no."""
    sock = writer.get_extra_info("socket")
    if sock is None:
        return False
    try:
        raw = sock.getsockopt(0, _LOCAL_PEERCRED, 76)
        version, user = struct.unpack_from("=II", raw)
    except (OSError, struct.error):
        return False
    return bool(version == _XUCRED_VERSION and user == os.getuid())


async def open_private(
    path: Path,
    answer: Callable[[asyncio.StreamReader, asyncio.StreamWriter], Awaitable[None]],
) -> asyncio.Server:
    """Open a socket for this user only, in a folder for this user only.

    Raises ``SocketError`` if another Voi has it, or if the path will not do.
    """
    if len(os.fsencode(path)) > _MAX_PATH:
        raise SocketError("the path to Voi's folder is too long for a socket")
    if _is_socket(path):
        await _clear_old(path)
    try:
        os.makedirs(path.parent, mode=0o700, exist_ok=True)
        _make_private(path.parent)
        server = await asyncio.start_unix_server(answer, path)
        # Others cannot reach it anyway: its folder is closed to them.
        os.chmod(path, 0o600)
    except OSError:
        raise SocketError("the private socket cannot be opened") from None
    return server


def _make_private(folder: Path) -> None:
    """Make sure the socket's folder is a real folder of this user, for them alone.

    The socket file is open to others for a moment after it is made, until its own
    permissions are set. A closed folder means nobody else can get to it meanwhile.
    """
    status = os.lstat(folder)
    if not stat.S_ISDIR(status.st_mode) or status.st_uid != os.getuid():
        raise SocketError("the socket's folder is not a private folder")
    if stat.S_IMODE(status.st_mode) & 0o077:
        os.chmod(folder, 0o700)


def _is_socket(path: Path) -> bool:
    """Return whether a socket is there already. Anything else there is an error."""
    try:
        mode = os.lstat(path).st_mode
    except FileNotFoundError:
        return False
    except OSError:
        raise SocketError("the private socket cannot be checked") from None
    if not stat.S_ISSOCK(mode):
        raise SocketError("something else is in the socket's place")
    return True


async def _clear_old(path: Path) -> None:
    """Remove a socket that a crashed Voi left, but never one in use."""
    try:
        _reader, writer = await asyncio.open_unix_connection(path)
    except OSError:
        with contextlib.suppress(OSError):
            os.unlink(path)
        return
    writer.close()
    raise SocketError("another Voi is already listening")
