"""The workbench's tools on their own, without Claude (R20; P14).

The whole way, with the real Claude Code, is in ``test_handyman.py``.
"""

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from uuid import uuid4

import pytest
from fake_google import FakeGoogle, Passes
from store_builders import CORRELATION, make_attempt, make_task

from voi.agents import handyman, toolserver
from voi.execution import (
    google_api,
    google_tools,
    pages_tools,
    research,
    steps,
    toolbox,
)
from voi.memory import state_store
from voi.orchestration import executor
from voi.runtime import asking, delegation
from voi.security import engine
from voi.security import models as security_models


class Owner:
    """The parts of a Handyman that the bench uses."""

    def __init__(self) -> None:
        """Allow everything, and count the questions."""
        self.asked: list[str] = []
        self._board = steps.StepBoard()
        self._processes = None
        self._book = None
        self._prices = None
        self._search_model = "m"
        self._searched: dict[Any, int] = {}
        self._unproved: set[Any] = set()
        self._pages: Any = lambda: None
        self._google: Any = lambda: None
        self._asks: Any = None
        self.decisions: list[Any] = []

        async def authorize(_context: Any, operation: Any) -> Any:
            """Say yes, and remember what was asked."""
            self.decisions.append(operation)
            return SimpleNamespace(decision=security_models.Decision.ALLOW)

        self._permissions: Any = lambda: SimpleNamespace(authorize=authorize)

        async def search(question: str) -> research.Findings:
            """Be Google."""
            self.asked.append(question)
            source = research.Source("A", "https://a.example")
            return research.Findings("Four.", (source,), read=1, written=1)

        self._search = search


