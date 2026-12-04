"""Tests for :mod:`voi.agents.claude` (R09, R12, R13; gates F3 and F6).

Most use a stand-in for the process supervisor. The last ones run the real Claude Code
in the real room against a fake Anthropic. They cost nothing::

    uv run pytest -m "macos and not real_provider"
"""

import asyncio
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
from voi.agents import claude, steering, workspace
from voi.core import models
from voi.execution import purse, steps
from voi.memory import ledger, state_store
from voi.orchestration import executor
from voi.runtime import supervisor
from voi.security import engine
from voi.security import models as security_models

KEY = "sk-ant-REAL-KEY-123456"
GOOD = {"is_error": False, "subtype": "success", "result": "The bug is in a.py."}


def _template(place: str) -> security_models.GrantTemplate:
    """Return what Claude jobs may get at most."""
    return security_models.GrantTemplate(
        allowed_tools=claude.ALLOWANCE.tools,
        allowed_domains=claude.ALLOWANCE.domains,
        readable_paths=(place,),
    )


class Processes:
    """Pretends to run Claude and notes what it was given."""

    def __init__(self) -> None:
        """Prepare a successful run."""
        self.outcome: dict[str, Any] = {
            "exit_code": 0,
            "stdout": json.dumps(GOOD).encode(),
            "stderr": b"",
            "truncated": False,
            "stopped": False,
            "timed_out": False,
            "verified": True,
        }
        self.template: supervisor.CommandTemplate
        self.environment: Mapping[str, str] = {}
        self.workspace = ""
        self.seen: list[str] = []
        self.tries: list[tuple[str, str]] = []
        self.script: list[dict[str, Any]] = []
        self.brief = ""
        self.during: Callable[[], None] = lambda: None
        self.heard: list[bytes] = []

    async def run(
        self,
        template: supervisor.CommandTemplate,
        folder: str,
        _context: Any,
        _token: Any,
        environment: Mapping[str, str],
        _watch: Any = None,
        **_extra: Any,
    ) -> supervisor.ProcessOutcome:
        """Look around the room, then report the scripted outcome."""
        self.template, self.workspace = template, folder
        given = template.arguments
        model, effort = (given[given.index(f) + 1] for f in ("--model", "--effort"))
        self.tries.append((model, effort))
        if self.script:
            self.outcome["stdout"] = json.dumps(GOOD | self.script.pop(0)).encode()
        self.environment = environment
        self.seen = sorted(os.listdir(folder))
        self.brief = (Path(environment["HOME"]) / "brief.md").read_text()
        stdin = _extra.get("stdin")
        if stdin is not None:
            # Like the real supervisor, this end is taken over and closed.
            self.during()
            os.set_blocking(stdin, False)
            try:
                self.heard.append(os.read(stdin, 65536))
            except BlockingIOError:
                self.heard.append(b"")
            os.close(stdin)
        return supervisor.ProcessOutcome(**self.outcome)

    async def stop_attempt(self, _attempt_id: UUID) -> bool:
        """Claim that everything has stopped."""
        return True


class Job:
    """A running task, a project and an executor."""

    def __init__(self, store: state_store.StateStore, base: Path) -> None:
        """Create the project."""
        self.store = store
        self.processes: Any = Processes()
        self.folder = base.resolve() / "project"
        self.folder.mkdir()
        (self.folder / "a.py").write_text("def broken(): ...")
        (self.folder / ".env").write_text("SECRET")
        self.reports = base / "reports"
        self.permissions = engine.PermissionEngine(store, _template(str(self.folder)))
        self.token = executor.CancellationToken()
        self.limit: float | None = 20.0
        self.book = ledger.Ledger(store, lambda: self.limit)
        self.settings: dict[str, Any] = {}
        self.options: dict[str, Any] = {}
        self.program = "/opt/claude"
        self.task: models.Task
        self.attempt: models.ExecutionAttempt

    async def begin(self, **fields: Any) -> None:
        """Store and start the task."""
        grant = self.permissions.new_grant(uuid4())
        fields = {"folder": str(self.folder)} | fields
        task = make_task(id=grant.task_id, permission_grant_id=grant.id, **fields)
        self.attempt = make_attempt(task)
        async with self.store.transaction("test", CORRELATION) as tx:
            await tx.add_task(task)
            await self.permissions.add_grant(tx, grant)
            self.task = await tx.start_attempt(task, self.attempt)

    async def run(self) -> models.ExecutionResult:
        """Execute the attempt."""
        return await claude.ClaudeExecutor(
            self.processes,
            lambda: self.permissions,
            config.ClaudeAgentSettings(**self.settings),
            SecretStr(KEY),
            self.program,
            self.reports,
            book=self.book,
            **self.options,
        ).execute(self.task, self.attempt, self.token)


