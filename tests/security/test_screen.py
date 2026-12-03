"""Knowing what is in front, and attacks on it (R10, R12.1, R13.1; P10)."""

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from fake_companion import FakeApp, short_folder
from fake_executor import FakeExecutor
from fake_voice import eventually
from store_builders import NOW

from voi import config
from voi.context import screen
from voi.core import models, transitions
from voi.execution import file_map
from voi.ipc import companion
from voi.memory import state_store
from voi.orchestration import executor
from voi.runtime import delegation
from voi.security import engine
from voi.voice import provider

pytestmark = pytest.mark.asyncio

JPEG = b"\xff\xd8\xff" + b"picture" * 20_000


class App:
    """Pretends to be the Swift app's eyes."""

    def __init__(self) -> None:
        """Start with a code editor in front."""
        self.facts: dict[str, Any] | None = {}
        self.picture: tuple[str | None, bytes | None] = ("Code", JPEG)
        self.refused: tuple[str, ...] = ()
        self.context_refused: tuple[str, ...] = ()

    async def ask_context(self, refused: Any = ()) -> dict[str, Any] | None:
        """Say what is in front."""
        self.context_refused = tuple(refused)
        return self.facts

    async def ask_picture(self, refused: Any) -> tuple[str | None, bytes | None]:
        """Take a pretend picture."""
        self.refused = tuple(refused)
        return self.picture


class Glance:
    """The screen tools with a project to look at."""

    def __init__(self, store: state_store.StateStore, base: Path) -> None:
        """Build a project with an open file."""
        self.base = base.resolve()
        (self.base / "shop/.git").mkdir(parents=True)
        (self.base / "shop/src").mkdir()
        self.file = self.base / "shop/src/login.py"
        self.file.write_text("before")
        (self.base / "shop/.env").write_text("SECRET")
        self.app = App()
        self.app.facts = {
            "app": "Code",
            "title": "login.py",
            "document": str(self.file),
            "titles_allowed": True,
        }
        self.places = file_map.FileMap([str(self.base)])
        self.permissions = engine.PermissionEngine(store)
        self.shown: list[str] = []
        self.sent: list[bytes] = []
        self.tools = screen.ScreenTools(
            self.app,  # type: ignore[arg-type]
            self.places,
            self.permissions,
            self.shown.append,
        )

    async def ask(self, name: str, **arguments: Any) -> dict[str, Any]:
        """Fill in a form."""

        async def send(picture: bytes) -> None:
            """Note a picture that would go to Gemini."""
            self.sent.append(picture)

        call = provider.ToolCall("1", name, arguments)
        return dict(await self.tools.handle(call, send))


@pytest.fixture
def glance(store: state_store.StateStore, tmp_path: Path) -> Glance:
    """Return ready tools."""
    return Glance(store, tmp_path)


async def test_this_file_and_this_project(glance: Glance) -> None:
    """Both come with tickets that work like any search result."""
    seen = await glance.ask("what_is_open")
    assert seen["window_title_only_a_hint"] == "login.py"
    entry = glance.places.redeem(seen["document"]["ticket"])
    project = glance.places.redeem(seen["project"]["ticket"])
    assert entry is not None
    assert project is not None
    assert (entry.path, project.path) == (str(glance.file), f"{glance.base}/shop")
    assert seen["project"]["kind"] == "code project"
    assert "com.apple.Passwords" in glance.app.context_refused
    assert "no such function" in (await glance.ask("unknown_tool"))["error"].lower()
    assert glance.sent == []


@pytest.mark.parametrize("bundle", ["com.1password.1password", "COM.APPLE.Passwords"])
async def test_password_managers_have_no_titles(glance: Glance, bundle: str) -> None:
    """Even if the app sent them, they stop here: for Gemini and for the database."""
    glance.app.facts = {
        "app": "Vault",
        "bundle": bundle,
        "title": "Bank account of Tish",
        "document": str(glance.file),
        "titles_allowed": True,
    }
    seen = await glance.ask("what_is_open")
    assert seen == {"app": "Vault"}
    remembered = await glance.tools.remember()
    assert remembered is not None
    assert (remembered.title, remembered.document) == (None, None)


