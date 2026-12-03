"""Looking after Voi from the terminal (R05.3, R06.1, R11, R14, R15.3)."""

import asyncio
import subprocess
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from store_builders import CORRELATION, make_attempt, make_result, make_task
from typer import testing

from voi import config
from voi.cli import app as app_module
from voi.cli import control_commands
from voi.core import models
from voi.execution import changes
from voi.ipc import control
from voi.memory import database, notices, state_store
from voi.runtime import instance, logs
from voi.runtime import wake as runtime_wake
from voi.security import engine
from voi.security import models as security_models


@pytest.fixture(autouse=True)
def _home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Give every test its own home folder."""
    monkeypatch.setenv("HOME", str(tmp_path.resolve()))


def _run(*words: str, answer: str = "") -> testing.Result:
    """Type a command."""
    return testing.CliRunner().invoke(app_module.app, list(words), input=answer)


def _in_store[T](work: Callable[[state_store.StateStore], Awaitable[T]]) -> T:
    """Do something with the database."""

    async def run() -> T:
        """Open, work, close."""
        path = database.default_database_path(Path.home())
        store = await state_store.StateStore.open(path)
        try:
            return await work(store)
        finally:
            await store.close()

    return asyncio.run(run())


def _job(title: str, *, ended: bool = False, days: int = 0) -> models.Task:
    """Store a queued or a finished job."""

    async def work(store: state_store.StateStore) -> models.Task:
        """Create it."""
        permissions = engine.PermissionEngine(
            store, security_models.GrantTemplate(allowed_tools=("claude.read",))
        )
        then = datetime.now(UTC) - timedelta(days=days)
        draft = make_task(title=title, created_at=then, updated_at=then)
        grant = permissions.new_grant(draft.id)
        async with store.transaction("test", CORRELATION) as tx:
            task = await tx.add_task(draft.evolve(permission_grant_id=grant.id))
            await permissions.add_grant(tx, grant)
            if ended:
                attempt = make_attempt(task)
                await tx.start_attempt(task, attempt)
                await tx.record_result(make_result(attempt, summary="All good\x1b[2J"))
        if ended:
            event = (await store.events_after(0, 100))[-1]
            await notices.Notices(store).add(event)
        return await store.get_task(task.id)

    return _in_store(work)


def test_looking_without_a_running_voi() -> None:
    """The facts are in the database, and nothing in them steers the terminal."""
    assert "not running" in _run("status").output
    assert "No jobs." in _run("tasks").output
    assert "No job has" in _run("permissions").output
    waiting = _job("Wait\x1b[31m here")
    done = _job("Done", ended=True)
    assert "queued: 1" in _run("status").output
    allowed = _run("permissions").output
    assert str(waiting.id)[:8] in allowed
    assert "claude.read" in allowed
    _run("emergency-stop")
    shown = _run("status").output
    assert "EMERGENCY STOP is active" in shown
    assert "queued" not in shown  # STOP cancelled it, so a reset cannot start it.
    assert "may not have heard: 1" in shown
    listed = _run("tasks", "--all").output
    assert "Wait<U+001B>[31m here" in listed
    assert "\x1b" not in listed
    whole = _run("task", str(done.id)[:10].upper()).output
    assert "All good<U+001B>" in whole
    assert "Attempt 1: succeeded" in whole
    for vague in ("", "zzz"):
        assert _run("task", vague).exit_code == 1


def test_news_is_shown_once() -> None:
    """Unless you want to keep it."""
    _job("Done", ended=True)
    assert "Done" in _run("news", "--keep").output
    assert "Done" in _run("news").output
    assert "Nothing new." in _run("news").output


def test_cancelling_while_voi_is_off() -> None:
    """Waiting jobs would start next time, so they can be cancelled now."""
    one, two, three = (_job(f"J{number}") for number in range(3))
    assert "cancelled" in _run("cancel", str(one.id)).output
    assert _run("cancel", str(one.id)).exit_code == 1
    assert ": 2" in _run("cancel-all").output
    with instance.only_one(Path.home()):
        four = _job("J4")
        assert "starting or ending" in _run("cancel", str(four.id)).output
    states = _in_store(lambda store: store.list_tasks())
    over = {task.id for task in states if task.status is models.TaskStatus.CANCELLED}
    assert over == {one.id, two.id, three.id}


def test_forgetting() -> None:
    """One, old ones or all, after a yes, and never jobs that are not over."""
    old = _job("Old", ended=True, days=40)
    new = _job("New", ended=True)
    waiting = _job("Waiting")
    assert _run("forget").exit_code == 2
    assert _run("forget", "--all", "--older-than", "1").exit_code == 2
    assert _run("forget", str(old.id), answer="n\n").exit_code == 1
    refused = _run("forget", str(waiting.id), answer="y\n")
    assert "still queued" in refused.output
    assert "Time Machine" in refused.output
    _age(old.id)
    assert "Forgotten: 1" in _run("forget", "--older-than", "30", answer="y\n").output
    assert "Forgotten: 1" in _run("forget", "--all", answer="y\n").output
    assert "nothing to forget" in _run("forget", "--all").output
    left = _in_store(lambda store: store.list_tasks())
    assert [task.id for task in left] == [waiting.id]
    assert new.id not in {task.id for task in left}


def _age(task_id: UUID) -> None:
    """Make a job look as if it ended long ago."""

    async def work(store: state_store.StateStore) -> None:
        """Change the date behind the store's back."""
        task = await store.get_task(task_id)
        old = task.evolve(updated_at=datetime.now(UTC) - timedelta(days=40))
        async with store.transaction("test", CORRELATION) as tx:
            await tx.connection.execute(
                "UPDATE tasks SET record_json = ? WHERE id = ?",
                (old.model_dump_json(), str(task_id)),
            )

    _in_store(work)


