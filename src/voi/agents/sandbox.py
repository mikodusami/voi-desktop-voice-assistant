"""The wall: a macOS sandbox profile for one program in one room.

macOS enforces it, not the program inside, so it holds even if the agent turns evil or
just very creative. Everything is forbidden unless listed here:

- run: the one program, and nothing else;
- read: that program, the room and macOS's own basics;
- write: the room's ``home``, and the copied project only for editing jobs;
- network: one port on this Mac, where the gatekeeper lives.

.. warning::

   Apple calls ``sandbox-exec`` deprecated. It works today, and the security tests check
   it for real. If a macOS update breaks them, Claude must stay off.

   Known gaps: the program can ask whether an outside path exists and how big it is, and
   it can read public system files such as ``/etc/passwd``, which holds no passwords.

Requirements: R09, R13.2.
"""

import unicodedata
from collections.abc import Sequence
from typing import Final

__all__ = ["SANDBOX_EXEC", "code_profile", "profile"]

SANDBOX_EXEC: Final[str] = "/usr/bin/sandbox-exec"
"""The macOS program that builds the wall."""

_TIGHTER: Final[str] = """(deny file-write-create (prefix "/cores/"))
(deny mach-lookup (xpc-service-name-prefix ""))
"""
"""Taken back from macOS's basic rules, which every profile imports: creating files in
the folder for crash dumps, which every user may write, and the helper services inside
apps. Each deny names the same operation as the rule it takes back: a broad
``file-write*`` does not win over a narrow ``file-write-create``."""


def _quoted(path: str) -> str:
    """Write a path so that it cannot sneak a rule of its own into the profile."""
    if not path.startswith("/") or any(unicodedata.category(c) == "Cc" for c in path):
        raise ValueError("the path cannot be used in a sandbox profile")
    escaped = path.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def profile(
    executable: str,
    room: str,
    port: int,
    *,
    may_edit: bool = False,
    tool_port: int | None = None,
) -> str:
    """Return the rules for ``executable`` working in ``room``.

    Both paths must be real, with no links: macOS compares real paths, and a rule for a
    link guards nothing. Raises ``ValueError`` for a path or port that cannot be used.

    ``may_edit`` also opens the copied project for writing. The real one stays out of
    reach either way. ``tool_port`` opens one more port on this Mac, for Voi's own
    tools.
    """
    ports = [port] if tool_port is None else [port, tool_port]
    if not all(0 < one < 65_536 for one in ports):
        raise ValueError("the port is out of range")
    doors = " ".join(f'(remote ip "localhost:{one}")' for one in ports)
    program = _quoted(executable)
    writable = f"(subpath {_quoted(room + '/home')})"
    if may_edit:
        writable += f" (subpath {_quoted(room + '/work')})"
    return f"""(version 1)
(deny default)
(import "system.sb")
{_TIGHTER}(allow process-fork)
(allow process-exec* (literal {program}))
(allow sysctl-read)
(allow file-read-metadata)
(allow file-read* (literal {program}) (subpath {_quoted(room)}))
(allow file-write* {writable})
(allow network-outbound {doors})
"""


_SYSTEM: Final[tuple[str, ...]] = (
    "/bin",
    "/usr/bin",
    "/usr/lib",
    "/usr/libexec",
    "/usr/share",
    "/System",
    "/Library/Frameworks",
    "/Library/Developer/CommandLineTools",
)

_BARRED: Final[tuple[str, ...]] = (
    "/usr/bin/osascript",
    "/usr/bin/open",
    "/usr/bin/security",
    "/bin/launchctl",
    "/usr/bin/crontab",
    "/usr/bin/at",
)
"""Programs whose whole point is to make something else act. They already achieve
nothing in here. This is the second lock, and the last matching rule wins. They cannot
be read either, or a copy under another name would run."""


def code_profile(
    room: str,
    reads: Sequence[str],
    *,
    also: Sequence[str] = (),
    never: Sequence[str] = (),
    services: Sequence[str] = (),
) -> str:
    """Return the rules for a project's own code, which may start programs but not call.

    Unlike Claude, tests need to start other programs and write files. So they may run
    what they can read, and write anywhere in the room. In exchange they get no network
    at all, not even this Mac's own.

    ``reads`` are extra folders, such as installed packages. ``also`` are further
    folders that are treated like the room, and ``never`` stays closed whatever else is
    said. ``services`` are parts of macOS that the program may talk to; a project's own
    code gets none. All paths must be real. Raises ``ValueError`` for one that cannot be
    used.
    """
    inside = " ".join(f"(subpath {_quoted(path)})" for path in (room, *also))
    usable = " ".join(
        f"(subpath {_quoted(path)})" for path in dict.fromkeys((*_SYSTEM, *reads))
    )
    barred = " ".join(f"(literal {_quoted(path)})" for path in _BARRED)
    shut = " ".join(f"(subpath {_quoted(path)})" for path in never)
    doors = " ".join(f'(global-name "{name}")' for name in services)
    if any(not name.replace(".", "").isalnum() for name in services):
        raise ValueError("that is not the name of a service")
    opened = f"(allow mach-lookup {doors})\n" if doors else ""
    closed = f"(deny file-read-data process-exec* {shut})\n" if shut else ""
    return f"""(version 1)
(deny default)
(import "system.sb")
{_TIGHTER}(allow process-fork)
(allow signal (target same-sandbox))
(allow sysctl-read)
(allow ipc-posix-sem)
(allow file-read-metadata)
(allow file-read* process-exec* {inside} {usable})
(allow file-write* {inside})
(deny appleevent-send)
(deny file-read-data process-exec* {barred})
{closed}{opened}"""