def _bench(owner: Owner, room: Path, attempt: Any, token: Any) -> Any:
    """Return a bench in a fresh room."""
    room.mkdir()
    (room / "work").mkdir()
    context = security_models.ExecutionContext(
        task_id=uuid4(), attempt_id=attempt, revision=1
    )
    task = SimpleNamespace(id=context.task_id)
    return handyman._Bench(owner, str(room), task, context, token)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_a_command_that_may_still_run_ends_the_job(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its work cannot be trusted, so the job is cancelled and marked."""

    async def run(*_parts: Any) -> Any:
        """Be a command whose end could not be proved."""
        return SimpleNamespace(verified=False)

    monkeypatch.setattr(toolbox, "run", run)
    owner, attempt, token = Owner(), uuid4(), executor.CancellationToken()
    bench = _bench(owner, tmp_path / "room", attempt, token)
    with pytest.raises(toolserver.ToolError, match="Job ended"):
        await bench._command({"command": "sleep 100 &"})
    assert token.is_cancelled
    assert attempt in owner._unproved


@pytest.mark.asyncio
async def test_the_question_limit_is_per_job(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A second model at a fresh bench does not get five new questions."""

    async def settle(search: Any, question: str, *_parts: Any) -> research.Findings:
        """Search, without the household book."""
        found: research.Findings = await search(question)
        return found

    monkeypatch.setattr(research, "search_and_settle", settle)
    owner, attempt = Owner(), uuid4()
    first = _bench(owner, tmp_path / "a", attempt, executor.CancellationToken())
    second = _bench(owner, tmp_path / "b", attempt, executor.CancellationToken())
    for bench in (first, first, first, second, second):
        assert "Four." in await bench._web({"question": "q"})
    with pytest.raises(toolserver.ToolError, match="No more"):
        await second._web({"question": "q"})
    assert len(owner.asked) == 5


@pytest.mark.asyncio
async def test_odd_answers_from_claude(tmp_path: Path) -> None:
    """Nothing, a number or a stopped job: no search is paid for "None"."""
    owner, token = Owner(), executor.CancellationToken()
    bench = _bench(owner, tmp_path / "room", uuid4(), token)
    for given in ({"question": None}, {"question": 4}, {}):
        with pytest.raises(toolserver.ToolError, match="one question"):
            await bench._web(given)
    with pytest.raises(toolserver.ToolError, match="Give a path"):
        await bench._document({"path": None})
    token.cancel()
    with pytest.raises(toolserver.ToolError, match="stopped"):
        await bench._web({"question": "q"})
    assert owner.asked == []


@pytest.mark.asyncio
async def test_execute_reports_an_unproved_stop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The job's own answer does not count when a command may still run."""
    made: Any = object.__new__(handyman.Handyman)
    made._searched, made._unproved = {}, set()
    attempt = SimpleNamespace(id=uuid4())

    async def job(*_parts: Any) -> str:
        """Finish, after a command whose end was not proved."""
        made._unproved.add(attempt.id)
        made._searched[attempt.id] = 3
        return "done"

    monkeypatch.setattr(made, "_execute", job)
    with pytest.raises(RuntimeError, match="proved"):
        await made.execute(None, attempt, None)
    assert made._unproved == set()
    assert made._searched == {}


def _room(work: Path) -> None:
    """Fill a room with products, downloads and a secret."""
    for name, text in {
        "dist/app.js": "built",
        "coverage/index.html": "report",
        "build/out.bin": "b",
        "node_modules/x/index.js": "downloaded",
        "__PyCache__/y.pyc": "cached",
        ".venv/bin/python": "env",
        "notes.md": "notes",
        ".env": "SECRET",
    }.items():
        (work / name).parent.mkdir(parents=True, exist_ok=True)
        (work / name).write_text(text)


def test_products_are_kept_and_downloads_left_behind(tmp_path: Path) -> None:
    """A job's own build, dist and coverage are its results. Nothing is deleted."""
    work, place = tmp_path / "work", tmp_path / "results"
    work.mkdir()
    _room(work)
    place.mkdir()
    (place / "old.txt").write_text("from an earlier try")
    kept = handyman._keep(work, place, lambda: False)
    assert kept.names == [
        "notes.md",
        "build/out.bin",
        "coverage/index.html",
        "dist/app.js",
    ]
    assert kept.left_behind == {".venv", "node_modules", "__PyCache__"}
    assert not (place / "old.txt").exists()
    assert (work / "node_modules" / "x" / "index.js").exists()
    said = kept.describe(place)
    assert said.startswith("4 files were made: notes.md, build/out.bin")
    assert "programs fill them: .venv, __PyCache__, node_modules." in said


def test_the_limits_count_what_was_kept_already(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The size limit is for everything together, not for each file."""
    work, place = tmp_path / "work", tmp_path / "results"
    work.mkdir()
    for name in ("a", "b", "c"):
        (work / name).write_bytes(b"x" * 600)
    monkeypatch.setattr(handyman, "_MOST_BYTES", 1000)
    kept = handyman._keep(work, place, lambda: False)
    assert kept.names == ["a"]
    assert kept.refused == 2  # b and c no longer fit, so they are too big now.
    assert "2 files were not kept" in kept.describe(place)
    monkeypatch.setattr(handyman, "_MOST_BYTES", 1200)
    kept = handyman._keep(work, place, lambda: False)
    assert kept.names == ["a", "b"]
    assert kept.full
    assert "at most" in kept.describe(place)
    monkeypatch.setattr(handyman, "_MOST_RESULTS", 1)
    assert handyman._keep(work, place, lambda: False).names == ["a"]


def test_a_stopped_job_stops_copying(tmp_path: Path) -> None:
    """Asked between files, so a stop is noticed quickly."""
    work, place = tmp_path / "work", tmp_path / "results"
    work.mkdir()
    for name in ("a", "b", "c"):
        (work / name).write_text(name)
    asked: list[bool] = []

    def stopped() -> bool:
        """Stop after the first file."""
        asked.append(True)
        return len(asked) > 1

    assert handyman._keep(work, place, stopped).names == ["a"]
    assert handyman._Kept().describe(place) == "No files were made."


@pytest.mark.asyncio
async def test_pages_tools_only_with_the_app_and_only_through_the_engine(
    tmp_path: Path,
) -> None:
    """Without the app, no Pages tools. With it, three, and each step is asked first."""
    owner = Owner()
    plain = _bench(owner, tmp_path / "a", uuid4(), executor.CancellationToken())
    assert not any(tool.name.startswith("pages_") for tool in plain.tools)

    class App:
        """A Pages that agrees to everything and keeps nothing."""

        async def ask_layout(self) -> None:
            """Do not know the screen."""

        async def pages_new(self) -> str:
            """Make a document."""
            return "D"

        async def pages_add(self, *_parts: Any) -> None:
            """Add nothing."""

    owner._pages = App
    bench = _bench(owner, tmp_path / "b", uuid4(), executor.CancellationToken())
    offered = {tool.name: tool for tool in bench.tools}
    assert {"pages_start", "pages_write", "pages_finish"} <= set(offered)
    await offered["pages_start"].work({"title": "Brief"})
    (asked,) = owner.decisions
    assert (asked.tool, asked.summary) == (pages_tools.TOOL, "start a Pages document")
    assert pages_tools.TOOL in handyman.ALLOWANCE.tools


@pytest.mark.asyncio
async def test_google_tools_only_when_signed_in_and_through_the_engine(
    tmp_path: Path,
) -> None:
    """No sign-in, no Google tools. Signed in, Docs and Gmail, each step asked first,
    and the new document's link pinned on the job's board."""
    owner = Owner()
    plain = _bench(owner, tmp_path / "a", uuid4(), executor.CancellationToken())
    assert not any(tool.name.startswith(("gdoc_", "mail_")) for tool in plain.tools)
    google = FakeGoogle()
    owner._google = lambda: google_api.Google(Passes(), google.send)
    bench = _bench(owner, tmp_path / "b", uuid4(), executor.CancellationToken())
    offered = {tool.name: tool for tool in bench.tools}
    assert {"gdoc_start", "gdoc_read", "gdoc_write", "mail_draft"} <= set(offered)
    assert not any("send" in name for name in offered)
    with pytest.raises(toolserver.ToolError, match="cannot ask the user"):
        await offered["gdoc_start"].work({"title": "Plan"})
    assert google.docs == {}
    clicks: list[Any] = []

    async def ask(_context: Any, operation: Any, title: str, detail: str) -> bool:
        """Be the approval desk, and click yes."""
        clicks.append((operation, title, detail))
        return True

    owner._asks = SimpleNamespace(ask=ask)
    await offered["gdoc_start"].work({"title": "Plan"})
    [(asked, _title, detail)] = clicks
    assert (asked.tool, asked.summary) == (google_tools.DOCS_TOOL, "make a Google Doc")
    assert asked.risk is security_models.RiskLevel.CONSEQUENTIAL
    assert "'Plan'" in detail
    pinned = [step.place for notes in owner._board._jobs.values() for step in notes]
    assert pinned == ["https://docs.google.com/document/d/doc1/edit"]
    assert {google_tools.DOCS_TOOL, google_tools.MAIL_TOOL} <= set(
        handyman.ALLOWANCE.tools
    )


class _Finger:
    """The Voi app's question window, with a finger that answers every question."""

    def __init__(self, desk: asking.ApprovalDesk, yes: bool) -> None:
        """Answer yes or no, a moment after each question."""
        self.desk, self.yes = desk, yes
        self.asked: list[str] = []

    def ask_step(self, number: str, title: str, _detail: str) -> bool:
        """Show the question, then click."""
        self.asked.append(title)
        asyncio.get_running_loop().call_soon(self.desk.hear, number, self.yes)
        return True

    def end_ask(self, _number: str) -> None:
        """Nothing to take away."""


@pytest.mark.asyncio
@pytest.mark.parametrize("yes", [True, False])
async def test_the_real_engine_asks_you_about_google_writes_only(
    tmp_path: Path, store: state_store.StateStore, yes: bool
) -> None:
    """With a worker job's own grant, a new doc and a draft wait for a click; reading
    mail and plain steps do not; a no means nothing is written."""
    permissions = engine.PermissionEngine(
        store,
        delegation.grant_template(
            (), {"worker": cast(Any, SimpleNamespace(allowance=handyman.ALLOWANCE))}
        ),
    )
    grant = permissions.new_grant(uuid4(), allowance=handyman.ALLOWANCE)
    task = make_task(id=grant.task_id, permission_grant_id=grant.id)
    attempt = make_attempt(task)
    async with store.transaction("test", CORRELATION) as tx:
        await tx.add_task(task)
        await permissions.add_grant(tx, grant)
        await tx.start_attempt(task, attempt)
    owner = Owner()
    owner._permissions = lambda: permissions
    desk = asking.ApprovalDesk(lambda: permissions, seconds=5)
    finger = _Finger(desk, yes)
    desk.window = finger
    owner._asks = desk
    google = FakeGoogle()
    google.add_mail("m1", "ana@example.com", "Lunch?", "Thursday?")
    owner._google = lambda: google_api.Google(Passes(), google.send)
    (tmp_path / "r").mkdir()
    (tmp_path / "r" / "work").mkdir()
    context = security_models.ExecutionContext(
        task_id=task.id, attempt_id=attempt.id, revision=1
    )
    bench = handyman._Bench(
        owner,  # type: ignore[arg-type]
        str(tmp_path / "r"),
        task,
        context,
        executor.CancellationToken(),
    )
    offered = {tool.name: tool for tool in bench.tools}
    await offered["mail_read"].work({"id": "m1"})
    assert finger.asked == []
    for name, given in (
        ("gdoc_start", {"title": "Plan"}),
        (
            "mail_draft",
            {"to": "a@b.example", "subject": "S", "body": "B", "reply_to": ""},
        ),
    ):
        if yes:
            await offered[name].work(given)
        else:
            with pytest.raises(toolserver.ToolError, match="did not approve"):
                await offered[name].work(given)
    assert finger.asked == ["Make a Google Doc?", "Save a Gmail draft?"]
    assert (len(google.docs), len(google.drafts)) == ((1, 1) if yes else (0, 0))
    if yes:
        await offered["gdoc_write"].work({"style": "paragraph", "text": "More"})
        assert len(finger.asked) == 2
