"""One Voi at a time, its diary and how its input ends (R13.4, R14.3, R16)."""

import asyncio
import io
import logging
import os
import select
import stat
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from voi import config
from voi.runtime import commands, instance, logs


def test_only_one_voi() -> None:
    """The second one is told, and the lock opens when the first one ends."""
    home = Path.home()
    assert not instance.is_running(home)
    with instance.only_one(home):
        assert instance.is_running(home)
        with pytest.raises(instance.AlreadyRunningError), instance.only_one(home):
            pass
    assert not instance.is_running(home)


@pytest.fixture
def _quiet_again() -> Iterator[None]:
    """Put Python's logging back as it was."""
    root, ours = logging.getLogger(), logging.getLogger("voi")
    before, levels = list(root.handlers), (root.level, ours.level)
    yield
    for handler in [one for one in root.handlers if one not in before]:
        root.removeHandler(handler)
        handler.close()
    root.setLevel(levels[0])
    ours.setLevel(levels[1])


@pytest.mark.usefixtures("_quiet_again")
def test_the_diary_is_private_and_discreet() -> None:
    """Only our own words get in, on one line each. Strangers are named, not quoted."""
    home = Path.home()
    assert logs.last_lines(home, 5) == ()
    logs.start(home, config.LoggingSettings())
    logs.start(home, config.LoggingSettings(level="WARNING"))
    logging.getLogger("voi.x").warning("ours\n\x1b[31m %s", "again")
    logging.getLogger("voi.x").info("too quiet")
    logging.getLogger("google.genai").error("key=SECRET")
    logging.getLogger("google.genai").warning("also SECRET")
    lines = logs.last_lines(home, 5)
    assert len(lines) == 2
    assert lines[0].endswith("WARNING voi.x: ours[31m again")
    assert lines[1].endswith("ERROR google.genai: a library reported a problem")
    path = logs.folder(home) / "voi.log"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert logs.last_lines(home, 1) == lines[1:]
    assert logs.last_lines(home, 0) == ()


def test_keyboard_lines_and_the_end() -> None:
    """Enter is an empty line, not the end. Closing ends a wait by itself."""
    reading, writing = os.pipe()
    with os.fdopen(reading) as stream:
        keyboard = commands.Keyboard(stream)
        os.write(writing, b"\nm\nhalf")
        assert [keyboard.read(), keyboard.read()] == ["\n", "m\n"]
        threading.Timer(0.05, keyboard.close).start()
        began = time.monotonic()
        assert keyboard.read() == ""
        assert time.monotonic() - began < 2
        fresh = commands.Keyboard(stream)
        os.close(writing)
        assert fresh.read() == ""


def test_a_huge_line_is_thrown_away(monkeypatch: pytest.MonkeyPatch) -> None:
    """Something pasted by mistake is dropped up to its end. The next line counts."""
    monkeypatch.setattr(commands, "_LONGEST", 100)
    reading, writing = os.pipe()
    with os.fdopen(reading) as stream:
        keyboard = commands.Keyboard(stream)
        os.write(writing, b"x" * 300)
        os.write(writing, b"y" * 50 + b"\nstatus\n")
        assert keyboard.read() == "status\n"
        assert len(keyboard._rest) <= 100
        os.close(writing)
        assert keyboard.read() == ""


def test_a_terminal_that_breaks_while_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    """Waiting for a key can fail too. That is the end, not a crash."""
    reading, writing = os.pipe()
    with os.fdopen(reading) as stream:

        def broken(*_parts: object) -> None:
            """Be a terminal window that was closed."""
            raise OSError("gone")

        monkeypatch.setattr(select, "select", broken)
        assert commands.Keyboard(stream).read() == ""
    os.close(writing)


def test_keyboard_without_a_real_file() -> None:
    """Tests and odd terminals have streams that only pretend to be files."""
    keyboard = commands.Keyboard(io.StringIO("q\nrest\n"))
    assert keyboard.read() == "q\n"
    keyboard.close()
    assert keyboard.read() == ""


@pytest.mark.asyncio
async def test_background_input_waits_for_the_end() -> None:
    """No lines, ever. Just the end."""
    over = asyncio.Event()

    async def collect() -> list[str]:
        """Take every line there is."""
        return [line async for line in commands.until(over)]

    waiting = asyncio.ensure_future(collect())
    await asyncio.sleep(0.01)
    assert not waiting.done()
    over.set()
    assert await waiting == []
