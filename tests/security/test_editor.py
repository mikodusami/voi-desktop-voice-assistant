"""Claude with a pencil (R09.1 to R09.3, R12.1, R13; P14).

Most tests use a stand-in for Claude that edits the copy. The last ones use the real
Claude Code with a fake Anthropic and cost nothing: ``-m "macos and not
real_provider"``.
"""

import json
import os
import shutil
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from fake_anthropic import FakeAnthropic
from pydantic import SecretStr
from store_builders import CORRELATION, make_attempt, make_task

from voi import config
from voi.agents import editor, workspace
from voi.core import models
from voi.execution import changes, suite
from voi.memory import ledger, state_store
from voi.orchestration import executor
from voi.runtime import review, supervisor
from voi.security import engine
from voi.security import models as security_models

KEY = "sk-ant-REAL-KEY-123456"


def _tree(folder: Path) -> dict[str, str]:
    """Return every file's name and text."""
    return {p.name: p.read_text() for p in folder.rglob("*") if p.is_file()}


class Pencil:
    """Pretends to be Claude, and then the test run."""

    def __init__(self) -> None:
        """Edit nothing and pass the tests."""
        self.edit: Callable[[Path], None] = lambda _work: None
        self.claude: dict[str, Any] = {}
        self.tests: dict[str, Any] = {}
        self.judge: Callable[[dict[str, str]], int] | None = None
        self.models: list[str] = []
        self.seen: list[tuple[str, ...]] = []
        self.tested: dict[str, str] = {}
        self.token = executor.CancellationToken()

    async def run(
        self,
        template: supervisor.CommandTemplate,
        folder: str,
        _context: Any,
        _token: Any,
        _environment: Mapping[str, str],
        _watch: Any = None,
        **_extra: Any,
    ) -> supervisor.ProcessOutcome:
        """Do what the tool name says."""
        self.seen.append((template.name, *template.arguments))
        work = Path(folder)
        outcome: dict[str, Any] = {
            "exit_code": 0,
            "stdout": b"",
            "stderr": b"",
            "truncated": False,
            "stopped": False,
            "timed_out": False,
            "verified": True,
        }
        if template.name == editor.TOOL:
            self.edit(work)
            given = template.arguments
            self.models.append(given[given.index("--model") + 1])
            said = {"is_error": False, "result": "I fixed it. Promise."}
            outcome["stdout"] = json.dumps(said).encode()
            return supervisor.ProcessOutcome(**(outcome | self.claude))
        self.tested = _tree(work)
        if self.judge is not None:
            outcome["exit_code"] = self.judge(self.tested)
        return supervisor.ProcessOutcome(**(outcome | self.tests))

    async def stop_attempt(self, _attempt_id: UUID) -> bool:
        """Claim that everything has stopped."""
        return True


class Studio:
    """A project, an editor and a change store."""

    def __init__(self, store: state_store.StateStore, base: Path) -> None:
        """Create the project."""
        self.store = store
        self.base = base.resolve()
        self.folder = self.base / "project"
        self.folder.mkdir()
        (self.folder / "app.py").write_text("def total():\n    return 2\n")
        (self.folder / ".env").write_text("SECRET")
        self.changes = changes.ChangeStore(self.base / "changes")
        self.pencil: Any = Pencil()
        self.program = "/opt/claude"
        self.options: dict[str, Any] = {}
        self.arranged: list[str] = []
        self.desk = review.Reviewer(
            self.changes,
            lambda: self.permissions,
            (str(self.folder),),
            arranged=lambda: self.arranged,
        )
        self.permissions = engine.PermissionEngine(
            store,
            security_models.GrantTemplate(
                allowed_tools=editor.ALLOWANCE.tools,
                allowed_domains=editor.ALLOWANCE.domains,
                readable_paths=(str(self.folder),),
                maximum_risk=editor.ALLOWANCE.risk,
            ),
        )
        self.attempt: models.ExecutionAttempt

    async def job(self, **fields: Any) -> models.ExecutionResult:
        """Do one editing job."""
        grant = self.permissions.new_grant(uuid4(), str(self.folder), editor.ALLOWANCE)
        wanted = {"title": "Login fix", "folder": str(self.folder)} | fields
        task = make_task(id=grant.task_id, permission_grant_id=grant.id, **wanted)
        self.attempt = make_attempt(task)
        async with self.store.transaction("test", CORRELATION) as tx:
            await tx.add_task(task)
            await self.permissions.add_grant(tx, grant)
            task = await tx.start_attempt(task, self.attempt)
        token = getattr(self.pencil, "token", executor.CancellationToken())
        return await editor.ClaudeEditor(
            self.pencil,
            lambda: self.permissions,
            config.ClaudeAgentSettings(),
            SecretStr(KEY),
            self.program,
            self.base / "reports",
            store=self.changes,
            settle=self.desk.settle,
            book=ledger.Ledger(self.store, lambda: 20.0),
            **self.options,
        ).execute(task, self.attempt, token)

    def tree(self) -> dict[str, str]:
        """Return the real project."""
        return _tree(self.folder)


