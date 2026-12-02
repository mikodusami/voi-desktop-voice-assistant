"""The wall: a macOS sandbox profile for one program in one room.

macOS enforces it, not the program inside, so it holds even if the agent turns evil or
just very creative. Everything is forbidden unless listed here:

- run: the one program, and nothing else;
- read: that program, the room and macOS's own basics;
- write: the room's ``home``, never the copied project;
- network: one port on this Mac, where the gatekeeper lives.

.. warning::

   Apple calls ``sandbox-exec`` deprecated. It works today, and the security tests check
   it for real. If a macOS update breaks them, Claude must stay off.

   Known gaps: the program can ask whether an outside path exists and how big it is, and
   it can read public system files such as ``/etc/passwd``, which holds no passwords.

Requirements: R09, R13.2.
"""

import unicodedata
from typing import Final

__all__ = ["SANDBOX_EXEC", "profile"]

SANDBOX_EXEC: Final[str] = "/usr/bin/sandbox-exec"
"""The macOS program that builds the wall."""


def _quoted(path: str) -> str:
    """Write a path so that it cannot sneak a rule of its own into the profile."""
    if not path.startswith("/") or any(unicodedata.category(c) == "Cc" for c in path):
        raise ValueError("the path cannot be used in a sandbox profile")
    escaped = path.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def profile(executable: str, room: str, port: int) -> str:
    """Return the rules for ``executable`` working in ``room``.

    Both paths must be real, with no links: macOS compares real paths, and a rule for a
    link guards nothing. Raises ``ValueError`` for a path or port that cannot be used.
    """
    if not 0 < port < 65_536:
        raise ValueError("the port is out of range")
    program = _quoted(executable)
    return f"""(version 1)
(deny default)
(import "system.sb")
(allow process-fork)
(allow process-exec* (literal {program}))
(allow sysctl-read)
(allow file-read-metadata)
(allow file-read* (literal {program}) (subpath {_quoted(room)}))
(allow file-write* (subpath {_quoted(room + "/home")}))
(allow network-outbound (remote ip "localhost:{port}"))
"""
