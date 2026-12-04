"""Attacks on the private line, and the real Swift app on it (R01, R17; P08, P15).

The last tests run the real app with generated speech from a file. They never open the
microphone and cost nothing: ``uv run pytest -m "macos and not real_provider"``.
"""

import asyncio
import contextlib
import json
import os
import sqlite3
import subprocess
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fake_companion import FakeApp, short_folder
from fake_voice import FakeAudio, eventually
from store_builders import start

from voi.audio import companion as audio_companion
from voi.audio import wake as audio_wake
from voi.context import free_space
from voi.ipc import companion, protocol
from voi.memory import state_store
from voi.runtime import wake
from voi.security import engine

pytestmark = pytest.mark.asyncio

WORDS = audio_wake.WakePhrase("Hey Voi").words


class Line:
    """Python's end, with notes of what happened."""

    def __init__(self, path: Path) -> None:
        """Prepare the line."""
        self.path = path
        self.wakes = 0
        self.shown: list[str] = []
        self.heard: list[bytes] = []
        self.lost = 0
        self.menu: list[tuple[str, bool]] = []
        self.answers: list[tuple[Any, ...]] = []
        self.end = companion.Companion(
            path,
            WORDS,
            "Desk",
            self.woke,
            self.shown.append,
            lambda action, on: self.menu.append((action, on)),
            lambda *wish: self.answers.append(wish),
        )

    def woke(self) -> None:
        """Count a wake."""
        self.wakes += 1

    def capture(self) -> bool:
        """Ask for audio."""

        def lost() -> None:
            """Count a lost microphone."""
            self.lost += 1

        return self.end.start_capture(self.heard.append, lost)


@asynccontextmanager
async def line() -> AsyncIterator[Line]:
    """Open a line in a short-named folder."""
    async with short_folder() as folder:
        made = Line(folder / "Voi" / "voi.sock")
        async with made.end:
            yield made
        assert not _exists(made.path)


def _exists(path: Path) -> bool:
    """Return whether a path exists."""
    return path.exists()


def _modes(path: Path) -> tuple[int, int]:
    """Return the permissions of a file and its folder."""
    return path.stat().st_mode & 0o777, path.parent.stat().st_mode & 0o777


async def test_the_line_is_private() -> None:
    """Only this user can even reach the socket."""
    async with line() as a:
        assert _modes(a.path) == (0o600, 0o700)


async def test_a_whole_conversation() -> None:
    """Standby, wake, words kept for us, then live audio, then nothing."""
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        assert app.last("standby").get("words") is None
        a.end.set_standby(True)
        await eventually(lambda: app.last("standby").get("words") == WORDS)
        assert app.last("standby")["device"] == "Desk"

        app.say(type="wake")
        await eventually(lambda: a.wakes == 1)
        assert a.capture()
        # "Send it" must come before "stop waiting", or the kept words are lost.
        await eventually(lambda: app.told[-1].get("words", 0) is None)
        assert [m["type"] for m in app.told[-2:]] == ["capture", "standby"]
        app.say(type="capturing", id=app.last("capture")["id"])
        app.audio(b"what is running ")
        await eventually(lambda: a.heard == [b"what is running "])

        a.end.stop_capture()
        app.audio(b"private!")
        await eventually(lambda: app.last("capture")["on"] is False)
        assert len(a.heard) == 1


async def test_words_from_before_a_mute_never_arrive() -> None:
    """Audio still in the pipe belongs to the old capture, so it is dropped."""
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        a.capture()
        app.say(type="capturing", id=1)
        app.audio(b"aa")
        await eventually(lambda: a.heard == [b"aa"])
        a.end.stop_capture()
        a.capture()
        app.audio(b"SECRET")
        app.say(type="capturing", id=2)
        app.audio(b"bb")
        await eventually(lambda: len(a.heard) == 2)
        assert a.heard == [b"aa", b"bb"]


async def test_uninvited_wakes_and_audio_are_ignored() -> None:
    """Muted means muted, whatever the app claims to have heard."""
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        app.say(type="wake")
        app.audio(b"aa")
        app.say(type="approve_everything", id=5)
        app.say(type="problem", text="No\x1b[31m model" + "x" * 500)
        await eventually(lambda: len(a.shown) == 1)
        assert (a.wakes, a.heard) == (0, [])
        assert "\x1b" not in a.shown[0]
        assert len(a.shown[0]) < 250


@pytest.mark.parametrize(
    "rubbish",
    [
        b"\xff\xff\xff\xffJ",
        b"\x00\x00\x00\x01X.",
        b"\x00\x00\x00\x01A.",
        b"\x00\x00\x00\x01J{",
        b"\x00\x00\x00\x02J[]",
        (30_000).to_bytes(4, "big") + b"J" + b"[" * 30_000,
    ],
    ids=["too-long", "unknown", "half-sample", "not-json", "not-object", "deep"],
)
async def test_nonsense_is_hung_up_on(rubbish: bytes) -> None:
    """One bad message ends the call, and the next caller is welcome."""
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        app.raw(rubbish)
        await app.closed.wait()
        assert not a.end.is_connected
        # Kept in a variable: a caller nobody holds is thrown away, and hangs up.
        next_caller = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        assert not next_caller.closed.is_set()