def test_undecided_changes_are_not_forgotten(tmp_path: Path) -> None:
    """Decide first. Afterwards, the kept old contents go as well."""
    task = _job("Edit", ended=True)
    (attempt,) = _in_store(lambda store: store.list_attempts(task.id))
    kept = changes.ChangeStore(
        database.default_database_path(Path.home()).parent / "changes"
    )
    before, after = tmp_path / "before", tmp_path / "after"
    before.mkdir()
    after.mkdir()
    (after / "a.txt").write_text("x")
    found, refused, contents = changes.compare(before, after)
    kept.save(
        changes.ChangeSet(
            id=attempt.id,
            title="Edit",
            folder=str(tmp_path),
            files=found,
            refused=refused,
            created_at=datetime.now(UTC),
        ),
        contents,
    )
    assert "not decided yet" in _run("forget", "--all", answer="y\n").output
    kept.discard(attempt.id)
    assert "Forgotten: 1" in _run("forget", "--all", answer="y\n").output
    assert kept.recent(None) == ()


def test_talking_to_a_running_voi(monkeypatch: pytest.MonkeyPatch) -> None:
    """The answers are passed on as they are, also the bad ones."""
    asked: list[str] = []
    reply: dict[str, Any] = {}

    async def ask(_path: Path, question: str, **_details: Any) -> dict[str, Any]:
        """Be a running Voi."""
        asked.append(question)
        return reply

    monkeypatch.setattr(control, "ask", ask)
    job = _job("Run")
    reply |= {"talking": True, "muted": True, "app": False}
    shown = _run("status").output
    assert "in a conversation, muted" in shown
    assert "not connected" in shown
    reply |= {"ok": True, "status": "cancelling", "affected": 1}
    assert "Muted." in _run("mute").output
    reply["muted"] = False
    assert "Not muted." in _run("unmute").output
    assert "is cancelling" in _run("cancel", str(job.id)).output
    assert ": 1" in _run("cancel-all").output
    reply |= {"ok": False, "reason": "no"}
    assert _run("mute").exit_code == 1
    assert _run("cancel-all").exit_code == 1
    assert "Voi has ended." in _run("stop").output
    assert asked == [
        *("status", "mute", "unmute", "cancel", "cancel_all", "mute"),
        *("cancel_all", "stop"),
    ]
    monkeypatch.setattr(control_commands, "_START_SECONDS", 0.2)
    with instance.only_one(Path.home()):
        assert _run("stop").exit_code == 1

    async def silent(*_parts: Any, **_details: Any) -> None:
        """Be stuck."""
        raise control.ControlError("Voi is running but did not answer")

    monkeypatch.setattr(control, "ask", silent)
    assert "did not answer" in _run("status").output


