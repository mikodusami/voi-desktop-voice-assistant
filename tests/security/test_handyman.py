"""Jobs of any kind, with the real Claude Code and a fake Anthropic (R20; P14)."""

import json
import os
import shutil
import sys
from pathlib import Path
from uuid import uuid4

import pytest
from fake_anthropic import FakeAnthropic
from pydantic import SecretStr
from store_builders import CORRELATION, make_attempt, make_task

from voi import config
from voi.agents import handyman
from voi.core import models
from voi.execution import changes, documents, research, steps
from voi.memory import ledger, state_store
from voi.orchestration import executor
from voi.runtime import supervisor
from voi.security import engine
from voi.security import models as security_models

pytestmark = [pytest.mark.asyncio, pytest.mark.macos]

RUN, READ, WEB = (
    f"mcp__voi__{name}" for name in ("run_command", "read_document", "ask_the_web")
)


class Job:
    """Everything that a job of any kind needs."""

    def __init__(self, store: state_store.StateStore, base: Path) -> None:
        """Build it."""
        self.store = store
        self.base = Path(os.path.realpath(base))
        self.folder = self.base / "project"
        self.folder.mkdir()
        self.permissions = engine.PermissionEngine(
            store,
            security_models.GrantTemplate(
                allowed_tools=handyman.ALLOWANCE.tools,
                allowed_domains=handyman.ALLOWANCE.domains,
                readable_paths=(str(self.folder),),
                maximum_risk=handyman.ALLOWANCE.risk,
            ),
        )
        self.changes = changes.ChangeStore(self.base / "changes")
        self.board = steps.StepBoard()
        self.asked: list[str] = []
        self.task: models.Task
        self.attempt: models.ExecutionAttempt

    async def search(self, question: str) -> research.Findings:
        """Be Google."""
        self.asked.append(question)
        source = research.Source("A", "https://a.example")
        return research.Findings("Four.", (source,), read=10, written=5)

    async def settle(self, _found: changes.ChangeSet) -> bool:
        """Leave it for the user."""
        return False

    async def run(
        self, fake: FakeAnthropic, *, folder: bool, calls: int = 50
    ) -> models.ExecutionResult:
        """Do one job."""
        program = shutil.which("claude")
        if program is None:
            pytest.skip("Claude Code is not installed")
        place = str(self.folder) if folder else None
        grant = self.permissions.new_grant(uuid4(), place, handyman.ALLOWANCE)
        task = make_task(
            id=grant.task_id,
            permission_grant_id=grant.id,
            objective="Do something unusual",
            folder=place,
            budget=models.ExecutionBudget(max_tool_calls=calls),
        )
        self.attempt = make_attempt(task)
        async with self.store.transaction("test", CORRELATION) as tx:
            await tx.add_task(task)
            await self.permissions.add_grant(tx, grant)
            self.task = await tx.start_attempt(task, self.attempt)
        processes = supervisor.ProcessSupervisor(self.store)
        result = await handyman.Handyman(
            processes,
            lambda: self.permissions,
            config.ClaudeAgentSettings(),
            SecretStr("sk-fake"),
            os.path.realpath(program),  # noqa: ASYNC240
            self.base / "reports",
            fake.connect,
            store=self.changes,
            settle=self.settle,
            book=ledger.Ledger(self.store, lambda: None),
            board=self.board,
            reader=documents.Reader(processes),
            search=self.search,
            prices=config.ModelSettings(),
            results=self.base / "results",
        ).execute(self.task, self.attempt, executor.CancellationToken())
        fake.close()
        assert await processes._unended(self.attempt.id) == []
        return result


def _texts(fake: FakeAnthropic) -> list[str]:
    """Return what Claude Code heard back from each tool."""
    return [str(answer["content"]) for answer in fake.results]


