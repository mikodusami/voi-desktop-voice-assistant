"""From a spoken request to a finished job, with a fake worker (R04, R05, R06, P13)."""

import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from fake_executor import FakeExecutor
from fake_voice import eventually
from pydantic import SecretStr

from voi import config
from voi.agents import claude, editor, steering
from voi.conversation import tools
from voi.core import models
from voi.execution import changes, file_map, research, suite
from voi.memory import ledger, state_store
from voi.orchestration import executor
from voi.runtime import delegation, review
from voi.security import credentials, engine
from voi.voice import provider


class Window:
    """The order window with a fake worker behind it."""

    def __init__(self, store: state_store.StateStore, made: tools.TaskTools) -> None:
        """Remember both."""
        self.store = store
        self.tools = made

    async def ask(self, name: str, _id: str = "", **arguments: Any) -> dict[str, Any]:
        """Fill in one form."""
        call = provider.ToolCall(_id or str(uuid4()), name, arguments)
        return dict(await self.tools.handle(call))

    async def reach(self, task_id: str, status: str) -> dict[str, Any]:
        """Wait until a task has a status and return what ``check_task`` says."""
        found: list[dict[str, Any]] = [{}]
        while found[0].get("status") != status:
            found[0] = await self.ask("check_task", task_id=task_id)
        return found[0]


@asynccontextmanager
async def window(
    store: state_store.StateStore,
    worker: FakeExecutor,
    places: file_map.FileMap | None = None,
    usual: str | None = "/project",
    wheel: steering.SteeringDesk | None = None,
) -> AsyncIterator[Window]:
    """Open the window, and close it properly afterwards."""
    policies = _policies(worker)
    permissions = engine.PermissionEngine(
        store, delegation.grant_template(["/project"], policies)
    )
    async with delegation.delegation(
        store,
        permissions,
        config.VoiSettings(),
        policies,
        places or file_map.FileMap(["/project"]),
        usual,
        wheel=wheel,
    ) as made:
        yield Window(store, made)


@pytest.mark.asyncio
async def test_job_from_request_to_result(store: state_store.StateStore) -> None:
    """Accepted at once, reported honestly while running, and then with the result."""
    worker = FakeExecutor()
    async with window(store, worker) as w:
        started = await w.ask("delegate_to_claude", title="work", objective="Find it")
        assert (started["accepted"], started["status"]) == (True, "queued")
        running = await w.reach(started["task_id"], "running")
        assert "report_from_claude_unverified" not in running

        worker.release("work")
        done = await w.reach(started["task_id"], "completed")
        assert done["report_from_claude_unverified"] == "Finished"
        (task,) = await store.list_tasks()
        assert (task.executor_id, task.objective) == ("claude", "Find it")


@pytest.mark.asyncio
async def test_cancel_and_change(store: state_store.StateStore) -> None:
    """Only the job that was named is touched."""
    worker = FakeExecutor()
    async with window(store, worker) as w:
        first = await w.ask("delegate_to_claude", title="work 1", objective="a")
        second = await w.ask("delegate_to_claude", title="work 2", objective="b")
        await eventually(lambda: len(worker.running) == 2)

        reply = await w.ask("cancel_task", task_id=first["task_id"])
        assert reply["status"] == "cancelling"
        await w.reach(first["task_id"], "cancelled")
        assert worker.running == ["work 2"]

        changed = await w.ask(
            "change_task", task_id=second["task_id"], instruction="Only the API"
        )
        assert changed["accepted"]
        await eventually(lambda: len(worker.started) == 3)
        assert worker.started[2].constraints == ("Only the API",)
        # The old revision's result must not answer the new question.
        assert "problem" not in await w.ask("check_task", task_id=second["task_id"])
        again = await w.ask("cancel_task", task_id=first["task_id"])
        assert again["accepted"] is False
        assert "already cancelled" in again["reason"]