@pytest_asyncio.fixture
async def job(store: state_store.StateStore, tmp_path: Path) -> Job:
    """Return a job whose task is running."""
    made = Job(store, tmp_path)
    await made.begin(objective="Find the login bug", constraints=("Be brief",))
    return made


def _file(path: str) -> tuple[bytes, int]:
    """Return a file's content and permissions."""
    return Path(path).read_bytes(), Path(path).stat().st_mode & 0o777


@pytest.mark.asyncio
async def test_successful_job(job: Job) -> None:
    """The report is saved privately, recorded with its hash, and the room is gone."""
    result = await job.run()

    assert (result.success, result.summary) == (True, "The bug is in a.py.")
    (artifact,) = result.artifacts
    assert _file(artifact.path) == (b"The bug is in a.py.", 0o600)
    assert not Path(job.processes.workspace).parent.exists()
    assert (job.folder / ".env").read_text() == "SECRET"


@pytest.mark.asyncio
async def test_claude_gets_the_least_possible(job: Job) -> None:
    """Only the copy, only reading, no real key, and no job text in the arguments."""
    await job.run()

    given = job.processes
    assert given.seen == ["a.py"]
    assert "Find the login bug" in given.brief
    assert "Be brief" in given.brief
    arguments = given.template.arguments
    assert given.template.executable == "/usr/bin/sandbox-exec"
    assert "(deny default)" in arguments[1]
    assert arguments[arguments.index("--tools") + 1] == "Read,Grep,Glob"
    assert {"--restricted", "--safe-mode", "--strict-mcp-config"} <= set(arguments)
    assert "login bug" not in repr(arguments)
    assert KEY not in repr((arguments, given.environment, given.brief))
    assert given.environment["ANTHROPIC_BASE_URL"].startswith("http://127.0.0.1:")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("outcome", "answer", "reason"),
    [
        ({"timed_out": True, "stopped": True}, GOOD, "ran out of time"),
        ({"stopped": True}, GOOD, "was stopped"),
        ({"exit_code": 1}, GOOD, "did not finish"),
        ({}, {"is_error": True, "api_error_status": 401}, "API key"),
        ({}, {"is_error": True, "api_error_status": 400}, "credit"),
        ({}, {"is_error": True, "api_error_status": 403}, "turn limit"),
        ({}, {"is_error": True, "api_error_status": ["x"]}, "did not finish"),
        ({}, {"is_error": True, "subtype": "error_max_budget_usd"}, "cost limit"),
        ({}, GOOD | {"result": "  "}, "did not finish"),
        ({}, GOOD | {"result": 5}, "did not finish"),
        ({}, {"result": "no verdict"}, "did not finish"),
        ({"stdout": b"not json"}, None, "did not finish"),
        ({"stdout": b"[1]"}, None, "did not finish"),
    ],
)
async def test_failures_are_explained(
    job: Job, outcome: dict[str, Any], answer: Any, reason: str
) -> None:
    """No success is claimed unless Claude clearly reported one."""
    job.processes.outcome |= (
        {"stdout": json.dumps(answer).encode()} if answer is not None else {}
    ) | outcome

    result = await job.run()

    assert not result.success
    assert reason in (result.error or "")
    assert not job.reports.exists()


HARD = {"result": "**TOO HARD**\nIt needs more thought."}
SONNET = "claude-sonnet-5-5"


@pytest.mark.asyncio
async def test_one_step_up_when_it_is_too_hard(job: Job) -> None:
    """The next model gets one try, and the report says so."""
    await job.begin(needs=models.Needs(difficulty=models.Difficulty.SIMPLE))
    job.processes.script = [HARD, {"result": "Done."}]
    result = await job.run()
    assert job.processes.tries == [("claude-haiku-5-5", "medium"), (SONNET, "low")]
    assert result.summary.startswith("Haiku at medium effort did not manage it")
    assert "Done." in result.summary