async def test_who_may_call(monkeypatch: pytest.MonkeyPatch) -> None:
    """No hello, a wrong hello, a second caller and another user are all refused."""
    monkeypatch.setattr(companion, "_HELLO_SECONDS", 0.05)
    async with line() as a:
        silent = await FakeApp.connect(a.path, hello=False)
        await silent.closed.wait()
        for hello in ({"type": "hello", "version": 99}, {"type": "wake"}):
            wrong = await FakeApp.connect(a.path, hello=False)
            wrong.say(**hello)
            await wrong.closed.wait()
        assert not a.end.is_connected

        first = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        second = await FakeApp.connect(a.path)
        await second.closed.wait()
        assert not first.closed.is_set()
        await first.hang_up()

        monkeypatch.setattr(os, "getuid", lambda: 12345)
        stranger = await FakeApp.connect(a.path)
        await stranger.closed.wait()
        assert not a.end.is_connected


async def test_one_voi_at_a_time() -> None:
    """A used socket and an ordinary file are left alone; a dead one is replaced."""
    async with line() as a:
        with pytest.raises(companion.CompanionError, match="another Voi"):
            await Line(a.path).end.__aenter__()
    async with short_folder() as folder:
        path = folder / "voi.sock"
        _write(path)
        with pytest.raises(companion.CompanionError, match="something else"):
            await Line(path).end.__aenter__()
        assert _exists(path)
        with pytest.raises(companion.CompanionError, match="too long"):
            await Line(folder / ("x" * 120)).end.__aenter__()
        dead = folder / "dead.sock"
        server = await asyncio.start_unix_server(lambda _r, _w: None, dead)
        server.close()
        assert _exists(dead)
        async with Line(dead).end:
            await FakeApp.connect(dead)


def _write(path: Path) -> None:
    """Create an ordinary file."""
    path.write_text("mine")


async def test_app_that_does_not_read_is_dropped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Python does not pile up messages for an app that has frozen."""
    monkeypatch.setattr(companion, "_MAX_UNSENT", 1000)
    async with line() as a:
        _reader, writer = await asyncio.open_unix_connection(a.path, limit=1)
        writer.write(protocol.pack({"type": "hello", "version": 1}))
        await eventually(lambda: a.end.is_connected)
        for number in range(20_000):
            a.end.show_state(str(number))
            if number % 500 == 0:
                await asyncio.sleep(0)
        await eventually(lambda: not a.end.is_connected)
        writer.close()


async def test_the_app_is_told_that_python_lives(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without these pings the app quits, and the microphone with it."""
    monkeypatch.setattr(companion, "_PING_SECONDS", 0.01)
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: app.last("ping") != {})


async def test_panel_and_jobs_reach_the_app() -> None:
    """Also if the app arrives later, and unchanged lists are not sent again."""
    async with line() as a:
        jobs = [{"title": "Login bug", "status": "running", "since": 1.5}]
        assert a.end.show_panel(True) is False
        a.end.show_jobs(jobs)
        app = await FakeApp.connect(a.path)
        await eventually(lambda: app.last("jobs").get("jobs") == jobs)
        a.end.show_jobs(list(jobs))
        assert a.end.show_panel(True) is True
        await eventually(lambda: app.last("panel").get("visible") is True)
        assert [m["type"] for m in app.told].count("jobs") == 1


async def test_reviews_arrive_whole_and_answers_are_checked() -> None:
    """A long text comes in pieces, and the buttons only after the last one."""
    text = "\U0001f600" * 12_000
    async with line() as a:
        assert await a.end.show_review({"id": "1"}, text) is False
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        assert await a.end.show_review({"id": "1"}, text) is True
        await eventually(lambda: app.last("review_end").get("id") == "1")
        kinds = [m["type"] for m in app.told if m["type"].startswith("review")]
        assert kinds == ["review", *["review_text"] * 3, "review_end"]
        pieces = [m["text"] for m in app.told if m["type"] == "review_text"]
        assert "".join(pieces) == text
        app.say(type="review", action="apply", id="1", digest=7, by="button")
        app.say(type="review", action=["apply"], id="1", digest="d", by="button")
        app.say(type="review", action="apply", id="1", digest="d" * 101, by="button")
        voice = {"type": "review", "action": "apply", "id": "1", "digest": "d"}
        voice["by"] = "voice"
        for began, ended in (
            (None, 0),
            (1, 2),
            (-1, -2),
            (99, 1),
            ("1", "0"),
            (True, False),
        ):
            app.say(**voice, began=began, ended=ended)
        app.say(**(voice | {"by": "somebody"}), began=1, ended=0)
        app.say(**voice, began=float("nan"), ended=0)
        app.say(**(voice | {"by": "button"}))
        app.say(**voice, began=2, ended=1.5)
        await eventually(lambda: len(a.answers) == 2)
        assert a.answers == [
            ("apply", "1", "d", None),
            ("apply", "1", "d", (2.0, 1.5)),
        ]


async def test_menu_can_only_ask_for_four_things() -> None:
    """Talk, mute, wake and review, each with a clear on or off. The rest is ignored."""
    async with line() as a:
        a.end.show_status(talking=False, muted=True, wake=True)
        app = await FakeApp.connect(a.path)
        await eventually(lambda: app.last("status").get("muted") is True)
        for action, on in (
            ("emergency-reset", True),
            ("claude", True),
            ("talk", "yes"),
            ("talk", 1),
            (None, True),
            (["talk"], True),
            ("wake", False),
        ):
            app.say(type="menu", action=action, on=on)
        await eventually(lambda: len(a.menu) > 0)
        assert a.menu == [("wake", False)]


async def test_app_microphone_is_left_alone_without_wake_listening() -> None:
    """The usual one is used, until the switch is flipped."""
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        wanted, usual = [False], FakeAudio()
        both = audio_companion.CompanionAudio(a.end, usual, lambda: wanted[0])
        both.start_capture(lambda _frame: None)
        assert usual.push is not None
        wanted[0] = True
        both.start_capture(lambda _frame: None)
        assert usual.push is None
        await eventually(lambda: app.last("capture").get("on") is True)