class Listening:
    """A Claude job's open input, as the Claude executor would make it."""

    def __init__(self) -> None:
        """A pipe; nothing taken in yet."""
        self.reading, writing = os.pipe()
        self.heard = 0
        self.channel = steering.Channel(writing, lambda: self.heard)

    def close(self) -> None:
        """Claude Code is gone."""
        os.close(self.reading)


@pytest.mark.asyncio
async def test_a_running_job_that_listens_is_changed_without_a_restart(
    store: state_store.StateStore,
) -> None:
    """The change goes in at once and the job keeps going. check_task says whether it
    was used."""
    worker = FakeExecutor()
    wheel = steering.SteeringDesk()
    claude_input = Listening()
    async with window(store, worker, wheel=wheel) as w:
        job = await w.ask("delegate_to_claude", title="work", objective="Compare")
        await w.reach(job["task_id"], "running")
        with wheel.listening(UUID(job["task_id"]), claude_input.channel):
            changed = await w.ask(
                "change_task", task_id=job["task_id"], instruction="Skip Amazon"
            )
            assert changed == {
                "accepted": True,
                "task_id": job["task_id"],
                "status": "running",
                "delivered": "while it runs",
            }
            running = await w.ask("check_task", task_id=job["task_id"])
            assert running["changes_while_running"] == [
                {"said": "Skip Amazon", "used": "not yet"}
            ]
            claude_input.heard = 1
        worker.release("work")
        done = await w.reach(job["task_id"], "completed")
        assert done["changes_while_running"] == [{"said": "Skip Amazon", "used": "yes"}]
        assert len(worker.started) == 1
        (task,) = await store.list_tasks()
        assert (task.revision, task.constraints) == (1, ())
    claude_input.close()


@pytest.mark.asyncio
async def test_a_job_that_does_not_listen_is_restarted_as_before(
    store: state_store.StateStore,
) -> None:
    """With nobody listening, a change stops the job and starts it again with it."""
    worker = FakeExecutor()
    async with window(store, worker, wheel=steering.SteeringDesk()) as w:
        job = await w.ask("delegate_to_claude", title="work", objective="Compare")
        await w.reach(job["task_id"], "running")
        changed = await w.ask(
            "change_task", task_id=job["task_id"], instruction="Skip Amazon"
        )
        assert "delivered" not in changed
        await eventually(lambda: len(worker.started) == 2)
        assert worker.started[1].constraints == ("Skip Amazon",)
        assert "changes_while_running" not in await w.ask(
            "check_task", task_id=job["task_id"]
        )


@pytest.mark.asyncio
async def test_a_change_too_long_to_steer_is_a_restart(
    store: state_store.StateStore,
) -> None:
    """A long correction is more than a steer: it restarts the job with its words."""
    worker = FakeExecutor()
    wheel = steering.SteeringDesk()
    claude_input = Listening()
    long_words = "Only the last two years. " * 30
    async with window(store, worker, wheel=wheel) as w:
        job = await w.ask("delegate_to_claude", title="work", objective="Compare")
        await w.reach(job["task_id"], "running")
        with wheel.listening(UUID(job["task_id"]), claude_input.channel):
            changed = await w.ask(
                "change_task", task_id=job["task_id"], instruction=long_words
            )
        assert "delivered" not in changed
        assert changed["accepted"]
    claude_input.close()


@pytest.mark.asyncio
async def test_a_queued_job_is_changed_the_old_way(
    store: state_store.StateStore,
) -> None:
    """Only a running job can listen; a queued one simply gets the change."""
    worker = FakeExecutor()
    wheel = steering.SteeringDesk()
    async with window(store, worker, wheel=wheel) as w:
        jobs = [
            await w.ask("delegate_to_claude", title=f"work {n}", objective="x")
            for n in range(4)
        ]
        last = jobs[-1]["task_id"]
        await eventually(lambda: len(worker.running) == 3)
        assert (await w.ask("check_task", task_id=last))["status"] == "queued"
        changed = await w.ask("change_task", task_id=last, instruction="Skip it")
        assert "delivered" not in changed
        assert changed["accepted"]