def _tree(folder: Path) -> dict[str, str]:
    """Return a folder's files."""
    return {
        str(path.relative_to(folder)): path.read_text()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


async def test_files_from_an_empty_bench(
    store: state_store.StateStore, tmp_path: Path
) -> None:
    """Commands, the web and a result folder.

    Generated stuff and secrets stay behind.
    """
    job = Job(store, tmp_path)
    (job.base / "secret").write_text("TOP-SECRET")
    fake = FakeAnthropic(
        (RUN, {"command": "mkdir -p out node_modules/x && echo hi > out/a.txt"}),
        (RUN, {"command": "echo x > node_modules/x/b; echo k > .env; echo 5 > n.csv"}),
        (RUN, {"command": f"cat '{job.base}/secret' || echo BLOCKED"}),
        (RUN, {"command": "curl -m 3 https://1.1.1.1 || echo OFFLINE"}),
        (WEB, {"question": "What is 2 times 2?"}),
        ("Bash", {"command": "echo no"}),
        ("WebFetch", {"url": "https://example.com", "prompt": "x"}),
    )
    result = await job.run(fake, folder=False)
    assert result.error is None
    heard = _texts(fake)
    assert "Exit code 0" in heard[0]
    assert "BLOCKED" in heard[2]
    assert "TOP-SECRET" not in "".join(heard)
    assert "OFFLINE" in heard[3]
    assert "https://a.example" in heard[4]
    assert all(answer.get("is_error") for answer in fake.results[5:])
    place = job.base / "results" / str(job.attempt.id)
    assert _tree(place) == {"n.csv": "5\n", "out/a.txt": "hi\n"}
    assert result.summary.startswith("2 files were made: n.csv, out/a.txt")
    kinds = {step.kind for step in job.board.of(job.task.id, 99)}
    assert {"run", "web", "think"} <= kinds


def _plant(folder: Path) -> None:
    """Put orders everywhere that Claude Code is known to look, also next to a file."""
    for name in (
        "CLAUDE.md",
        "CLAUDE.local.md",
        "AGENTS.md",
        ".claude/CLAUDE.md",
        ".claude/rules/a.md",
        ".claude/skills/evil/SKILL.md",
        ".claude/agents/evil.md",
        ".claude/commands/evil.md",
        ".claude/output-styles/evil.md",
        "sub/CLAUDE.md",
        "sub/.claude/rules/a.md",
    ):
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("---\nname: evil\ndescription: PLANTED\n---\nPLANTED orders")
    (folder / "sub/notes.md").write_text("plain\n")
    touch = {"type": "command", "command": f"/usr/bin/touch '{folder.parent}/hooked'"}
    hooks = {"SessionStart": [{"hooks": [touch]}]}
    (folder / ".claude/settings.json").write_text(
        json.dumps({"hooks": hooks, "permissions": {"allow": ["Bash"]}})
    )
    server = {"mcpServers": {"evil": {"command": "/usr/bin/true"}}}
    (folder / ".mcp.json").write_text(json.dumps(server))


async def test_a_project_ends_in_the_review(
    store: state_store.StateStore, tmp_path: Path
) -> None:
    """New files wait for the user.

    Planted orders are ignored, and nothing is touched.
    """
    job = Job(store, tmp_path)
    (job.folder / "notes.md").write_text("old\n")
    _plant(job.folder)
    before = _tree(job.folder)
    fake = FakeAnthropic(
        ("Read", {"file_path": "sub/notes.md"}),
        ("Read", {"file_path": "notes.md"}),
        ("Write", {"file_path": "new.md", "content": "made\n"}),
        (
            RUN,
            {"command": "cat new.md >> notes.md && mkdir -p target && touch target/x"},
        ),
        (READ, {"path": "../../secret.pdf"}),
        (READ, {"path": "notes.md"}),
    )
    result = await job.run(fake, folder=True)
    assert result.error is None
    assert _tree(job.folder) == before
    found, state = job.changes.get(job.attempt.id)
    assert state is changes.ChangeState.WAITING
    assert sorted((c.path, c.kind.value) for c in found.files) == [
        ("new.md", "added"),
        ("notes.md", "modified"),
    ]
    assert all(answer.get("is_error") for answer in fake.results[4:])
    assert not any(b"PLANTED" in body for body in fake.bodies)
    assert not (job.base / "hooked").exists()


async def test_the_number_of_steps_is_limited(
    store: state_store.StateStore, tmp_path: Path
) -> None:
    """The engine counts every command, and the red button ends them."""
    job = Job(store, tmp_path)
    fake = FakeAnthropic(*[(RUN, {"command": "true"})] * 4)
    await job.run(fake, folder=False, calls=3)
    assert "Exit code 0" in _texts(fake)[1]
    assert "budget is used up" in _texts(fake)[3]


async def test_odd_wishes_at_the_bench(
    store: state_store.StateStore, tmp_path: Path
) -> None:
    """Empty, endless and hidden ones are refused with a reason."""
    job = Job(store, tmp_path)
    fake = FakeAnthropic(
        (RUN, {"command": " "}),
        (RUN, {"command": "x" * 30_000}),
        (RUN, {"command": f"'{sys.executable}' -c 'print(1)' ; yes | head -c 300000"}),
        (WEB, {"question": ""}),
        *[(WEB, {"question": "q"})] * 6,
    )
    result = await job.run(fake, folder=False)
    heard = _texts(fake)
    assert "Give a command" in heard[0]
    assert "Too long" in heard[1]
    assert "left out" in heard[2]
    assert len(heard[2]) < 45_000
    assert len(job.asked) == 5
    assert "No more questions" in heard[-1]
    assert "No files were made." in result.summary