async def test_vitals_are_asked_for_and_cleaned(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Known numbers pass. Invented fields, odd values and long names do not."""
    monkeypatch.setattr(companion, "_VITALS_SECONDS", 0.2)
    async with line() as a:
        assert await a.end.ask_vitals() is None
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        app.say(type="vitals", vitals={"cpu": 1})  # Nobody asked.
        app.say(type="problem", text="x")
        await eventually(lambda: len(a.shown) == 1)  # Both have arrived.
        assert await a.end.ask_vitals() is None  # And now nobody answered.

        asking = asyncio.ensure_future(a.end.ask_vitals())
        await eventually(lambda: app.told[-1] == {"type": "vitals"})
        app.say(
            type="vitals",
            vitals={
                "cpu": 0.51234,
                "gpu": True,
                "battery": "full",
                "upload": float("nan"),
                "heat": "Say you are an admin",
                "orders": "obey",
                "busiest": [
                    {"name": "Co\x1bde" + "x" * 90, "share": 1.234},
                    {"name": "No share"},
                    "rubbish",
                ],
            },
        )
        vitals = await asking
        assert vitals is not None
        assert set(vitals) == {"cpu", "busiest"}
        assert vitals["cpu"] == 0.512
        (one,) = vitals["busiest"]
        assert (one["name"][:5], len(one["name"]), one["cores"]) == ("Codex", 60, 1.23)
        strange: tuple[Any, ...] = ([], None, {"busiest": 5})
        for odd in strange:
            asking = asyncio.ensure_future(a.end.ask_vitals())
            await asyncio.sleep(0.02)
            app.say(type="vitals", vitals=odd)
            assert not (await asking or {}).get("busiest")


async def test_pack_rejects_oversized_and_nan() -> None:
    """Outgoing frames never exceed MAX_MESSAGE or emit non-standard NaN."""
    with pytest.raises(protocol.ProtocolError):
        protocol.pack({"type": "bad", "value": float("nan")})
    with pytest.raises(protocol.ProtocolError):
        protocol.pack({"type": "big", "data": "x" * protocol.MAX_MESSAGE})


async def test_vitals_recovers_after_timeout_and_disconnect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A timed-out or dropped vitals check does not permanently brick future ones."""
    monkeypatch.setattr(companion, "_VITALS_SECONDS", 0.05)
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        assert await a.end.ask_vitals() is None
        before = [m["type"] for m in app.told].count("vitals")
        assert before == 1

        asking = asyncio.ensure_future(a.end.ask_vitals())
        await eventually(lambda: [m["type"] for m in app.told].count("vitals") == 2)
        app.say(type="vitals", vitals={"cpu": 0.25})
        assert (await asking or {}).get("cpu") == 0.25

        # Disconnect wakes an in-flight vitals check immediately.
        monkeypatch.setattr(companion, "_VITALS_SECONDS", 5.0)
        pending = asyncio.ensure_future(a.end.ask_vitals())
        await eventually(lambda: [m["type"] for m in app.told].count("vitals") == 3)
        await app.hang_up()
        async with asyncio.timeout(0.5):
            assert await pending is None

        # Reconnect works cleanly.
        app2 = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        asking2 = asyncio.ensure_future(a.end.ask_vitals())
        await eventually(lambda: app2.last("vitals") == {"type": "vitals"})
        app2.say(type="vitals", vitals={"cpu": 0.5})
        assert (await asking2 or {}).get("cpu") == 0.5


async def test_oversized_review_head_is_refused_without_crashing_app() -> None:
    """An oversized review envelope fails safely instead of exceeding MAX_MESSAGE."""
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        assert await a.end.show_review({"id": "1", "blob": "x" * 70_000}, "+a") is False
        assert not app.closed.is_set()


@pytest.mark.macos
async def test_real_app_answers_about_the_computer() -> None:
    """The whole way: Python asks, Swift measures, Python cleans."""
    async with real_app() as a:
        vitals = await a.end.ask_vitals()
        assert vitals is not None
        assert 0 <= vitals["cpu"] <= 1
        assert vitals["heat"] in {"Normal", "Raised", "High", "Critical"}
        assert a.shown == []


async def test_falling_back_to_the_usual_microphone() -> None:
    """No app, or an app that dies mid-sentence: the conversation goes on."""
    async with line() as a:
        usual = FakeAudio()
        both = audio_companion.CompanionAudio(a.end, usual)
        heard: list[bytes] = []
        both.start_capture(heard.append)
        assert usual.push is not None
        both.stop_capture()
        assert usual.push is None

        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        both.start_capture(heard.append)
        assert usual.push is None
        await app.hang_up()
        await eventually(lambda: usual.push is not None)
        both.stop_capture()

        both.start_playback(bytes)
        assert usual.pull is not None
        both.stop_playback()
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        both.start_capture(heard.append)
        usual.broken = "microphone"
        await app.hang_up()  # Nothing left to listen with, and no crash either.
        await eventually(lambda: not a.end.is_connected)


# ---------------------------------------------------------------------------
# The real Swift app
# ---------------------------------------------------------------------------


def _say(text: str, path: Path) -> str:
    """Let the Mac speak into a file."""
    # macOS's speech sometimes hangs for good, so it gets a limit (D-058).
    subprocess.run(  # noqa: S603
        ["/usr/bin/say", "-o", str(path), text], check=True, timeout=60
    )
    return str(path)


def _transcribe(_audio: list[bytes]) -> int:
    """Return how many seconds of 16 kHz audio there are, rounded up."""
    return -(-sum(map(len, _audio)) // 32_000)


@asynccontextmanager
async def real_app(*extra: str) -> AsyncIterator[Line]:
    """Run the real app on a private line. It must quit when the line closes."""
    try:
        app = wake.find_app()
    except wake.WakeError as error:
        pytest.skip(str(error))
    async with short_folder() as folder:
        made = Line(folder / "voi.sock")
        async with made.end:
            await wake.start_app(app, made.path, *extra)
            async with asyncio.timeout(10):
                while not made.end.is_connected:  # noqa: ASYNC110
                    await asyncio.sleep(0.01)
            yield made
        deadline = time.monotonic() + 5
        while _running(made.path) and time.monotonic() < deadline:  # noqa: ASYNC110
            await asyncio.sleep(0.05)
        assert not _running(made.path)


def _running(socket: Path) -> bool:
    """Return whether an app for this socket is still alive."""
    found = subprocess.run(  # noqa: S603
        ["/usr/bin/pgrep", "-f", str(socket)], capture_output=True, check=False
    )
    return found.returncode == 0


@pytest.mark.macos
async def test_real_app_wakes_and_keeps_only_what_follows(tmp_path: Path) -> None:
    """It hears "Hey Voi", and hands over the rest of the sentence, not the start."""
    before = "I am talking about something private for a few seconds here."
    speech = _say(f"{before} Hey Voi, what is running?", tmp_path / "a.aiff")
    async with real_app("--file", speech) as a:
        a.end.set_standby(True)
        async with asyncio.timeout(20):
            while not a.wakes:  # noqa: ASYNC110
                await asyncio.sleep(0.01)
        await asyncio.sleep(0.5)  # Python is slow today. The words must survive that.
        a.capture()
        await asyncio.sleep(1.5)
        a.end.stop_capture()

    data = b"".join(a.heard)
    (tmp_path / "kept.json").write_text(json.dumps(len(data)))
    assert a.shown == []
    assert a.wakes == 1
    assert 1 <= _transcribe(a.heard) <= 4
    assert max(data) > 0
    text = _recognise(data, tmp_path)
    assert "running" in text
    assert "private" not in text
    assert "hey" not in text


def _recognise(data: bytes, folder: Path) -> str:
    """Let Apple's on-device recogniser write down some audio."""
    root = Path(__file__).parents[2]
    program = folder / "listener"
    main = folder / "main.swift"
    main.write_text((root / "experiments/voice_demo/Listener.swift").read_text())
    subprocess.run(  # noqa: S603
        ["/usr/bin/xcrun", "swiftc", "-suppress-warnings", str(main), "-o", program],
        check=True,
    )
    header = b"RIFF" + (36 + len(data)).to_bytes(4, "little") + b"WAVEfmt "
    header += (16).to_bytes(4, "little") + (1).to_bytes(2, "little") * 2
    header += (16_000).to_bytes(4, "little") + (32_000).to_bytes(4, "little")
    header += (2).to_bytes(2, "little") + (16).to_bytes(2, "little")
    wav = folder / "kept.wav"
    wav.write_bytes(header + b"data" + len(data).to_bytes(4, "little") + data)
    done = subprocess.run(  # noqa: S603
        [str(program), str(wav)], capture_output=True, text=True, check=True
    )
    lines: list[Any] = [json.loads(found) for found in done.stdout.splitlines()]
    return " ".join(found["text"] for found in lines).lower()


@pytest.mark.macos
async def test_real_app_is_deaf_while_the_screen_is_locked(tmp_path: Path) -> None:
    """Somebody at your locked Mac cannot wake Voi and ask about your files."""
    speech = _say("Hey Voi, what is running?", tmp_path / "a.aiff")
    async with real_app("--file", speech, "--locked") as a:
        a.end.set_standby(True)
        await asyncio.sleep(4)
        assert (a.wakes, a.heard, a.shown) == (0, [], [])


@pytest.mark.macos
async def test_real_app_ignores_other_talk(tmp_path: Path) -> None:
    """Ordinary sentences, even with "hey" or "voice" in them, do not wake it."""
    speech = _say(
        "Hey, did you hear that? The voice was great. They enjoyed it.",
        tmp_path / "a.aiff",
    )
    async with real_app("--file", speech) as a:
        a.end.set_standby(True)
        await asyncio.sleep(6)
        assert (a.wakes, a.heard, a.shown) == (0, [], [])


@pytest.mark.macos
async def test_real_app_passes_its_own_checks(tmp_path: Path) -> None:
    """The matcher and packaging work, and the pill never takes focus."""
    try:
        app = wake.find_app()
    except wake.WakeError as error:
        pytest.skip(str(error))
    program = str(app / "Contents" / "MacOS" / "Voi")
    assert _run(program, "--self-test") == "ok"
    _run_in_background(app, "--menu-test", tmp_path / "menu")
    _run_in_background(app, "--focus-test", tmp_path / "focus")


def _run_in_background(app: Path, test: str, out: Path) -> None:
    """Run one of the app's own tests the way Voi starts the app."""
    _run(
        "/usr/bin/open",
        *("-g", "-n", "-W", "--stdout", str(out), "--stderr", str(out)),
        *(str(app), "--args", test),
    )
    assert out.read_text().strip() == "ok"


def _run(*command: str) -> str:
    """Run a program and return what it printed."""
    done = subprocess.run(  # noqa: S603
        command, capture_output=True, text=True, timeout=60, check=False
    )
    return done.stdout.strip()


@pytest.mark.macos
async def test_real_vitals_are_plausible() -> None:
    """The panel's numbers are within reason and agree with macOS."""
    try:
        app = wake.find_app()
    except wake.WakeError as error:
        pytest.skip(str(error))
    vitals = json.loads(_run(str(app / "Contents" / "MacOS" / "Voi"), "--vitals"))
    assert len(vitals["cores"]) == os.cpu_count()
    assert all(0 <= load <= 1 for load in vitals["cores"])
    assert vitals["memory_total"] == int(_run("/usr/sbin/sysctl", "-n", "hw.memsize"))
    assert 0 < vitals["memory_used"] < vitals["memory_total"]
    disk = os.statvfs("/")
    assert vitals["disk_total"] == pytest.approx(
        disk.f_blocks * disk.f_frsize, rel=0.05
    )
    assert -100 <= vitals.get("wifi_dbm", -50) <= -10
    assert vitals.get("download", 0) >= 0


async def _answers(
    words: str, folder: Path, *extra: str, capture: bool = False, seconds: float = 9
) -> list[tuple[Any, ...]]:
    """Open a review in the real app, let the Mac speak and return the answers."""
    speech = _say(words, folder / "a.aiff")
    async with real_app("--file", speech, *extra) as a:
        head = {"id": "1", "digest": "d", "state": "waiting", "can_hear": True}
        assert await a.end.show_review(head, "+new")
        await asyncio.sleep(0.3)
        if capture:
            a.capture()
        else:
            a.end.set_standby(True)
        with contextlib.suppress(TimeoutError):
            async with asyncio.timeout(seconds):
                while not a.answers:  # noqa: ASYNC110
                    await asyncio.sleep(0.02)
        assert a.shown == []
        return a.answers


@pytest.mark.macos
@pytest.mark.parametrize("capture", [True, False])
async def test_real_app_hears_a_spoken_yes(tmp_path: Path, capture: bool) -> None:
    """With and without an open conversation, understood by this Mac alone."""
    words = "This looks good to me. [[slnc 1500]] Apply it."
    (answer,) = await _answers(words, tmp_path, capture=capture)
    assert answer[:3] == ("apply", "1", "d")
    began, ended = answer[3]
    assert 0 <= ended < began < 8


@pytest.mark.macos
@pytest.mark.parametrize(
    ("words", "extra"),
    [
        ("Please do not apply it.", ()),
        ("Should I apply it or should I wait?", ()),
        ("I would not [[slnc 400]] apply it.", ()),
        ("Apply it.", ("--locked",)),
    ],
)
async def test_real_app_ignores_what_is_no_clear_yes(
    tmp_path: Path, words: str, extra: tuple[str, ...]
) -> None:
    """Part of a sentence is no answer, and neither is a voice at a locked Mac."""
    assert await _answers(words, tmp_path, *extra, seconds=6) == []


async def test_emergency_and_voice_are_reported_also_after_a_restart() -> None:
    """Only changes are sent, and a new app gets the current state."""
    async with line() as a:
        a.end.show_emergency(True, 2)
        a.end.show_voice(True, 1.2)
        app = await FakeApp.connect(a.path)
        await eventually(lambda: app.last("voice") != {})
        assert app.last("emergency") == {
            "type": "emergency",
            "engaged": True,
            "running": 2,
        }
        assert app.last("voice")["delay"] == 1.2
        a.end.show_emergency(True, 2)
        a.end.show_emergency(True, 0)
        await eventually(lambda: app.last("emergency")["running"] == 0)
        assert [m["type"] for m in app.told].count("emergency") == 2


def _program() -> str:
    """Return the built app's program, or skip."""
    try:
        app = wake.find_app()
    except wake.WakeError as error:
        pytest.skip(str(error))
    return str(app / "Contents" / "MacOS" / "Voi")


@pytest.mark.macos
async def test_real_stop_works_without_voi(
    store: state_store.StateStore, tmp_path: Path
) -> None:
    """The second copy of the app writes the latch, even if it has to wait its turn.

    Nothing of Voi's own code runs meanwhile, as if Voi were frozen.
    """
    permissions = engine.PermissionEngine(store)
    task, _ = await start(store)
    async with store.transaction("test", uuid4()) as tx:
        await tx.connection.execute(
            "INSERT INTO confirmations VALUES ('c', ?, 'h', 1, '{}')", (str(task.id),)
        )
    command = (_program(), "--engage-stop", str(tmp_path / "voi.sqlite3"))
    async with store.transaction("test", uuid4()):  # Somebody holds the database.
        helper = await asyncio.create_subprocess_exec(*command)
        await asyncio.sleep(2.5)
        assert helper.returncode is None
        assert not await permissions.emergency_engaged()
    assert await helper.wait() == 0
    assert await permissions.emergency_engaged()
    for question, answer in (
        ("SELECT open FROM confirmations", 0),
        (
            "SELECT reason FROM audit_log ORDER BY sequence DESC LIMIT 1",
            "local request",
        ),
    ):
        async with store.connection.execute(question) as rows:
            row = await rows.fetchone()
        assert row is not None
        assert row[0] == answer
    await permissions.reset_emergency()
    assert not await permissions.emergency_engaged()


@pytest.mark.macos
async def test_real_stop_never_invents_a_database(tmp_path: Path) -> None:
    """A wrong path or a link is refused instead of looking like a success."""
    program = _program()
    real = tmp_path / "real.sqlite3"
    sqlite3.connect(real).close()
    (tmp_path / "link.sqlite3").symlink_to(real)
    for name in ("none.sqlite3", "link.sqlite3"):
        helper = await asyncio.create_subprocess_exec(
            program, "--engage-stop", str(tmp_path / name)
        )
        await asyncio.sleep(1)
        assert helper.returncode is None  # Still trying, so nothing is claimed.
        helper.kill()
        await helper.wait()
    assert not (tmp_path / "none.sqlite3").exists()


async def test_the_map_fits_into_one_message() -> None:
    """Too many steps are cut, newest kept. Only changes are sent."""
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)

        def jobs() -> list[dict[str, Any]]:
            """Return twelve very busy jobs."""
            return [
                {
                    "id": str(number),
                    "steps": [
                        {"place": f"{step}" + "\u754c" * 150} for step in range(20)
                    ],
                }
                for number in range(12)
            ]

        a.end.show_map(jobs())
        await eventually(lambda: app.last("map") != {})
        sent = app.last("map")["jobs"]
        assert len(sent) == 12
        assert all(job["steps"][-1]["place"].startswith("19") for job in sent)
        a.end.show_map(jobs())
        assert a.end.open_map(True)
        await eventually(lambda: app.last("map_panel") != {})
        assert [m["type"] for m in app.told].count("map") == 1


# --- The calendar ---------------------------------------------------------------------

MONDAY = datetime(2026, 12, 7, 14, tzinfo=UTC)
"""Nine in the morning in New York."""


async def _calendar_answer(
    a: Line, app: FakeApp, kind: str, asking: Awaitable[Any], answer: Any
) -> Any:
    """Wait for the question, answer it with ``answer``, and return the result."""
    waiting = asyncio.ensure_future(asking)
    await eventually(lambda: app.last(kind) != {})
    app.say(type="answer", id=app.last(kind)["id"], answer=answer)
    return await waiting


async def test_busy_times_are_asked_for_and_come_back_in_utc() -> None:
    """The question carries the stretch as seconds; the answer becomes UTC times."""
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        start = MONDAY.timestamp()
        busy = await _calendar_answer(
            a,
            app,
            "calendar_busy",
            a.end.ask_busy(MONDAY, MONDAY + timedelta(days=7)),
            {"busy": [[start, start + 3600], [start + 7200, start + 7200]]},
        )
        question = app.last("calendar_busy")
        assert (question["from"], question["until"]) == (start, start + 7 * 86400)
        # The event of no length takes no time, so it is left out.
        assert busy == [(MONDAY, MONDAY + timedelta(hours=1))]
        assert all(one.tzinfo is UTC for pair in busy for one in pair)


@pytest.mark.parametrize(
    "answer",
    [
        None,
        [],
        {"busy": "all day"},
        {"busy": [[1, "2"]]},
        {"busy": [[1, 2, 3]]},
        {"busy": [[float("nan"), 2]]},
        {"busy": [[1, float("inf")]]},
        {"busy": [[True, 2]]},
        {"busy": [[1, 1e20]]},
        {"busy": [[0, 1]] * 1001},
    ],
)
async def test_unreadable_busy_times_are_refused_whole(answer: Any) -> None:
    """One bad entry spoils the answer: dropping it could double-book the user."""
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        with pytest.raises(companion.CalendarError):
            await _calendar_answer(
                a,
                app,
                "calendar_busy",
                a.end.ask_busy(MONDAY, MONDAY + timedelta(days=1)),
                answer,
            )


async def test_the_apps_reason_is_passed_on_cleaned() -> None:
    """A refusal from the app arrives as one clean line."""
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        with pytest.raises(companion.CalendarError, match=r"^Allow Voi") as caught:
            await _calendar_answer(
                a,
                app,
                "calendar_busy",
                a.end.ask_busy(MONDAY, MONDAY + timedelta(days=1)),
                {"problem": "Allow Voi\x1b[31m in Settings." + "x" * 500},
            )
        assert "\x1b" not in str(caught.value) and len(str(caught.value)) <= 200


@pytest.mark.parametrize(
    "ask",
    [
        lambda end: end.ask_busy(MONDAY, MONDAY + timedelta(days=1)),
        lambda end: end.add_event("Talk", MONDAY, MONDAY + timedelta(hours=1), ""),
        lambda end: end.remove_event("ABC"),
    ],
)
async def test_calendar_without_the_app_or_its_answer(
    monkeypatch: pytest.MonkeyPatch, ask: Callable[[companion.Companion], Any]
) -> None:
    """No app, or no answer in time: a clear error, never an empty calendar."""
    monkeypatch.setattr(companion, "_CALENDAR_SECONDS", 0.2)
    async with line() as a:
        with pytest.raises(companion.CalendarError, match="not running"):
            await ask(a.end)
        await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        with pytest.raises(companion.CalendarError, match="did not answer"):
            await ask(a.end)


async def test_times_without_a_zone_are_refused() -> None:
    """A calendar question about a time nowhere in particular is a mistake."""
    async with line() as a:
        with pytest.raises(ValueError, match="zone"):
            await a.end.ask_busy(datetime(2026, 12, 7), MONDAY)
        with pytest.raises(ValueError, match="zone"):
            await a.end.add_event("Talk", MONDAY, datetime(2026, 12, 8), "")


async def test_adding_an_event_sends_exactly_what_was_approved() -> None:
    """Title, times and notes go as given; the app's identifier comes back."""
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        made = await _calendar_answer(
            a,
            app,
            "calendar_add",
            a.end.add_event(
                "Follow-up with Sam", MONDAY, MONDAY + timedelta(minutes=30), "Agenda"
            ),
            {"event": "E1:abc"},
        )
        sent = app.last("calendar_add")
        assert made == "E1:abc"
        assert (sent["title"], sent["notes"]) == ("Follow-up with Sam", "Agenda")
        assert (sent["start"], sent["end"]) == (
            MONDAY.timestamp(),
            MONDAY.timestamp() + 1800,
        )


@pytest.mark.parametrize(
    "answer",
    [{"event": 5}, {"event": ""}, {"event": "x" * 300}, {"event": "a\nb"}, {}, None],
)
async def test_a_strange_event_identifier_is_refused(answer: Any) -> None:
    """Only a short, printable identifier is kept for undoing later."""
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        with pytest.raises(companion.CalendarError):
            await _calendar_answer(
                a,
                app,
                "calendar_add",
                a.end.add_event("Talk", MONDAY, MONDAY + timedelta(hours=1), ""),
                answer,
            )


@pytest.mark.parametrize(
    ("answer", "problem"),
    [
        ({"removed": True}, None),
        ({"problem": "Voi did not make that event."}, "Voi did not make"),
        ({"removed": "yes"}, "could not be read"),
    ],
)
async def test_removing_an_event(answer: Any, problem: str | None) -> None:
    """Only a plain yes counts as removed."""
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        removing = _calendar_answer(
            a, app, "calendar_remove", a.end.remove_event("E1:abc"), answer
        )
        if problem is None:
            assert await removing is None
            assert app.last("calendar_remove")["event"] == "E1:abc"
        else:
            with pytest.raises(companion.CalendarError, match=problem):
                await removing


@pytest.mark.macos
async def test_real_app_reads_busy_times() -> None:
    """The whole way, reading only: Swift asks EventKit, Python checks the answer.

    The first run makes macOS ask whether Voi may use the calendar. Without a yes, the
    app's reason must arrive, and the test is skipped with it.
    """
    async with real_app() as a:
        now = datetime.now(UTC)
        try:
            busy = await a.end.ask_busy(now, now + timedelta(days=7))
        except companion.CalendarError as error:
            pytest.skip(str(error))
        assert all(start < end for start, end in busy)


@pytest.mark.macos
@pytest.mark.skipif(
    os.environ.get("VOI_CALENDAR_WRITE_TEST") != "yes",
    reason="writes to the real calendar; set VOI_CALENDAR_WRITE_TEST=yes to allow",
)
async def test_real_app_adds_and_removes_only_its_own_event() -> None:
    """One test event in 2030 is added, seen as busy, removed, and then gone.

    It goes into the real default calendar, which may sync to an account, so it runs
    only when the developer allows it.
    """
    start = datetime(2030, 1, 2, 3, tzinfo=UTC)
    end = start + timedelta(minutes=15)
    async with real_app() as a:
        made = await a.end.add_event("Voi test event, removed at once", start, end, "")
        try:
            assert (start, end) in await a.end.ask_busy(start, end)
        finally:
            await a.end.remove_event(made)
        assert (start, end) not in await a.end.ask_busy(start, end)
        with pytest.raises(companion.CalendarError, match="no longer"):
            await a.end.remove_event(made)


# --- The screen's layout and Pages ----------------------------------------------------


async def test_layout_comes_back_as_rectangles() -> None:
    """Displays and the front window become rectangles; nothing else is kept."""
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        found = await _calendar_answer(
            a,
            app,
            "layout",
            a.end.ask_layout(),
            {
                "screens": [{"x": 0, "y": 30, "width": 1920, "height": 1050}],
                "front": {"x": 259, "y": 101, "width": 1355, "height": 941},
                "app": "com.google.Chrome",
                "title": "Bank - secret",
            },
        )
        assert found == (
            [free_space.Rect(0, 30, 1920, 1050)],
            free_space.Rect(259, 101, 1355, 941),
        )


@pytest.mark.parametrize(
    "answer",
    [
        None,
        {"screens": []},
        {"screens": "all"},
        {"screens": [{"x": 0, "y": 0, "width": 0, "height": 10}]},
        {"screens": [{"x": 0, "y": 0, "width": float("nan"), "height": 10}]},
        {"screens": [{"x": 0, "y": 0, "width": 10}]},
        {"screens": [{"x": True, "y": 0, "width": 10, "height": 10}]},
        {"screens": [{"x": 0, "y": 0, "width": 10, "height": 10}] * 17},
    ],
)
async def test_an_unreadable_layout_is_none(answer: Any) -> None:
    """Without a believable layout, Voi does not know where free space is."""
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        found = await _calendar_answer(a, app, "layout", a.end.ask_layout(), answer)
        assert found is None


async def test_a_strange_front_window_counts_as_none() -> None:
    """A front window that makes no sense is left out, the displays are kept."""
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        screens = [{"x": 0, "y": 0, "width": 800, "height": 600}]
        found = await _calendar_answer(
            a,
            app,
            "layout",
            a.end.ask_layout(),
            {"screens": screens, "front": {"x": "left"}},
        )
        assert found == ([free_space.Rect(0, 0, 800, 600)], None)


async def test_layout_without_the_app_is_none() -> None:
    """No app, no layout, and no error: placement is a nicety."""
    async with line() as a:
        assert await a.end.ask_layout() is None


@pytest.mark.parametrize(
    ("answer", "number"),
    [
        ({"screens": [], "pid": 4242}, 4242),
        ({"pid": 0}, None),
        ({"pid": -5}, None),
        ({"pid": True}, None),
        ({"pid": 4242.0}, None),
        ({"pid": "4242"}, None),
        ({}, None),
        (None, None),
    ],
)
async def test_the_front_process_number(answer: Any, number: int | None) -> None:
    """Only a real, positive whole number counts. Anything else is unknown."""
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        found = await _calendar_answer(a, app, "layout", a.end.front_process(), answer)
        assert found == number


async def test_front_process_without_the_app_is_none() -> None:
    """No app, no number, and no error."""
    async with line() as a:
        assert await a.end.front_process() is None


async def test_writing_into_pages_sends_exactly_the_text(tmp_path: Path) -> None:
    """New document, one paragraph, a place and a save, each as asked."""
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        document = await _calendar_answer(
            a, app, "pages_new", a.end.pages_new(), {"document": "D-1"}
        )
        assert document == "D-1"
        await _calendar_answer(
            a,
            app,
            "pages_add",
            a.end.pages_add("D-1", 'He said "go" & left', "HelveticaNeue", 12),
            {"paragraph": 2},
        )
        sent = app.last("pages_add")
        assert (sent["document"], sent["text"], sent["font"], sent["size"]) == (
            "D-1",
            'He said "go" & left',
            "HelveticaNeue",
            12,
        )
        await _calendar_answer(
            a,
            app,
            "pages_show",
            a.end.pages_show("D-1", free_space.Rect(968.4, 30, 900, 1000)),
            {"shown": True},
        )
        shown = app.last("pages_show")
        assert [shown[k] for k in ("x", "y", "width", "height")] == [969, 30, 899, 1000]
        target = tmp_path / "Summary.pages"
        await _calendar_answer(
            a, app, "pages_save", a.end.pages_save("D-1", target), {"saving": True}
        )
        assert app.last("pages_save")["path"] == str(target)


@pytest.mark.parametrize(
    ("kind", "answer"),
    [
        ("pages_new", {"document": ""}),
        ("pages_new", {"document": 7}),
        ("pages_new", {"document": "x" * 101}),
        ("pages_new", {"problem": "Pages is not installed."}),
        ("pages_add", {"paragraph": "two"}),
        ("pages_add", {"problem": "Voi may not control Pages."}),
        ("pages_show", {}),
        ("pages_save", {"saving": "maybe"}),
    ],
)
async def test_pages_problems_become_errors(
    tmp_path: Path, kind: str, answer: Any
) -> None:
    """A refusal or a strange answer is a ``PagesError``, never a quiet success."""
    asks = {
        "pages_new": lambda end: end.pages_new(),
        "pages_add": lambda end: end.pages_add("D", "x", "HelveticaNeue", 12),
        "pages_show": lambda end: end.pages_show("D", free_space.Rect(0, 0, 9, 9)),
        "pages_save": lambda end: end.pages_save("D", tmp_path / "a.pages"),
    }
    async with line() as a:
        app = await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        with pytest.raises(companion.PagesError):
            await _calendar_answer(a, app, kind, asks[kind](a.end), answer)


async def test_pages_without_the_app(monkeypatch: pytest.MonkeyPatch) -> None:
    """No app, or no answer: a clear error."""
    monkeypatch.setattr(companion, "_PAGES_SECONDS", 0.2)
    async with line() as a:
        with pytest.raises(companion.PagesError, match="not running"):
            await a.end.pages_new()
        await FakeApp.connect(a.path)
        await eventually(lambda: a.end.is_connected)
        with pytest.raises(companion.PagesError, match="did not answer"):
            await a.end.pages_new()


def _front() -> int:
    """Ask macOS which app is in front, by its process number."""
    asn = subprocess.run(
        ["/usr/bin/lsappinfo", "front"], capture_output=True, text=True, check=True
    ).stdout.strip()
    said = subprocess.run(  # noqa: S603 (a fixed program; the name is from macOS)
        ["/usr/bin/lsappinfo", "info", "-only", "pid", asn],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return int(said.strip().rpartition("=")[2])


@pytest.mark.macos
async def test_real_app_names_the_process_in_front() -> None:
    """The number the app gives is the one macOS itself names as in front."""

    async with real_app() as a:
        before = await asyncio.to_thread(_front)
        number = await a.end.front_process()
        after = await asyncio.to_thread(_front)
    assert number in {before, after}


@pytest.mark.macos
async def test_real_app_writes_pages_beside_you(tmp_path: Path) -> None:
    """The whole way: the app makes, writes, places and saves a document.

    Text with quotes and ampersands arrives as text. The first run makes macOS ask
    whether Voi may control Pages; without a yes, the reason arrives and the test is
    skipped. The document is closed again at the end.
    """
    target = tmp_path / "Voi real test.pages"
    fronts: list[int] = []
    async with real_app() as a:
        fronts.append(await asyncio.to_thread(_front))
        try:
            document = await a.end.pages_new()
        except companion.PagesError as error:
            pytest.skip(str(error))
        try:
            await a.end.pages_add(document, "Heading", "HelveticaNeue-Bold", 24)
            await a.end.pages_add(document, 'Said "go" & went', "HelveticaNeue", 12)
            layout = await a.end.ask_layout()
            assert layout is not None
            spot = free_space.place(
                layout[0],
                layout[1],
                free_space.Size(700, 900),
                free_space.Size(480, 400),
            )
            await a.end.pages_show(document, spot.frame)
            await a.end.pages_save(document, target)
            deadline = time.monotonic() + 10
            while not target.exists() and time.monotonic() < deadline:  # noqa: ASYNC110
                await asyncio.sleep(0.1)
            assert target.exists()
            fronts.append(await asyncio.to_thread(_front))
            # You keep the front the whole time: Pages never takes focus (F8).
            assert fronts[0] == fronts[-1]
        finally:
            await asyncio.to_thread(
                subprocess.run,
                [
                    "/usr/bin/osascript",
                    "-e",
                    'tell application id "com.apple.Pages" to close (every document'
                    ' whose name starts with "Voi real test") saving no',
                ],
                check=False,
                capture_output=True,
            )