@pytest.mark.asyncio
async def test_same_call_twice_is_one_job(store: state_store.StateStore) -> None:
    """A redelivered request does not start a second job (P04)."""
    async with window(store, FakeExecutor()) as w:
        job = {"title": "work", "objective": "x"}
        first = await w.ask("delegate_to_claude", "call-1", **job)
        assert await w.ask("delegate_to_claude", "call-1", **job) == first
        assert len(await store.list_tasks()) == 1


@pytest.mark.asyncio
async def test_each_job_gets_only_its_own_folder(
    store: state_store.StateStore, tmp_path: Path
) -> None:
    """A ticket becomes a folder, and the grant shrinks to it. Nothing else will do."""
    base = _project_tree(tmp_path)
    places = file_map.FileMap([base])
    (shop,) = places.find("shop", "folder").matches
    (code,) = places.find("app py", "file").matches
    policies = _policies(FakeExecutor())
    permissions = engine.PermissionEngine(
        store, delegation.grant_template([base], policies)
    )
    async with delegation.delegation(
        store, permissions, config.VoiSettings(), policies, places
    ) as made:
        w = Window(store, made)
        job = {"title": "work", "objective": "x"}
        done = await w.ask("delegate_to_claude", folder_ticket=shop.ticket, **job)
        assert (done["accepted"], done["folder"]) == (True, "shop")
        (task,) = await store.list_tasks()
        assert task.folder == f"{base}/shop"
        async with store.transaction("test", uuid4()) as tx:
            grant = await permissions._grant_of(tx, task)
        assert grant is not None
        assert grant.readable_paths == (f"{base}/shop",)
        assert grant.allowed_tools == claude.ALLOWANCE.tools

        tested = await w.ask("run_tests", folder_ticket=shop.ticket)
        assert (tested["accepted"], tested["folder"]) == (True, "shop")
        asked = await w.ask("research_web", title="work", question="Why?")
        assert asked["accepted"]
        tasks = {task.executor_id: task for task in await store.list_tasks()}
        async with store.transaction("test", uuid4()) as tx:
            run = await permissions._grant_of(tx, tasks["tests"])
            web = await permissions._grant_of(tx, tasks["research"])
        assert run is not None
        assert web is not None
        assert (run.allowed_tools, run.allowed_domains) == (("tests.run",), ())
        assert run.readable_paths == (f"{base}/shop",)
        assert (web.allowed_tools, web.readable_paths) == (("research.web",), ())

        for ticket in (code.ticket, "t-00000000", "/diary", None):
            no = await w.ask("delegate_to_claude", folder_ticket=ticket, **job)
            assert "Nothing was started" in no["error"]
        no = await w.ask("run_tests", folder_ticket=code.ticket)
        assert "Nothing was started" in no["error"]
        assert len(await store.list_tasks()) == 3