def test_nobody_to_talk_to() -> None:
    """Off is off, and that is fine."""
    assert "not running" in _run("stop").output
    assert "microphone is closed" in _run("mute").output


def test_a_running_voi_without_its_side_door() -> None:
    """No side door, but the lock is held: Voi runs, and that is not hidden."""
    with instance.only_one(Path.home()):
        for words in (("status",), ("stop",), ("mute",)):
            result = _run(*words)
            assert result.exit_code == 1
            assert "cannot be asked" in result.output
            assert "not running" not in result.output


def test_starting_tolerates_a_door_that_is_not_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """While Voi starts, a door that does not answer yet is no reason to give up."""

    async def not_yet(*_parts: Any, **_details: Any) -> None:
        """Be a door that is still being built."""
        raise control.ControlError("Voi is running but did not answer")

    monkeypatch.setattr(control, "ask", not_yet)
    assert control_commands._ask("status", starting=True) is None


class Child:
    """Pretends to be the Voi that moves out."""

    def __init__(self, code: int | None) -> None:
        """Be alive, or ended with a code."""
        self.code = code

    def poll(self) -> int | None:
        """Say whether it has ended."""
        return self.code


def test_moving_to_the_background(monkeypatch: pytest.MonkeyPatch) -> None:
    """It needs the app, and "running" is said only once it answers."""
    started: list[list[str]] = []
    code: int | None = None

    def popen(command: list[str], **options: Any) -> Child:
        """Start nothing, but check how it would be started."""
        started.append(command)
        assert options["start_new_session"]
        assert options["stdout"] == subprocess.DEVNULL  # It prints what you say.
        return Child(code)

    answers: list[dict[str, Any] | None] = [None, {"ok": True}]
    monkeypatch.setattr(subprocess, "Popen", popen)
    monkeypatch.setattr(
        control_commands,
        "_ask",
        lambda _q, **_k: answers.pop(0) if answers else None,
    )
    monkeypatch.setattr(runtime_wake, "is_built", lambda: False)
    result = testing.CliRunner().invoke(_background())
    assert "needs its app" in result.output
    assert started == []
    monkeypatch.setattr(runtime_wake, "is_built", lambda: True)
    assert "Voi is running." in testing.CliRunner().invoke(_background()).output
    assert started[0][1:] == ["-m", "voi", "start", "--detached"]
    code = 1
    assert "did not start" in testing.CliRunner().invoke(_background()).output
    code = None
    monkeypatch.setattr(control_commands, "_START_SECONDS", 0.01)
    assert "not answered yet" in testing.CliRunner().invoke(_background()).output


def _background() -> Any:
    """Return a tiny program that only moves to the background."""
    import typer

    tiny = typer.Typer()
    tiny.command()(control_commands.start_detached)
    return tiny


def test_logs_and_settings() -> None:
    """Both can be read, also when there is nothing or something broken."""
    assert "empty" in _run("logs").output
    place = logs.folder(Path.home())
    place.mkdir(parents=True)
    (place / "voi.log").write_text("one\ntwo\x1b[31m\n")
    assert _run("logs", "-n", "1").output == "two<U+001B>[31m\n"
    shown = _run("settings").output
    assert "missing, so all defaults" in shown
    assert '"monthly_limit_usd": 20.0' in shown
    config.default_config_path(Path.home()).write_text("[broken")
    assert _run("settings").exit_code == 1