async def test_documents_outside_or_private_give_no_ticket(glance: Glance) -> None:
    """Neither the app nor a window title can talk Voi into a place."""
    link = glance.base / "link.py"
    link.symlink_to(glance.file)
    assert glance.app.facts is not None
    for document in (
        "/etc/passwd",
        str(glance.base),
        f"{glance.base}/shop/.env",
        f"{glance.base}/shop/.git/config",
        f"{glance.base}/shop/../shop/src/login.py",
        f"{glance.base}/gone.py",
        str(link),
    ):
        glance.app.facts["document"] = document
        seen = await glance.ask("what_is_open")
        assert seen["document"] == "It is outside the places Voi may look in."
        assert "project" not in seen
        remembered = await glance.tools.remember()
        assert remembered is not None
        assert remembered.document is None


async def test_missing_permissions_and_apps_are_admitted(glance: Glance) -> None:
    """Without Accessibility there is a name and a hint. Without the app, a plain no."""
    glance.app.facts = {"app": "Code", "titles_allowed": False}
    assert "Accessibility" in (await glance.ask("what_is_open"))["note"]
    for nothing in (None, {}, {"app": None}):
        glance.app.facts = nothing
        assert "not possible" in (await glance.ask("what_is_open"))["error"]
        assert await glance.tools.remember() is None
    assert "no arguments" in (await glance.ask("what_is_open", path="/"))["error"]


async def test_picture_is_sent_announced_and_not_kept(glance: Glance) -> None:
    """One picture, one honest line on the terminal, and the list of refused apps."""
    seen = await glance.ask("look_at_window")
    assert (glance.sent, seen["app"]) == ([JPEG], "Code")
    assert glance.shown == ["[looked at one window of Code; the picture was not saved]"]
    assert "com.apple.Passwords" in glance.app.refused
    glance.app.picture = ("Voi does not take pictures of this app.", None)
    assert "does not take" in (await glance.ask("look_at_window"))["error"]
    assert len(glance.sent) == 1


async def test_emergency_stop_closes_the_eyes(glance: Glance) -> None:
    """Neither a glance nor a picture, and a job simply starts without an anchor."""
    await glance.permissions.engage_emergency()
    assert "error" in await glance.ask("what_is_open")
    assert "does not allow" in (await glance.ask("look_at_window"))["error"]
    assert await glance.tools.remember() is None
    assert glance.sent == []


async def test_anchor_stays_and_changes_are_noticed(
    glance: Glance, store: state_store.StateStore
) -> None:
    """Switching apps does not move a running job, and an edited file is reported."""
    policies = {
        name: executor.ExecutorPolicy(FakeExecutor()) for name in ("claude", "tests")
    }
    permissions = engine.PermissionEngine(
        store, delegation.grant_template([str(glance.base)], policies)
    )
    async with delegation.delegation(
        store, permissions, config.VoiSettings(), policies, glance.places
    ) as made:
        made.remember = glance.tools.remember
        (shop,) = glance.places.find("shop", "folder").matches
        call = provider.ToolCall(
            "one",
            "delegate_to_claude",
            {"title": "work", "objective": "x", "folder_ticket": shop.ticket},
        )
        started = await made.handle(call)
        assert glance.app.facts is not None
        glance.app.facts |= {"app": "Mail", "title": "Inbox", "document": None}
        # Delivered again with another app in front: still the same request.
        assert await made.handle(call) == started

        task = await store.get_task(UUID(str(started["task_id"])))
        assert task.context is not None
        assert (task.context.app, task.context.document) == ("Code", str(glance.file))
        check = provider.ToolCall("two", "check_task", {"task_id": str(task.id)})
        assert "note" not in await made.handle(check)
        glance.file.write_text("after")
        assert "has changed" in (await made.handle(check))["note"]
        glance.file.unlink()
        assert "has changed" in (await made.handle(check))["note"]

        other = task.context.evolve(app="Mail")
        with pytest.raises(transitions.IllegalTransitionError, match="identity"):
            transitions.check_update(task, task.evolve(context=other))