@pytest.mark.asyncio
async def test_editing_by_voice_stops_at_the_signature(
    store: state_store.StateStore, tmp_path: Path
) -> None:
    """Gemini can order changes, show them and build on them. It cannot apply them."""
    base = _project_tree(tmp_path)
    places = file_map.FileMap([base])
    (shop,) = places.find("shop", "folder").matches
    (code,) = places.find("app py", "file").matches
    worker = FakeExecutor()
    policies = _policies(worker)
    permissions = engine.PermissionEngine(
        store, delegation.grant_template([base], policies)
    )
    kept = changes.ChangeStore(Path(base).parent / "changes")
    desk = review.Reviewer(kept, lambda: permissions, (base,))
    async with delegation.delegation(
        store, permissions, config.VoiSettings(), policies, places, None, desk
    ) as made:
        w = Window(store, made)
        assert "no changes yet" in (await w.ask("show_changes"))["error"]
        job = {"title": "work", "objective": "x"}
        assert (
            "Find the project"
            in (await w.ask("edit_files", folder_ticket=code.ticket, **job))["error"]
        )
        done = await w.ask("edit_files", folder_ticket=shop.ticket, **job)
        assert (done["accepted"], done["folder"]) == (True, "shop")
        first = done["task_id"]
        assert "no changes" in (await w.ask("show_changes", task_id=first))["error"]
        follow = {"folder_ticket": shop.ticket, "continue_task_id": first, **job}
        assert "no changes" in (await w.ask("edit_files", **follow))["error"]

        attempt = (await store.list_attempts(UUID(first)))[-1]
        before, after = tmp_path / "before", tmp_path / "after"
        for place, text in ((before, "old"), (after, "new")):
            place.mkdir()
            (place / "app.py").write_text(text)
        found, _, contents = changes.compare(before.resolve(), after.resolve())
        kept.save(
            changes.ChangeSet(
                id=attempt.id,
                title="work",
                folder=f"{base}/shop",
                files=found,
                created_at=attempt.started_at,
            ),
            contents,
        )
        shown = await w.ask("show_changes", task_id=first)
        assert (shown["state"], shown["files"]) == ("waiting", ["app.py"])
        worker.release("work")
        report = await w.reach(first, "completed")
        assert report["the_changes_are"] == "waiting"
        assert "facts_from_voi_then_claudes_own_words" in report
        second = await w.ask("edit_files", **follow)
        task = await store.get_task(UUID(second["task_id"]))
        assert task.continues == attempt.id

    names = {tool["name"] for tool in made.declarations}
    for forbidden in ("apply", "approve", "undo", "discard", "always"):
        assert not any(forbidden in name for name in names)
        answer = await made.handle(provider.ToolCall("x", f"{forbidden}_changes", {}))
        assert "no such function" in answer["error"]


def _policies(worker: FakeExecutor) -> dict[str, executor.ExecutorPolicy]:
    """Let one fake worker do every kind of job, with the real allowances."""
    return {
        name: executor.ExecutorPolicy(worker, allowance=allowance)
        for name, allowance in (
            (claude.EXECUTOR_ID, claude.ALLOWANCE),
            (editor.EXECUTOR_ID, editor.ALLOWANCE),
            (suite.EXECUTOR_ID, suite.ALLOWANCE),
            (research.EXECUTOR_ID, research.ALLOWANCE),
        )
    }


def _project_tree(base: Path) -> str:
    """Create two folders and return their real parent."""
    for name in ("shop", "diary"):
        (base / name).mkdir()
    (base / "shop" / "app.py").touch()
    return str(base.resolve())


@pytest.mark.asyncio
async def test_folder_outside_the_places_is_refused(
    store: state_store.StateStore,
) -> None:
    """The last line of defence: the permission engine, not the conversation."""
    async with window(store, FakeExecutor(), usual="/somewhere/else") as w:
        answer = await w.ask("delegate_to_claude", title="work", objective="x")
        assert answer["accepted"] is False
        assert "outside" in answer["reason"]
        assert await store.list_tasks() == ()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "arguments", "words"),
    [
        ("delegate_to_claude", {}, "details"),
        ("delegate_to_claude", {"title": " ", "objective": "x"}, "details"),
        (
            "delegate_to_claude",
            {"title": "x", "objective": "x", "folder": "/"},
            "details",
        ),
        ("delegate_to_claude", {"title": "x" * 201, "objective": "x"}, "details"),
        ("check_task", {"task_id": "the last one"}, "details"),
        ("cancel_task", {"task_id": str(UUID(int=5))}, "task"),
        ("check_task", {"task_id": str(UUID(int=5))}, "no such task"),
        ("change_task", {"task_id": str(UUID(int=5))}, "details"),
        ("delete_everything", {}, "no such function"),
    ],
)
async def test_bad_forms_do_nothing(
    store: state_store.StateStore, name: str, arguments: dict[str, Any], words: str
) -> None:
    """Missing, invented or extra details are refused, and no task appears."""
    async with window(store, FakeExecutor()) as w:
        answer = await w.ask(name, **arguments)
        assert words in str(answer).lower()
        assert answer.get("accepted") is not True
        assert await store.list_tasks() == ()