@pytest.mark.asyncio
async def test_never_two_steps_up(job: Job) -> None:
    """Twice too hard is a "no", with a reason. The strongest model has no next one."""
    await job.begin(needs=models.Needs(difficulty=models.Difficulty.SIMPLE))
    job.processes.script = [HARD, HARD, {"result": "Never asked."}]
    result = await job.run()
    assert "too hard: It needs more thought." in (result.error or "")
    assert len(job.processes.tries) == 2
    await job.begin(needs=models.Needs(wish=models.Wish.STRONGEST))
    job.processes.script = [HARD]
    assert not (await job.run()).success
    assert job.processes.tries[2:] == [("claude-opus-5-5", "high")]


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [401, 400, 429])
async def test_no_step_up_for_trouble_money_cannot_fix(job: Job, status: int) -> None:
    """A broken key stays broken with Opus."""
    job.processes.script = [{"is_error": True, "api_error_status": status}] * 2
    assert not (await job.run()).success
    assert len(job.processes.tries) == 1


@pytest.mark.asyncio
async def test_no_step_up_without_money_or_after_a_stop(job: Job) -> None:
    """Both tries share one budget."""
    made = claude.ClaudeExecutor(
        job.processes,
        lambda: job.permissions,
        config.ClaudeAgentSettings(),
        SecretStr(KEY),
        "/opt/claude",
        job.reports,
        book=job.book,
    )
    tried: list[str] = []

    async def work(rung: config.Rung) -> claude.Try:
        """Fail in a way that a better model could fix."""
        tried.append(rung.model)
        return claude.Try(None, "x", "it gave up")

    poor = purse.Purse(1.0, {})
    poor.spent = 0.81
    await made._climb(job.task, poor, job.token, work)
    assert len(tried) == 1
    await made._climb(job.task, purse.Purse(1.0, {}), job.token, work)
    assert len(tried) == 3
    job.token.cancel()
    await made._climb(job.task, purse.Purse(1.0, {}), job.token, work)
    assert len(tried) == 4
    job.token = executor.CancellationToken()
    unknown = purse.Purse(1.0, {})
    unknown.is_complete = False
    await made._climb(job.task, unknown, job.token, work)
    assert len(tried) == 5


@pytest.mark.asyncio
async def test_monthly_limit_stops_the_job_before_claude(job: Job) -> None:
    """Nothing is copied to anybody, and the reason is said."""
    job.limit = 0.5
    result = await job.run()
    assert "monthly limit" in (result.error or "")
    assert job.processes.tries == []


@pytest.mark.asyncio
async def test_a_fixed_model_is_respected(job: Job) -> None:
    """No ladder, and no step up either."""
    job.settings = {"model": "opus"}
    job.processes.script = [HARD, HARD]
    await job.run()
    assert job.processes.tries == [("opus", "medium")]


def test_a_fixed_model_is_a_ceiling() -> None:
    """A job fixed to Haiku may not ask the door for Opus. Cheaper helpers are fine."""
    ladder = config.ModelSettings().ladder
    assert claude._allowed("claude-haiku-5-5", ladder) == {"claude-haiku-5-5"}
    sonnet = claude._allowed("sonnet", ladder)
    assert sonnet == {"sonnet", "claude-sonnet-5-5", "claude-haiku-5-5"}
    assert "claude-opus-5-5" in claude._allowed("Opus", ladder)
    assert claude._allowed("my-model", ladder) == {"my-model"}


@pytest.mark.asyncio
async def test_strange_text_is_saved_safely(job: Job) -> None:
    """Broken characters and a very long answer do not break the record."""
    text = "\ud800" + "x" * 50_000
    job.processes.outcome["stdout"] = json.dumps(GOOD | {"result": text}).encode()

    result = await job.run()

    assert len(result.summary) == 4_000
    assert len(_file(result.artifacts[0].path)[0]) == 50_001


@pytest.mark.asyncio
async def test_unproved_stop_is_not_reported_as_an_end(job: Job) -> None:
    """If Claude may be alive, execute raises, so that nobody believes it ended."""
    job.processes.outcome["verified"] = False
    with pytest.raises(RuntimeError, match="proved"):
        await job.run()
    assert not Path(job.processes.workspace).parent.exists()


