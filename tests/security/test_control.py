"""The side door for the terminal, and people who should not use it (R14.1, R14.3)."""

import asyncio
import os
import struct
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fake_companion import short_folder
from fake_voice import FakeAudio, FakeProvider, eventually

from voi.core import models
from voi.ipc import control, protocol, sockets
from voi.memory import state_store
from voi.orchestration import orchestrator
from voi.runtime import foreground, switchboard
from voi.security import engine

pytestmark = pytest.mark.asyncio


class Door:
    """An open door that notes its questions."""

    def __init__(self, path: Path) -> None:
        """Build it."""
        self.path = path
        self.asked: list[dict[str, Any]] = []
        self.gate = asyncio.Event()
        self.gate.set()
        self.server = control.ControlServer(path, self.handle)

    async def handle(self, question: dict[str, Any]) -> dict[str, Any]:
        """Answer."""
        self.asked.append(question)
        await self.gate.wait()
        if question["type"] == "crash":
            raise RuntimeError("SECRET")
        return {"you said": question["type"]}


@asynccontextmanager
async def door() -> AsyncIterator[Door]:
    """Open a door and close it afterwards."""
    async with short_folder() as folder:
        made = Door(folder / "Voi" / "control.sock")
        async with made.server:
            yield made
        assert not _exists(made.path)


def _exists(path: Path) -> bool:
    """Return whether something is there."""
    return path.exists()


def _modes(path: Path) -> tuple[int, int]:
    """Return the permissions of the socket and its folder."""
    return path.stat().st_mode & 0o777, path.parent.stat().st_mode & 0o777


async def test_question_and_answer() -> None:
    """Only this user can reach it, and a crash inside reveals nothing."""
    async with door() as d:
        assert _modes(d.path) == (0o600, 0o700)
        assert await control.ask(d.path, "status", more=1) == {"you said": "status"}
        assert d.asked[0] == {"version": 1, "type": "status", "more": 1}
        answer = await control.ask(d.path, "crash")
        assert "SECRET" not in str(answer)
        assert answer is not None
        assert "did not work" in answer["error"]
    assert await control.ask(d.path, "status") is None


@pytest.mark.parametrize(
    "noise",
    [
        b"",
        b"GET / HTTP/1.1\r\n\r\n",
        b"\xff\xff\xff\xffJ",
        b"\x00\x00\x00\x02A\x00\x00",
        b"\x00\x00\x00\x02J[]",
        protocol.pack({"version": 2, "type": "status"}),
        protocol.pack({"type": "status"}),
    ],
)
async def test_nonsense_gets_no_answer(noise: bytes) -> None:
    """Wrong length, wrong kind, wrong version: hang up, and carry on for others."""
    async with door() as d:
        reader, writer = await asyncio.open_unix_connection(d.path)
        writer.write(noise)
        writer.write_eof()
        assert await reader.read() == b""
        writer.close()
        assert d.asked == []
        assert await control.ask(d.path, "status") is not None