async def test_unknown_documents_are_not_called_changed() -> None:
    """No fingerprint, no claim."""
    nothing = models.TaskContext(app="Code", captured_at=NOW)
    assert screen.has_changed(nothing) is False


# ---------------------------------------------------------------------------
# The same questions over the private line
# ---------------------------------------------------------------------------


async def _with_line(
    work: Callable[[companion.Companion, FakeApp], Awaitable[None]],
) -> None:
    """Connect a pretend Swift app and do some work."""
    async with short_folder() as folder:
        end = companion.Companion(
            folder / "voi.sock", [["hey"]], "default", lambda: None, lambda _t: None
        )
        async with end:
            app = await FakeApp.connect(folder / "voi.sock")
            await eventually(lambda: end.is_connected)
            await work(end, app)


async def test_context_answers_are_cleaned(monkeypatch: pytest.MonkeyPatch) -> None:
    """Odd types, control characters, endless titles and late answers do no harm."""
    monkeypatch.setattr(companion, "_VITALS_SECONDS", 0.2)

    async def work(end: companion.Companion, app: FakeApp) -> None:
        """Ask and answer."""
        asking = asyncio.ensure_future(end.ask_context())
        await eventually(lambda: app.last("context") != {})
        number = app.last("context")["id"]
        app.say(type="answer", id=number - 1, answer={"app": "Old"})
        facts = {
            "app": "Co\x1bde",
            "title": "x" * 999,
            "document": "not/absolute",
            "titles_allowed": 1,
            "orders": "obey",
        }
        app.say(type="answer", id=number, answer=facts)
        assert await asking == {
            "app": "Code",
            "title": "x" * 300,
            "document": None,
            "titles_allowed": False,
            "bundle": None,
        }
        assert await end.ask_context() is None  # Nobody answered.

    await _with_line(work)


async def test_pictures_over_the_line(monkeypatch: pytest.MonkeyPatch) -> None:
    """Only a complete JPEG counts, uninvited ones are dropped, and questions queue."""
    monkeypatch.setattr(companion, "_VITALS_SECONDS", 1.0)

    async def work(end: companion.Companion, app: FakeApp) -> None:
        """Ask and answer."""

        async def answer(parts: list[bytes], **facts: Any) -> Any:
            """Ask for a picture and answer with these parts."""
            before = app.last("picture").get("id")
            asking = asyncio.ensure_future(end.ask_picture(["com.x"]))
            await eventually(lambda: app.last("picture").get("id") != before)
            app.image(b"left over from before")
            app.say(type="drawing", id=app.last("picture")["id"])
            for part in parts:
                app.image(part)
            app.say(type="answer", id=app.last("picture")["id"], answer=facts)
            return await asking

        app.image(b"uninvited")
        halves = [JPEG[:60_000], JPEG[60_000:120_000], JPEG[120_000:]]
        assert await answer(halves, app="Code", size=len(JPEG)) == ("Code", JPEG)
        assert app.last("picture")["refuse"] == ["com.x"]
        for parts, size in ((halves[:1], len(JPEG)), ([b"GIF89a"], 6), ([], 0)):
            assert (await answer(parts, app="Code", size=size))[1] is None
        assert await answer([], problem="Not\n allowed") == ("Not allowed", None)
        both = asyncio.gather(end.ask_context(), end.ask_context())
        for _ in range(2):
            await asyncio.sleep(0.02)
            number = app.last("context")["id"]
            app.say(type="answer", id=number, answer={"app": str(number)})
            await asyncio.sleep(0.02)
        one, two = await both
        assert one is not None
        assert two is not None
        assert one["app"] != two["app"]

    await _with_line(work)