@pytest.mark.asyncio
async def test_failure_is_explained(store: state_store.StateStore) -> None:
    """A result that failed gives its reason instead of a report."""
    async with window(store, FakeExecutor()) as w:
        job = await w.ask("delegate_to_claude", title="work", objective="x")
        await w.reach(job["task_id"], "running")
        task = await store.get_task(UUID(job["task_id"]))
        (attempt,) = await store.list_attempts(task.id)
        async with store.transaction("test", uuid4()) as tx:
            await tx.record_result(
                models.ExecutionResult(
                    task_id=task.id,
                    attempt_id=attempt.id,
                    revision=1,
                    success=False,
                    summary="no",
                    error="Claude ran out of time",
                    finished_at=task.created_at,
                )
            )
        answer = await w.ask("check_task", task_id=job["task_id"])
        assert answer["problem"] == "Claude ran out of time"


@pytest.mark.asyncio
async def test_emergency_and_closing_stop_the_work(
    store: state_store.StateStore,
) -> None:
    """The red button works from another process, and quitting leaves nothing behind."""
    worker = FakeExecutor()
    async with window(store, worker) as w:
        job = await w.ask("delegate_to_claude", title="work", objective="x")
        await w.reach(job["task_id"], "running")
        button = engine.PermissionEngine(store)
        await button.engage_emergency()
        await w.reach(job["task_id"], "cancelled")
        refused = await w.ask("delegate_to_claude", title="work", objective="x")
        assert refused["accepted"] is False
        await button.reset_emergency()
        job = await w.ask("delegate_to_claude", title="work", objective="x")
        await w.reach(job["task_id"], "running")
    assert worker.running == []


def test_folder_rules(tmp_path: Path) -> None:
    """One ordinary project folder is fine. Home, its parents and secrets are not."""
    project = Path.home() / "project"
    project.mkdir()
    (tmp_path / "link").symlink_to(project)
    assert delegation.check_folder("~/project") == str(project.resolve())
    assert delegation.check_folder(str(tmp_path / "link")) == str(project.resolve())
    (Path.home() / ".ssh").mkdir()
    for name in ("Safari", "Messages", "Mobile Documents/com~apple~CloudDocs/Work"):
        (Path.home() / "Library" / name).mkdir(parents=True)
    work = "~/Library/Mobile Documents/com~apple~CloudDocs/Work"
    assert delegation.check_folder(work).endswith("/Work")
    for folder, words in (
        ("~", "home"),
        ("/", "home"),
        (str(Path.home().parent), "home"),
        # The disk ignores case, so this is the home folder too.
        (str(Path.home()).upper(), "home"),
        (str(Path.home().parent).lower(), "home"),
        ("~/gone", "not exist"),
        ("~/.ssh", "protected"),
        ("~/Library", "protected"),
        ("~/Library/Safari", "protected"),
        ("~/library/messages", "protected"),
        ("/etc", "protected"),
        ("/System/Library", "protected"),
    ):
        with pytest.raises(delegation.DelegationError, match=words):
            delegation.check_folder(folder)