async def test_other_users_and_crowds_are_turned_away(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A different user gets nothing, on either side. Nine visitors are one too many."""
    async with door() as d:
        d.gate.clear()
        waiting = [asyncio.ensure_future(control.ask(d.path, "x")) for _ in range(8)]
        await eventually(lambda: len(d.asked) == 8)
        with pytest.raises(control.ControlError):
            await control.ask(d.path, "x")
        d.gate.set()
        assert len(await asyncio.gather(*waiting)) == 8
        monkeypatch.setattr(sockets, "is_same_user", lambda _writer: False)
        with pytest.raises(control.ControlError, match="not this user"):
            await control.ask(d.path, "x")
        assert len(d.asked) == 8


async def test_places_that_are_taken() -> None:
    """A running Voi, a file and a long path are refused. A dead socket is replaced."""
    async with door() as d:
        with pytest.raises(sockets.SocketError, match="another Voi"):
            await control.ControlServer(d.path, d.handle).__aenter__()
        file = d.path.parent / "file"
        _write(file)
        for path, words in (
            (file, "something else"),
            (d.path.parent / ("x" * 100), "too long"),
        ):
            with pytest.raises(sockets.SocketError, match=words):
                await control.ControlServer(path, d.handle).__aenter__()
        dead = d.path.parent / "dead"
        old = await asyncio.start_unix_server(lambda _r, _w: None, dead)
        os.link(dead, d.path.parent / "kept")
        old.close()
        os.replace(d.path.parent / "kept", dead)
        async with control.ControlServer(dead, d.handle):
            assert await control.ask(dead, "hi") == {"you said": "hi"}


def _write(path: Path) -> None:
    """Create a file."""
    path.write_text("mine")


class Jobs:
    """Pretends to be the task tools."""

    def __init__(self) -> None:
        """Nothing cancelled yet."""
        self.cancelled: list[Any] = []

    async def stop_job(self, task_id: Any) -> orchestrator.CommandResult:
        """Note it."""
        self.cancelled.append(task_id)
        return orchestrator.CommandResult(
            accepted=True, status=models.TaskStatus.CANCELLING
        )


async def test_the_switchboard_offers_only_keyboard_things(
    store: state_store.StateStore,
) -> None:
    """Look, mute, cancel, stop. No approving, no granting, no resetting."""
    stage = foreground.Foreground(
        store,
        FakeProvider(),
        FakeAudio(),
        engine.PermissionEngine(store),
        lambda _line: None,
    )
    jobs, stopped = Jobs(), asyncio.Event()
    board = switchboard.Switchboard(stage, jobs, stopped.set)  # type: ignore[arg-type]
    ask = board.handle
    assert (await ask({"type": "status"}))["talking"] is False
    assert (await ask({"type": "mute"}))["muted"] is False  # There is nothing to mute.
    assert (await ask({"type": "unmute"}))["ok"] is True
    job = uuid4()
    assert (await ask({"type": "cancel", "task": str(job)}))["status"] == "cancelling"
    assert (await ask({"type": "cancel_all"}))["ok"] is True
    assert jobs.cancelled == [job, None]
    for strange in ("apply", "emergency_reset", "grant", "", None, 5, "menu"):
        assert "error" in await ask({"type": strange})
    assert "error" in await ask({"type": "cancel", "task": "../x"})
    assert not stopped.is_set()
    assert await ask({"type": "stop"}) == {"ok": True}
    assert stopped.is_set()


async def test_the_folder_is_made_private() -> None:
    """An existing folder open to others is closed. A link in its place is refused."""
    async with short_folder() as folder:
        place = folder / "open"
        place.mkdir(mode=0o755)
        place.chmod(0o755)
        async with control.ControlServer(place / "control.sock", Door(place).handle):
            assert _modes(place / "control.sock") == (0o600, 0o700)
        (folder / "elsewhere").mkdir(mode=0o700)
        (folder / "linked").symlink_to(folder / "elsewhere")
        with pytest.raises(sockets.SocketError, match="not a private folder"):
            await control.ControlServer(
                folder / "linked" / "control.sock", Door(folder).handle
            ).__aenter__()


class _Socket:
    """Answers the question "who is there?" with a made-up answer."""

    def __init__(self, version: int, user: int) -> None:
        """Remember the answer."""
        self.raw = struct.pack("=II", version, user) + bytes(68)

    def getsockopt(self, *_parts: int) -> bytes:
        """Give the answer."""
        return self.raw


class _Writer:
    """Only knows its socket."""

    def __init__(self, sock: _Socket | None) -> None:
        """Remember it."""
        self.sock = sock

    def get_extra_info(self, _name: str) -> _Socket | None:
        """Return the socket."""
        return self.sock


@pytest.mark.parametrize(
    ("version", "user", "same"),
    [(0, os.getuid(), True), (1, os.getuid(), False), (0, os.getuid() + 1, False)],
)
async def test_an_answer_in_an_unknown_layout_is_doubt(
    version: int, user: int, same: bool
) -> None:
    """Any doubt means no."""
    writer: Any = _Writer(_Socket(version, user))
    assert sockets.is_same_user(writer) is same
    assert not sockets.is_same_user(_Writer(None))  # type: ignore[arg-type]