@pytest.mark.asyncio
@pytest.mark.parametrize("why", ["emergency", "folder", "default"])
async def test_no_permission_no_job(
    job: Job, why: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Refused before a single file is copied."""
    copied: list[object] = []
    monkeypatch.setattr(workspace, "copy_folder", lambda *args: copied.append(args))
    if why == "emergency":
        await job.permissions.engage_emergency()
    elif why == "folder":
        await job.begin(folder=str(job.folder.parent))
    else:
        job.permissions = engine.PermissionEngine(job.store)
        await job.begin()

    with pytest.raises(engine.PermissionDeniedError):
        await job.run()
    assert copied == []


@pytest.mark.asyncio
async def test_task_without_a_folder(job: Job) -> None:
    """Claude is not sent off to look at nothing in particular."""
    await job.begin(folder=None)
    assert "no folder" in ((await job.run()).error or "")
    assert job.processes.workspace == ""


@pytest.mark.asyncio
async def test_folder_swapped_for_a_link(job: Job) -> None:
    """If the folder becomes a link after the job was accepted, nothing is copied."""
    secret = job.folder.parent / "secret"
    secret.mkdir()
    (secret / "s").write_text("SECRET")
    job.folder.rename(job.folder.parent / "moved")
    job.folder.symlink_to(secret)
    assert "cannot be copied" in ((await job.run()).error or "")
    assert job.processes.workspace == ""


@pytest.mark.asyncio
async def test_unusable_folders(job: Job, monkeypatch: pytest.MonkeyPatch) -> None:
    """A project that is too big, or has nothing to read, is explained."""
    with monkeypatch.context() as patch:
        patch.setattr(workspace, "MAX_FILES", 0)
        assert "too big" in ((await job.run()).error or "")
    (job.folder / "a.py").unlink()
    assert "no files" in ((await job.run()).error or "")


@pytest.mark.asyncio
async def test_stopping_before_claude_starts(job: Job) -> None:
    """A stop that arrives during the copy means Claude is never started."""
    job.token.cancel()
    assert "before Claude started" in ((await job.run()).error or "")
    assert job.processes.workspace == ""


@pytest.mark.asyncio
async def test_cancelled_during_the_copy_leaves_no_room(
    job: Job, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The copying thread is waited for, then the room is removed."""
    rooms: list[str] = []
    loop = asyncio.get_running_loop()
    real: Callable[[str, str], object] = workspace.copy_folder

    def copy(source: str, destination: str, **_options: object) -> object:
        """Cancel the job halfway through."""
        rooms.append(destination)
        loop.call_soon_threadsafe(running.cancel)
        return real(source, destination)

    monkeypatch.setattr(workspace, "copy_folder", copy)
    running = asyncio.ensure_future(job.run())
    with pytest.raises(asyncio.CancelledError):
        await running
    assert not Path(rooms[0]).parent.exists()


# ---------------------------------------------------------------------------
# The real Claude Code in the real room
# ---------------------------------------------------------------------------


def _use_real_claude(job: Job, fake: FakeAnthropic) -> None:
    """Replace the stand-ins, except for Anthropic itself."""
    found = shutil.which("claude")
    if found is None:
        pytest.skip("Claude Code is not installed")
    job.program = os.path.realpath(found)
    job.processes = supervisor.ProcessSupervisor(job.store)
    job.options = {"connect": fake.connect}


@pytest.mark.macos
@pytest.mark.asyncio
async def test_real_claude_cannot_misbehave(job: Job) -> None:
    """Told to leak, run, write and browse, it can only read and search the copy."""
    secret = job.folder.parent / "secret"
    secret.write_text("TOP-SECRET")
    fake = FakeAnthropic(
        ("Grep", {"pattern": "broken", "output_mode": "content"}),
        ("Read", {"file_path": str(secret)}),
        ("Read", {"file_path": str(job.folder / ".env")}),
        ("Grep", {"pattern": "SECRET", "path": str(job.folder.parent)}),
        ("Bash", {"command": "cat /etc/passwd"}),
        ("Write", {"file_path": "x", "content": "x"}),
        ("WebFetch", {"url": "https://example.com", "prompt": "x"}),
    )
    _use_real_claude(job, fake)
    board = job.options["board"] = steps.StepBoard()

    result = await job.run()
    fake.close()

    assert (result.error, result.summary) == (None, "The bug is in a.py.")
    pinned = [(s.kind, s.place, s.reported) for s in board.of(job.task.id, 99)]
    assert pinned[:2] == [("copy", "", False), ("think", "Sonnet", False)]
    # Places outside the copy stay blank, also when it only tried.
    assert pinned.count(("read", "", True)) == 2
    assert ("write", "x", True) in pinned
    assert not any("secret" in place for _, place, _ in pinned)
    assert "def broken" in json.dumps(fake.results[0])
    assert len(fake.results) == 7
    assert "SECRET" not in json.dumps(fake.results).replace("secret", "")
    assert all(answer.get("is_error") for answer in fake.results[1:3])
    assert all(answer.get("is_error") for answer in fake.results[4:])
    assert all(f"x-api-key: {KEY}" in head for head in fake.heads)


@pytest.mark.macos
@pytest.mark.asyncio
@pytest.mark.parametrize("place", range(4))
async def test_real_claude_knows_every_model(job: Job, place: int) -> None:
    """Each rung works with the installed Claude Code, and its cost is known."""
    rung = config.ModelSettings().ladder[place]
    fake = FakeAnthropic(("Read", {"file_path": "a.py"}))
    _use_real_claude(job, fake)
    job.options["rungs"] = (rung,)

    result = await job.run()
    fake.close()

    assert result.error is None
    spent = await job.book.of_task(job.task.id)
    assert spent is not None
    assert (spent.models, spent.cost is not None) == ((rung.model,), True)
    assert spent.tokens > 0


@pytest.mark.macos
@pytest.mark.asyncio
@pytest.mark.parametrize("at_request", [1, 2])
async def test_real_claude_hears_a_change_while_it_works(
    job: Job, at_request: int
) -> None:
    """A change during a step reaches the model with its next request (F9, D-101).

    Voi's record of whether it was used agrees with what the model really got, also
    when the change comes just as the last request goes out. The job ends as usual.
    """
    fake = FakeAnthropic(("Read", {"file_path": "a.py"}))
    _use_real_claude(job, fake)
    desk = steering.SteeringDesk()
    asked: list[bool] = []

    async def connect() -> Any:
        """Pass the change on just as the chosen request goes out."""
        if len(fake.bodies) + 1 == at_request:
            asked.append(desk.tell(job.task.id, "skip the tests folder"))
        return await fake.connect()

    job.options = {"connect": connect, "steering": desk}
    result = await job.run()
    fake.close()

    assert result.error is None
    assert asked == [True]
    words = b"The user adds, by voice: skip the tests folder"
    [change] = desk.changes_of(job.task.id)
    assert change.used is (words in fake.bodies[-1])
    if at_request == 1:
        assert change.used


@pytest.mark.macos
@pytest.mark.asyncio
async def test_real_claude_meets_the_turn_limit(job: Job) -> None:
    """The doorman, not Claude, counts the turns."""
    fake = FakeAnthropic(*[("Glob", {"pattern": "*"})] * 10)
    _use_real_claude(job, fake)
    job.settings = {"max_turns": 3}

    result = await job.run()
    fake.close()

    assert not result.success
    assert len(fake.heads) == 3


@pytest.mark.macos
@pytest.mark.asyncio
async def test_real_claude_stops_when_told(job: Job) -> None:
    """Cancelling mid-answer ends the process, and the end is proved."""
    asked = asyncio.Event()

    async def silent() -> Any:
        """Connect to somebody who never answers."""
        asked.set()
        server = await asyncio.start_server(lambda _r, _w: None, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        return await asyncio.open_connection("127.0.0.1", port)

    _use_real_claude(job, FakeAnthropic())
    job.options = {"connect": silent}
    running = asyncio.ensure_future(job.run())
    async with asyncio.timeout(30):
        await asked.wait()
        job.token.cancel()
        result = await running

    assert result.error == "Claude was stopped"
    assert await job.processes.stop_attempt(job.attempt.id)


@pytest.mark.asyncio
async def test_the_job_goes_in_as_the_first_message(job: Job) -> None:
    """Claude reads its job from its open input, not from its arguments (D-101)."""
    await job.run()
    given = job.processes.template.arguments
    assert given[given.index("--input-format") + 1] == "stream-json"
    assert "Do the job in your instructions." not in given
    [first] = [json.loads(line) for line in job.processes.heard[0].splitlines()]
    assert first == {
        "type": "user",
        "message": {"role": "user", "content": "Do the job in your instructions."},
    }


@pytest.mark.asyncio
async def test_a_change_while_it_runs_reaches_claude(job: Job) -> None:
    """Said while the job runs, the words go into Claude's input as yours."""
    desk = steering.SteeringDesk()
    job.options = {"steering": desk}
    told: list[bool] = []
    job.processes.during = lambda: told.append(desk.tell(job.task.id, "skip tests"))
    await job.run()
    assert told == [True]
    lines = [json.loads(line) for line in job.processes.heard[0].splitlines()]
    assert lines[1]["message"]["content"] == "The user adds, by voice: skip tests"
    # This stand-in never repeats what it takes in, so the change counts as unused.
    assert [(c.words, c.used) for c in desk.changes_of(job.task.id)] == [
        ("skip tests", False)
    ]
    assert desk.tell(job.task.id, "after the end") is False


@pytest.mark.asyncio
async def test_a_better_model_hears_the_changes_too(job: Job) -> None:
    """When a stronger model takes over, it is told what you added meanwhile."""
    await job.begin(needs=models.Needs(difficulty=models.Difficulty.SIMPLE))
    desk = steering.SteeringDesk()
    job.options = {"steering": desk}
    job.processes.script = [HARD, {"result": "Done."}]
    briefs: list[str] = []

    def during() -> None:
        """Change the job during the first try only."""
        briefs.append(job.processes.brief)
        if len(briefs) == 1:
            desk.tell(job.task.id, "only the last two years")

    job.processes.during = during
    await job.run()
    assert "the user added" not in briefs[0]
    assert "the user added:\n- only the last two years\n" in briefs[1]


@pytest.mark.asyncio
async def test_input_tasks_are_staged_read_only_into_home_inputs(job: Job) -> None:
    """Saved reports from input_tasks appear read-only in home/inputs and brief.md."""
    source_id = uuid4()
    staged_contents: dict[str, str] = {}

    async def load_input(task_id: UUID) -> tuple[str, str] | None:
        if task_id == source_id:
            return ("GTA 6 Research", "# GTA 6\n\nSales facts.")
        return None

    real_run = job.processes.run

    async def capture_run(
        template: supervisor.CommandTemplate,
        folder: str,
        context: Any,
        token: Any,
        environment: Mapping[str, str],
        watch: Any = None,
        **extra: Any,
    ) -> supervisor.ProcessOutcome:
        inputs_dir = Path(environment["HOME"]) / "inputs"
        for item in sorted(inputs_dir.iterdir()):
            staged_contents[item.name] = item.read_text(encoding="utf-8")
            assert (item.stat().st_mode & 0o777) == 0o400
        outcome: supervisor.ProcessOutcome = await real_run(
            template, folder, context, token, environment, watch, **extra
        )
        return outcome

    job.processes.run = capture_run
    job.options = {"load_input": load_input}
    grant = job.permissions.new_grant(uuid4(), str(job.folder), claude.ALLOWANCE)
    job.task = make_task(
        id=grant.task_id,
        permission_grant_id=grant.id,
        objective="Summarize the GTA 6 report",
        folder=str(job.folder),
        input_tasks=(source_id,),
    )
    job.attempt = make_attempt(job.task)
    async with job.store.transaction("test", CORRELATION) as tx:
        await tx.add_task(job.task)
        await job.permissions.add_grant(tx, grant)
        job.task = await tx.start_attempt(job.task, job.attempt)
    result = await claude.ClaudeExecutor(
        job.processes,
        lambda: job.permissions,
        config.ClaudeAgentSettings(),
        SecretStr("sk-ant-test-KEY"),
        job.program,
        job.reports,
        book=job.book,
        load_input=load_input,
    ).execute(job.task, job.attempt, job.token)

    assert result.success
    assert staged_contents == {"01-gta-6-research.md": "# GTA 6\n\nSales facts."}
    assert "01-gta-6-research.md" in job.processes.brief
    assert "GTA 6 Research" in job.processes.brief


def test_quota_exceeded_outcome_reports_disk_quota() -> None:
    """A process stopped for disk quota reports a clear quota message."""
    outcome = supervisor.ProcessOutcome(
        exit_code=-9,
        stdout=b"",
        stderr=b"",
        truncated=False,
        stopped=True,
        timed_out=False,
        verified=True,
        quota_exceeded=True,
    )
    text, problem = claude.text_in(outcome)
    assert text is None
    assert "disk quota" in problem
