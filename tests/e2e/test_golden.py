"""The demonstration, from start to finish, three times over (R01 to R16; P01 to P14).

Real here: the conversation's logic, the task engine, the permissions, the database,
the macOS sandbox, the project's tests and Claude Code itself. Fake: the microphone,
Gemini, Google and Anthropic. So it costs nothing, and it does not prove that the real
services behave.
"""

import asyncio
import os
import shutil
import sys
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest
from fake_anthropic import FakeAnthropic
from fake_voice import FakeAudio, FakeProvider, eventually
from pydantic import SecretStr

from voi import config
from voi.conversation import file_tools
from voi.events import bus
from voi.execution import file_map, research, suite
from voi.memory import ledger, notices, state_store
from voi.notifications import announcer
from voi.runtime import delegation, foreground
from voi.security import engine
from voi.voice import provider
from voi.voice import session as voice_session

pytestmark = [pytest.mark.asyncio, pytest.mark.macos]

LOST = provider.ProviderError("lost", retryable=True)


class Parrot:
    """The Mac's own voice, on paper."""

    def __init__(self) -> None:
        """Nothing said yet."""
        self.said: list[str] = []

    async def speak(self, text: str) -> None:
        """Say it."""
        self.said.append(text)


def _recipe(_folder: str) -> suite.Plan:
    """Test the pretend project with this repository's own Python."""
    return suite.Plan(
        name="pytest",
        command=(sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"),
        reads=(os.path.realpath(sys.prefix), os.path.realpath(sys.base_prefix)),
        verdicts={0: "The tests passed.", 1: "Some tests failed."},
    )


async def _search(_question: str) -> research.Findings:
    """Be Google, with receipts."""
    await asyncio.sleep(0.2)
    return research.Findings(
        "Library A is the better choice.",
        (research.Source("A", "https://a.example/docs"),),
        read=100,
        written=50,
    )


class Scene:
    """A complete Voi with a user at the microphone."""

    def __init__(self) -> None:
        """Collect what happens."""
        self.audio = FakeAudio()
        self.gemini = FakeProvider()
        self.voice = Parrot()
        self.shown: list[str] = []
        self.keys: asyncio.Queue[str | None] = asyncio.Queue()
        self.calls = 0
        self.store: state_store.StateStore
        self.permissions: engine.PermissionEngine

    async def lines(self) -> AsyncIterator[str]:
        """Yield typed lines."""
        while (line := await self.keys.get()) is not None:
            yield line

    async def use(self, name: str, **arguments: Any) -> dict[str, Any]:
        """Let Gemini use a function, and return the answer it gets."""
        self.calls += 1
        call = f"call-{self.calls}"
        line = self.gemini.connections[-1]
        line.emit(provider.ToolCall(call, name, arguments))
        await eventually(lambda: any(i == call for i, _ in line.responses))
        return next(dict(answer) for i, answer in line.responses if i == call)

    async def until(self, task: str, *wanted: str) -> dict[str, Any]:
        """Ask about a job until it has one of the wanted states."""
        async with asyncio.timeout(60):
            while True:
                answer = await self.use("check_task", task_id=task)
                if answer["status"] in wanted:
                    return answer
                await asyncio.sleep(0.05)


@asynccontextmanager
async def scene(
    store: state_store.StateStore, base: Path, fake: FakeAnthropic
) -> AsyncIterator[Scene]:
    """Build everything the way ``voi start`` does, and take it down again."""
    program = shutil.which("claude")
    if program is None:
        pytest.skip("Claude Code is not installed")
    made = Scene()
    made.store = store
    places = file_map.FileMap([str(base)])
    keeper: list[engine.PermissionEngine] = []
    settings = config.VoiSettings()
    book = ledger.Ledger(store, lambda: 20.0)
    policies = delegation.make_policies(
        store,
        lambda: keeper[0],
        settings,
        delegation.Setup(str(_real(Path(program))), SecretStr("sk-fake")),
        SecretStr("fake"),
        True,
        base.parent / "reports",
        book,
    )
    parts: dict[str, Any] = {name: one.executor for name, one in policies.items()}
    parts["research"]._search = _search
    parts["tests"]._choose = _recipe
    parts["claude"]._connect = fake.connect
    made.permissions = engine.PermissionEngine(
        store, delegation.grant_template(places.places, policies)
    )
    keeper.append(made.permissions)
    async with delegation.delegation(
        store, made.permissions, settings, policies, places, None, None, book
    ) as tasks:
        wires = bus.EventBus(store.events_after)
        store.set_commit_listener(wires.notify)
        herald = announcer.Announcer(
            store,
            wires,
            made.voice,
            made.shown.append,
            made.permissions.emergency_engaged,
            window_seconds=0.1,
            gap_seconds=0.05,
        )
        talking = asyncio.ensure_future(herald.run())
        stage = foreground.Foreground(
            store,
            made.gemini,
            made.audio,
            made.permissions,
            made.shown.append,
            limits=voice_session.SessionLimits(retry_delays=(0.01, 0.01, 0.01)),
            latch_seconds=0.02,
            tasks=tasks,
            announcer=herald,
            looking=file_tools.FileTools(places, made.permissions),
            book=book,
            notices=notices.Notices(store),
        )
        running = asyncio.ensure_future(stage.run(made.lines()))
        try:
            yield made
        finally:
            made.keys.put_nowait(None)
            await running
            talking.cancel()
            await asyncio.gather(talking, return_exceptions=True)
            fake.close()


def _real(path: Path) -> Path:
    """Return a path without links."""
    return path.resolve()


def _mode(path: str) -> int:
    """Return a file's permissions."""
    return os.stat(path).st_mode & 0o777


def _project(base: Path, *, passes: bool = True) -> Path:
    """Create the shop, with or without a bug that its tests notice."""
    shop = base / "work" / "shop"
    shop.mkdir(parents=True)
    (shop / "total.py").write_text(f"def total(): return {3 if passes else 4}\n")
    (shop / "test_total.py").write_text(
        "from total import total\ndef test_it():\n    assert total() == 3\n"
    )
    return shop


def _saw(made: Scene, text: str) -> Callable[[], bool]:
    """Return a question: has this been shown?"""
    return lambda: any(text in line for line in made.shown)


@pytest.mark.parametrize("take", range(3))
async def test_golden_workflow(
    store: state_store.StateStore, tmp_path: Path, take: int
) -> None:
    """Three real jobs at once, a lost line, questions meanwhile, and spoken results."""
    base = _real(tmp_path)
    shop = _project(base, passes=take % 2 == 0)
    before = {path.name: path.read_bytes() for path in shop.iterdir()}
    fake = FakeAnthropic(
        ("Read", {"file_path": "total.py"}), ("Glob", {"pattern": "*"})
    )
    async with scene(store, base / "work", fake) as s:
        s.keys.put_nowait("\n")
        await eventually(_saw(s, "[connected]"))
        (found, *_rest) = (await s.use("find_files", words="shop", kind="folder"))[
            "matches"
        ]
        ticket = found["ticket"]
        jobs = [
            await s.use(
                "delegate_to_claude",
                title="Wrong total",
                objective="Find out why the total is wrong",
                folder_ticket=ticket,
            ),
            await s.use("research_web", title="Libraries", question="A or B?"),
            await s.use("run_tests", folder_ticket=ticket),
        ]
        assert all(job["accepted"] for job in jobs)

        # The line drops in the middle. The jobs do not care, and the talk goes on.
        s.gemini.connections[-1].emit(LOST)
        await eventually(lambda: len(s.gemini.connections) == 2)
        s.gemini.connections[-1].emit(
            provider.InputText("How is it going?"),
            provider.AudioOut(b"\0" * 480),
            provider.Interrupted(),
        )
        claude, web, tests = [
            await s.until(job["task_id"], "completed", "failed") for job in jobs
        ]
        assert claude["status"] == web["status"] == tests["status"] == "completed"
        assert "The bug is in a.py." in claude["report_from_claude_unverified"]
        assert "Library A" in web["answer_from_the_web_unverified"]
        verdict = "The tests passed." if take % 2 == 0 else "Some tests failed."
        assert tests["verdict_from_the_exit_code_then_output"].startswith(verdict)
        listed = await s.use("list_tasks")
        assert len(listed["tasks"]) == 3
        assert s.voice.said == []  # One voice at a time.

        s.keys.put_nowait("\n")
        await eventually(_saw(s, "Conversation over"))
        await eventually(lambda: len(s.voice.said) >= 1)
        assert "Wrong total is done." in s.voice.said[0]
        assert f"Tests of shop: {verdict}" in s.voice.said[0]
    for task in await store.list_tasks():
        (report,) = await store.list_artifacts(task.id)
        assert _mode(report.path) == 0o600
    assert {path.name: path.read_bytes() for path in shop.iterdir()} == before
    assert await store.list_live() == ()


async def test_cancel_and_red_button(
    store: state_store.StateStore, tmp_path: Path
) -> None:
    """One job is cancelled, the others carry on, and the button ends everything."""
    base = _real(tmp_path)
    shop = _project(base)
    (shop / "test_slow.py").write_text("import time\ndef test_x(): time.sleep(60)\n")
    fake = FakeAnthropic(*[("Glob", {"pattern": "*"})] * 3)
    async with scene(store, base / "work", fake) as s:
        s.keys.put_nowait("\n")
        await eventually(_saw(s, "[connected]"))
        (found, *_rest) = (await s.use("find_files", words="shop", kind="folder"))[
            "matches"
        ]
        first = await s.use("run_tests", folder_ticket=found["ticket"])
        second = await s.use("run_tests", folder_ticket=found["ticket"])
        for job in (first, second):
            await s.until(job["task_id"], "running")
        await asyncio.sleep(0.5)
        await s.use("cancel_task", task_id=first["task_id"])
        await s.until(first["task_id"], "cancelled")
        assert (await s.until(second["task_id"], "running", "failed"))["status"] == (
            "running"
        )
        await s.permissions.engage_emergency()
        await eventually(_saw(s, "Emergency stop"))
        await eventually(lambda: s.audio.push is None)
        async with asyncio.timeout(15):
            while await store.list_live():  # noqa: ASYNC110 (no event for "all gone")
                await asyncio.sleep(0.05)
        s.keys.put_nowait("\n")
        await eventually(_saw(s, "voi emergency-reset"))
    async with store.connection.execute(
        "SELECT count(*) FROM managed_processes WHERE ended = 0"
    ) as rows:
        row = await rows.fetchone()
    assert row is not None
    assert row[0] == 0