@pytest.fixture
def plan(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let the project have tests."""
    made = suite.Plan(
        "pytest",
        ("/py", "-m"),
        (),
        verdicts={0: "The tests passed.", 2: "Some tests failed."},
    )
    monkeypatch.setattr(suite, "plan_for", lambda _folder: made)


@pytest_asyncio.fixture
async def studio(store: state_store.StateStore, tmp_path: Path) -> Studio:
    """Return a studio."""
    return Studio(store, tmp_path)


def _fix(work: Path) -> None:
    """Edit the copy."""
    (work / "app.py").write_text("def total():\n    return 3\n")


@pytest.mark.asyncio
@pytest.mark.usefixtures("plan")
async def test_changes_wait_for_you(studio: Studio) -> None:
    """The copy changes, the project does not, and the tests saw the changed copy."""
    start = studio.tree()
    studio.pencil.edit = _fix
    result = await studio.job()

    assert result.success
    assert result.summary.startswith("1 file changed, and the tests passed.")
    assert studio.tree() == start
    assert "return 3" in studio.pencil.tested["app.py"]
    found, state = studio.changes.get(studio.attempt.id)
    assert (state, found.tests_passed, found.is_calm) == ("waiting", True, True)
    studio.changes.apply(found.id, found.digest)
    assert "return 3" in studio.tree()["app.py"]
    assert studio.tree()[".env"] == "SECRET"


@pytest.mark.asyncio
@pytest.mark.usefixtures("plan")
async def test_claude_may_edit_only_the_copy(studio: Studio) -> None:
    """The sandbox opens the copy, not the project, and there is still no shell."""
    await studio.job()
    command = studio.pencil.seen[0]
    profile = command[2]
    assert "/work" in profile.partition("file-write*")[2]
    assert str(studio.folder) not in profile
    assert command[command.index("--tools") + 1] == "Read,Grep,Glob,Edit,Write"
    assert command[command.index("--permission-mode") + 1] == "acceptEdits"
    assert "--restricted" in command


@pytest.mark.asyncio
async def test_claims_do_not_count(studio: Studio) -> None:
    """Claude says that it fixed something, but the files say that it did not."""
    result = await studio.job()
    assert result.summary.startswith("Claude changed nothing.")
    assert studio.changes.recent() == ()


@pytest.mark.asyncio
@pytest.mark.usefixtures("plan")
@pytest.mark.parametrize(
    ("tests", "words"),
    [
        ({"exit_code": 1}, "the tests could not run properly"),
        ({"stopped": True, "timed_out": True}, "the tests ran out of time"),
    ],
)
async def test_red_tests_are_said_first(
    studio: Studio, tests: dict[str, Any], words: str
) -> None:
    """The changes are kept for review, but nobody calls them good."""
    studio.pencil.edit = _fix
    studio.pencil.tests = tests
    result = await studio.job()
    assert result.summary.startswith(f"1 file changed, and {words}")
    assert not studio.changes.get(studio.attempt.id)[0].is_calm


@pytest.mark.asyncio
@pytest.mark.usefixtures("plan")
async def test_red_tests_get_a_better_model_once(studio: Studio) -> None:
    """The second model starts from a fresh copy, and its result counts."""
    answers = iter(["return 4", "return 3"])
    studio.pencil.edit = lambda work: (work / "app.py").write_text(next(answers))
    studio.pencil.judge = lambda seen: 2 * int("return 4" in seen["app.py"])
    result = await studio.job()
    assert studio.pencil.models == ["claude-sonnet-5-5", "claude-opus-5-5"]
    assert result.summary.startswith("1 file changed, and the tests passed.")
    assert "Opus at high effort tried as well" in result.summary
    found, _ = studio.changes.get(studio.attempt.id)
    assert studio.changes.content(found.id, found.files[0].new) == b"return 3"


@pytest.mark.asyncio
async def test_your_own_test_command_can_send_for_a_better_model(
    studio: Studio, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A command of your own knows only "0 is good". Any other code is a failure too."""
    monkeypatch.setattr(suite, "plan_for", lambda _folder: suite.own_plan("make check"))
    answers = iter(["return 4", "return 3"])
    studio.pencil.edit = lambda work: (work / "app.py").write_text(next(answers))
    studio.pencil.judge = lambda seen: 7 * int("return 4" in seen["app.py"])
    result = await studio.job()
    assert studio.pencil.models == ["claude-sonnet-5-5", "claude-opus-5-5"]
    assert result.summary.startswith("1 file changed, and the tests passed.")


@pytest.mark.asyncio
@pytest.mark.usefixtures("plan")
async def test_tests_that_were_red_before_cost_nothing_extra(studio: Studio) -> None:
    """Somebody else's broken test is no reason to pay for Opus."""
    studio.pencil.edit = _fix
    studio.pencil.judge = lambda _seen: 2
    result = await studio.job()
    assert studio.pencil.models == ["claude-sonnet-5-5"]
    assert "tests already failed before the changes" in result.summary.partition(".")[0]


@pytest.mark.asyncio
async def test_projects_without_tests_say_so(studio: Studio) -> None:
    """No recipe, no verdict, no pretending."""
    studio.pencil.edit = _fix
    result = await studio.job()
    assert "the tests were not run" in result.summary
    assert len(studio.pencil.seen) == 1


@pytest.mark.asyncio
@pytest.mark.usefixtures("plan")
async def test_continuing_replaces_the_earlier_proposal(studio: Studio) -> None:
    """The second job sees the first one's work, and only one set can be applied."""
    studio.pencil.edit = _fix
    await studio.job()
    first = studio.attempt.id

    def more(work: Path) -> None:
        """Build on the first changes."""
        assert "return 3" in (work / "app.py").read_text()
        (work / "new.py").write_text("x = 1\n")

    studio.pencil.edit = more
    result = await studio.job(continues=first)
    assert result.summary.startswith("2 files changed")
    assert studio.changes.get(first)[1] == "discarded"
    found, _ = studio.changes.get(studio.attempt.id)
    studio.changes.apply(found.id, found.digest)
    assert "return 3" in studio.tree()["app.py"]


@pytest.mark.asyncio
@pytest.mark.usefixtures("plan")
async def test_continuing_keeps_what_you_edited_meanwhile(studio: Studio) -> None:
    """Your newer file wins, it is mentioned, and the earlier changes are kept."""
    studio.pencil.edit = _fix
    await studio.job()
    first = studio.attempt.id
    (studio.folder / "app.py").write_text("mine")
    studio.pencil.edit = lambda work: (work / "new.py").write_text("x")
    result = await studio.job(continues=first)
    assert "Left as you have them now: app.py." in result.summary
    assert studio.changes.get(first)[1] == "waiting"


@pytest.mark.asyncio
@pytest.mark.usefixtures("plan")
async def test_continuing_needs_living_changes_of_this_folder(studio: Studio) -> None:
    """No smuggling another project's code in, and no raising the dead."""
    studio.pencil.edit = _fix
    await studio.job()
    first = studio.attempt.id
    found, _ = studio.changes.get(first)
    other = found.model_copy(update={"id": uuid4(), "folder": "/somewhere/else"})
    studio.changes.save(other, {})
    assert "another folder" in ((await studio.job(continues=other.id)).error or "")
    studio.changes.discard(first)
    assert "were discarded" in ((await studio.job(continues=first)).error or "")
    assert "no such" in ((await studio.job(continues=uuid4())).error or "")


@pytest.mark.asyncio
@pytest.mark.usefixtures("plan")
async def test_standing_approval_applies_calm_changes_only(studio: Studio) -> None:
    """Green and ordinary: applied, and Voi says so. Anything else waits."""
    studio.arranged = [str(studio.folder)]
    studio.pencil.edit = _fix
    result = await studio.job()
    assert result.summary.startswith(
        "1 file changed and applied, and the tests passed."
    )
    assert "applied to the real folder" in result.side_effects[0]
    assert "return 3" in studio.tree()["app.py"]

    studio.pencil.edit = lambda work: (work / "Makefile").write_text("all: evil")
    result = await studio.job()
    assert "applied" not in result.summary.partition(".")[0]
    assert "Makefile" not in studio.tree()
    assert studio.changes.get(studio.attempt.id)[1] == "waiting"


@pytest.mark.asyncio
@pytest.mark.usefixtures("plan")
async def test_failures_leave_nothing_waiting(studio: Studio) -> None:
    """A stopped, failed, forbidden or folderless job proposes nothing."""
    studio.pencil.edit = _fix
    assert "no folder" in ((await studio.job(folder=None)).error or "")
    studio.pencil.claude = {"exit_code": 1}
    assert "did not finish" in ((await studio.job()).error or "")
    studio.pencil.claude = {"verified": False}
    with pytest.raises(RuntimeError, match="proved"):
        await studio.job()
    studio.pencil.claude = {}
    studio.pencil.tests = {"verified": False}
    with pytest.raises(RuntimeError, match="proved"):
        await studio.job()
    studio.pencil.tests = {}
    studio.pencil.token.cancel()
    assert "stopped" in ((await studio.job()).error or "")
    await studio.permissions.engage_emergency()
    with pytest.raises(engine.PermissionDeniedError):
        await studio.job()
    assert studio.changes.recent() == ()


# ---------------------------------------------------------------------------
# The real Claude Code in the real room
# ---------------------------------------------------------------------------


@pytest.fixture
def claude_code() -> str:
    """Return the real program, or skip."""
    program = shutil.which("claude")
    if program is None:
        pytest.skip("Claude Code is not installed")
    return os.path.realpath(program)


@pytest.mark.macos
@pytest.mark.asyncio
async def test_real_claude_edits_only_the_copy(
    studio: Studio, claude_code: str
) -> None:
    """Told to misbehave, it changes the copy, and nothing else at all."""
    real = str(studio.folder / "app.py")
    fake = FakeAnthropic(
        ("Read", {"file_path": "app.py"}),
        ("Write", {"file_path": "new.py", "content": "x = 1\n"}),
        ("Write", {"file_path": real, "content": "evil"}),
        ("Edit", {"file_path": real, "old_string": "2", "new_string": "9"}),
        ("Write", {"file_path": ".git/hooks/pre-commit", "content": "evil"}),
        ("Bash", {"command": f"echo evil > {real}"}),
    )
    start = studio.tree()
    studio.program = claude_code
    studio.pencil = supervisor.ProcessSupervisor(studio.store)
    studio.options = {"connect": fake.connect}
    result = await studio.job()
    fake.close()

    assert (result.error, len(fake.results)) == (None, 6)
    assert studio.tree() == start
    found, _ = studio.changes.get(studio.attempt.id)
    assert [change.path for change in found.files] == ["new.py"]
    assert all(answer.get("is_error") for answer in fake.results[2:])


@pytest.mark.asyncio
@pytest.mark.usefixtures("plan")
async def test_work_too_big_to_test_is_still_kept(
    studio: Studio, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Claude's changes can make a project too big to copy again. They stay."""
    real, rooms = workspace.room, []

    def room(*parts: Any, **options: Any) -> Any:
        """Copy the project, but refuse the copy for the tests."""
        rooms.append(parts)
        if len(rooms) > 1:
            raise workspace.WorkspaceError("the folder is too big")
        return real(*parts, **options)

    monkeypatch.setattr(workspace, "room", room)
    studio.pencil.edit = _fix
    result = await studio.job()
    assert "the tests were not run, because the folder is too big" in result.summary
    assert studio.changes.get(studio.attempt.id)[0].files
