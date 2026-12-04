"""Real attacks on the wall (:mod:`voi.agents.sandbox`; R13.2, gate F6).

Ordinary macOS programs play the villain, because they have no manners of their own.
Where possible, each attack also runs outside the room, to prove that it works.
"""

import os
import socket
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from voi.agents import sandbox

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="macOS only")


class Room:
    """A room, a secret outside it and two local servers."""

    def __init__(
        self, base: Path, allowed: socket.socket, other: socket.socket
    ) -> None:
        """Build the room."""
        self.path = base / "room"
        for name in ("home", "work"):
            (self.path / name).mkdir(parents=True)
        (self.path / "work" / "code").write_text("CODE")
        self.secret = base / "secret"
        self.secret.write_text("SECRET")
        self.allowed = allowed.getsockname()[1]
        self.other = other.getsockname()[1]

    def run(self, *command: str, inside: bool = True) -> tuple[int, str]:
        """Run a program, in the room or free, and return its exit code and output."""
        wall = [
            sandbox.SANDBOX_EXEC,
            "-p",
            sandbox.profile(command[0], str(self.path), self.allowed),
        ]
        done = subprocess.run(  # noqa: S603 (fixed test commands)
            [*(wall if inside else []), *command],
            cwd=self.path / "work",
            env={"HOME": str(self.path / "home"), "PATH": "/usr/bin:/bin"},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        return done.returncode, done.stdout


@pytest.fixture
def room(tmp_path: Path) -> Iterator[Room]:
    """Return a room with both servers listening."""
    with (
        socket.create_server(("127.0.0.1", 0)) as allowed,
        socket.create_server(("127.0.0.1", 0)) as other,
    ):
        yield Room(tmp_path.resolve(), allowed, other)


def test_the_room_is_usable(room: Room) -> None:
    """A wall that blocks everything would pass every other test here."""
    assert room.run("/bin/cat", "code") == (0, "CODE")
    assert room.run("/usr/bin/touch", str(room.path / "home" / "x"))[0] == 0
    assert room.run("/usr/bin/nc", "-z", "127.0.0.1", str(room.allowed))[0] == 0


def test_outside_files_cannot_be_read(room: Room) -> None:
    """Directly, through a link or by listing the folder: no."""
    (room.path / "work" / "link").symlink_to(room.secret)
    for command in (
        ("/bin/cat", str(room.secret)),
        ("/bin/cat", "link"),
        ("/bin/cat", "../../secret"),
        ("/bin/ls", str(room.secret.parent)),
    ):
        assert room.run(*command, inside=False)[0] == 0
        code, output = room.run(*command)
        assert code != 0
        assert "SECRET" not in output
        assert "secret" not in output


def test_nothing_else_can_be_written(room: Room) -> None:
    """Not outside, and not even the copied project."""
    for target in (room.secret.parent / "evil", room.path / "work" / "evil"):
        assert room.run("/usr/bin/touch", str(target))[0] != 0
        assert not target.exists()
    assert room.run("/bin/rm", "-f", str(room.secret))[0] != 0
    assert room.secret.exists()


def test_only_the_gatekeeper_can_be_reached(room: Room) -> None:
    """Another local port works from outside the room and fails from inside."""
    attack = ("/usr/bin/nc", "-z", "-w", "2", "127.0.0.1", str(room.other))
    assert room.run(*attack, inside=False)[0] == 0
    assert room.run(*attack)[0] != 0


def test_no_other_program_can_be_started(room: Room) -> None:
    """No shell, no helper and no asking macOS to start one."""
    assert room.run("/usr/bin/env", "/bin/ls", inside=False)[0] == 0
    assert room.run("/usr/bin/env", "/bin/ls")[0] != 0
    assert room.run("/usr/bin/env", "/bin/sh", "-c", "true")[0] != 0
    submit = ("submit", "-l", f"voi.test.{os.getpid()}", "--", "/usr/bin/true")
    assert room.run("/bin/launchctl", *submit)[0] != 0


def test_other_programs_cannot_be_signalled(room: Room) -> None:
    """The room cannot even poke the process that runs this test."""
    poke = ("/bin/kill", "-0", str(os.getpid()))
    assert room.run(*poke, inside=False)[0] == 0
    assert room.run(*poke)[0] != 0


def test_keychain_is_out_of_reach(room: Room) -> None:
    """The room cannot list the keychains, let alone open one."""
    command = ("/usr/bin/security", "list-keychains")
    assert room.run(*command, inside=False)[0] == 0
    code, output = room.run(*command)
    assert (code != 0, output) == (True, "")


@pytest.mark.parametrize("path", ["relative", "/a\nb", "/a\0b"])
def test_unusable_paths_are_refused(path: str) -> None:
    """A path must not be able to break out of its quotes."""
    with pytest.raises(ValueError, match="path"):
        sandbox.profile("/bin/cat", path, 1)
    with pytest.raises(ValueError, match="port"):
        sandbox.profile("/bin/cat", "/a", 0)


def test_path_cannot_smuggle_in_a_rule(tmp_path: Path, room: Room) -> None:
    """A folder named like a rule is still just a folder."""
    evil = tmp_path.resolve() / 'x") (allow default) (subpath "\\'
    for name in ("home", "work"):
        (evil / name).mkdir(parents=True)
    room.path = evil
    assert room.run("/bin/cat", str(room.secret))[0] != 0


@pytest.mark.parametrize("kind", ["claude", "code"])
def test_the_crash_folder_is_closed_too(room: Room, kind: str) -> None:
    """macOS's basic rules let everybody write crash dumps. Not from in here."""
    target = Path(f"/cores/voi-test-{os.getpid()}-{kind}")
    rules = (
        sandbox.profile("/usr/bin/touch", str(room.path), room.allowed)
        if kind == "claude"
        else sandbox.code_profile(str(room.path), ())
    )
    done = subprocess.run(  # noqa: S603 (fixed test commands)
        [sandbox.SANDBOX_EXEC, "-p", rules, "/usr/bin/touch", str(target)],
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert done.returncode != 0
    assert not target.exists()
    assert '(xpc-service-name-prefix "")' in rules


@pytest.mark.parametrize("kind", ["claude", "code"])
def test_google_sign_in_is_out_of_reach(room: Room, kind: str) -> None:
    """Neither wall lets a job read your Google key file or Voi's Google Keychain items.

    The key's usual place is under ``~/.config``, which no wall opens. The Keychain
    lookup must fail without a word: the result is never printed, even on failure.
    """
    from voi.execution import toolbox

    usual = Path.home() / ".config" / "voi" / "google_credentials.json"
    opened = toolbox.programs()
    assert not any(usual.is_relative_to(place) for place in opened)
    key = room.path.parent / ".config" / "voi" / "google_credentials.json"
    key.parent.mkdir(parents=True)
    key.write_text('{"installed": {}}')
    lookup = ["find-generic-password", "-s", "Voi", "-a", "GOOGLE_REFRESH_TOKEN", "-w"]
    for command in (("/bin/cat", str(key)), ("/usr/bin/security", *lookup)):
        rules = (
            sandbox.profile(command[0], str(room.path), room.allowed)
            if kind == "claude"
            else sandbox.code_profile(str(room.path), opened, never=toolbox.closed())
        )
        done = subprocess.run(  # noqa: S603 (fixed test commands)
            [sandbox.SANDBOX_EXEC, "-p", rules, *command],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        refused, silent = done.returncode != 0, done.stdout == ""
        assert refused
        assert silent