def test_preparation(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Everything is checked before Voi claims that it can hand out work."""
    project = tmp_path.resolve() / "project"
    project.mkdir()
    key = SecretStr("k")
    monkeypatch.setattr(credentials, "read_credential", lambda _name: key)
    monkeypatch.setattr(delegation, "find_claude", lambda: "/claude")
    assert delegation.prepare() == delegation.Setup("/claude", key)
    wanted = [str(project), "~", str(tmp_path / "gone"), str(project)]
    assert delegation.check_places(wanted) == (str(project),)


def test_finding_claude(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Links are followed. No Claude Code or no sandbox means no Claude."""
    real = tmp_path.resolve() / "real"
    real.touch()
    (tmp_path / "claude").symlink_to(real)
    assert delegation.find_claude(lambda _n: str(tmp_path / "claude")) == str(real)
    with pytest.raises(delegation.DelegationError, match="not installed"):
        delegation.find_claude(lambda _n: None)
    monkeypatch.setattr("voi.agents.sandbox.SANDBOX_EXEC", str(tmp_path / "gone"))
    with pytest.raises(delegation.DelegationError, match="sandbox"):
        delegation.find_claude(lambda _n: str(real))


def test_who_is_hired(store: state_store.StateStore, tmp_path: Path) -> None:
    """No places: research only. No Claude: no Claude form. Nobody is promised."""
    permissions = engine.PermissionEngine(store)
    key = SecretStr("k")

    shop = changes.ChangeStore(tmp_path / "changes")
    desk = review.Reviewer(shop, lambda: permissions, ())

    def hire(
        *, places: bool, helper: delegation.Setup | None, desk: Any = None
    ) -> set[str]:
        """Return the names of the workers."""
        return set(
            delegation.make_policies(
                store,
                lambda: permissions,
                config.VoiSettings(),
                helper,
                key,
                places,
                tmp_path,
                ledger.Ledger(store, lambda: None),
                desk,
                shop,
            )
        )

    ready = delegation.Setup("/claude", key)
    assert hire(places=False, helper=ready) == {"research"}
    assert hire(places=True, helper=None) == {"research", "tests"}
    assert hire(places=True, helper=ready) == {"research", "tests", "claude"}
    everyone = {"research", "tests", "claude", "claude_edit", "worker"}
    assert hire(places=True, helper=ready, desk=desk) == everyone
    some = tools.TaskTools(
        store,
        None,  # type: ignore[arg-type]
        file_map.FileMap([]),
        None,
        frozenset({"research"}),
    )
    offered = {tool["name"] for tool in some.declarations}
    assert offered == {"research_web", "check_task", "cancel_task", "change_task"}


@pytest.mark.asyncio
async def test_forms_for_missing_workers_do_not_exist(
    store: state_store.StateStore,
) -> None:
    """Calling one anyway is an unknown function, not a queued job nobody takes."""
    some = tools.TaskTools(
        store,
        None,  # type: ignore[arg-type]
        file_map.FileMap([]),
        "/project",
        frozenset({"research"}),
    )
    call = provider.ToolCall(
        "1", "delegate_to_claude", {"title": "x", "objective": "x"}
    )
    assert "no such function" in (await some.handle(call))["error"]


def test_allowances_only_shrink(store: state_store.StateStore) -> None:
    """An allowance that asks for more than the template has is refused."""
    small = engine.PermissionEngine(store)
    with pytest.raises(ValueError, match="not allowed"):
        small.new_grant(uuid4(), None, research.ALLOWANCE)


@pytest.mark.asyncio
async def test_a_proposed_test_command_is_never_blank(
    store: state_store.StateStore,
) -> None:
    """Spaces only would become an empty command, and that passes every time."""
    proposed: list[tuple[str, str]] = []

    class Places:
        """One known folder."""

        def redeem(self, _ticket: str) -> Any:
            """Return the folder."""
            return type("Entry", (), {"path": "/project", "is_folder": True})()

    made = tools.TaskTools(
        store,
        Any,  # type: ignore[arg-type]
        Places(),  # type: ignore[arg-type]
        propose=lambda folder, command: proposed.append((folder, command)),
    )
    w = Window(store, made)
    for command, words in (("   ", "empty"), ("a\tb", "invisible")):
        answer = await w.ask("propose_test_command", folder_ticket="t", command=command)
        assert words in answer["error"]
    assert "ok" in await w.ask(
        "propose_test_command", folder_ticket="t", command=" make check "
    )
    assert proposed == [("/project", "make check")]


@pytest.mark.asyncio
async def test_check_task_ticks_notice_and_surfaces_other_finished_tasks(
    store: state_store.StateStore,
) -> None:
    """Checking one finished task tells Gemini about any other untold finished tasks."""
    from store_builders import CORRELATION, make_result, start

    from voi.memory import notices as memory_notices

    first, a1 = await start(store, title="Research GTA 6")
    second, a2 = await start(store, title="Research Habits")
    news = memory_notices.Notices(store)
    async with store.transaction("test", CORRELATION) as tx:
        await tx.record_result(make_result(a1, summary="GTA 6 summary."))
        await tx.record_result(make_result(a2, summary="Habits summary."))
    events = await store.events_after(0)
    for event in events:
        if event.type is models.EventType.TASK_COMPLETED:
            await news.add(event)

    made = tools.TaskTools(
        store,
        Any,  # type: ignore[arg-type]
        file_map.FileMap([]),
        notices=news,
    )
    w = Window(store, made)
    answer = await w.ask("check_task", task_id=str(first.id))
    assert answer["status"] == "completed"
    others = answer["other_finished_tasks_not_yet_reported"]
    assert len(others) == 1
    assert others[0]["task_id"] == str(second.id)
    assert others[0]["title"] == "Research Habits"
    # Checking the second task ticks it too, leaving nothing untold.
    second_answer = await w.ask("check_task", task_id=str(second.id))
    assert "other_finished_tasks_not_yet_reported" not in second_answer
    assert await news.untold() == ()


@pytest.mark.asyncio
async def test_input_task_ids_validation_and_report_loader(
    store: state_store.StateStore, tmp_path: Path
) -> None:
    """Only completed tasks can be passed as input_task_ids, and reports load safely."""
    from store_builders import CORRELATION, make_result, start

    running_task, _ = await start(store, title="Still working")
    done_task, done_attempt = await start(store, title="Research Summary")
    reports_dir = Path(await asyncio.to_thread(os.path.realpath, tmp_path)) / "reports"
    os.mkdir(reports_dir)
    report_file = reports_dir / f"{done_attempt.id}.md"
    await asyncio.to_thread(
        report_file.write_text, "# Research Summary\n\nReal findings.", encoding="utf-8"
    )
    now = done_attempt.started_at
    artifact = models.Artifact(
        id=uuid4(),
        task_id=done_task.id,
        attempt_id=done_attempt.id,
        name="Report",
        path=str(report_file),
        media_type="text/markdown",
        created_at=now,
    )
    async with store.transaction("test", CORRELATION) as tx:
        await tx.record_result(
            make_result(done_attempt, summary="Short summary", artifacts=(artifact,))
        )

    class Engine:
        def __init__(self) -> None:
            self.commands: list[models.Command] = []

        async def handle(self, command: models.Command) -> Any:
            self.commands.append(command)
            return type(
                "Res",
                (),
                {
                    "accepted": True,
                    "task_id": uuid4(),
                    "status": models.TaskStatus.QUEUED,
                    "reason": None,
                },
            )()

    fake_engine = Engine()
    made = tools.TaskTools(
        store,
        fake_engine,  # type: ignore[arg-type]
        file_map.FileMap([]),
        workers=frozenset({"worker"}),
    )
    w = Window(store, made)
    bad_missing = await w.ask(
        "do_work",
        title="Save",
        objective="Save summary",
        input_task_ids=[str(uuid4())],
    )
    assert "does not exist" in bad_missing["error"]

    bad_running = await w.ask(
        "do_work",
        title="Save",
        objective="Save summary",
        input_task_ids=[str(running_task.id)],
    )
    assert "not completed" in bad_running["error"]

    good = await w.ask(
        "do_work",
        title="Save",
        objective="Save summary",
        input_task_ids=[str(done_task.id), str(done_task.id)],
    )
    assert good["accepted"] is True
    created = fake_engine.commands[-1].payload
    assert isinstance(created, models.CreateTask)
    assert created.input_tasks == (done_task.id,)

    loader = delegation._report_loader(store, reports_dir)
    loaded = await loader(done_task.id)
    assert loaded == ("Research Summary", "# Research Summary\n\nReal findings.")
