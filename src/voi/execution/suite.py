"""Runs a project's own tests, as if they were written by somebody who hates us.

Tests are programs, and programs can do anything. So they run on a copy of the folder,
in a sandbox with no network, where they can wreck nothing but the copy.

Voi picks the command from two fixed recipes. Nobody can talk it into a third:

- Python: the project's own ``.venv`` with ``-m pytest``;
- Node: npm's ``test`` script from ``package.json``.

The verdict is the exit code. What the tests print is a story; the exit code is a fact.

.. note::

   Tests that need the internet, a local server or a secret file fail in here. The
   report says so, because "they fail on my Mac" and "they fail in the sandbox" are
   different problems.

Requirements: R07.2, R07.3, R12.1, R13.2, R13.3.
"""

import asyncio
import json
import os
import re
import shutil
import stat
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final
from uuid import UUID

from voi.agents import sandbox, workspace
from voi.core import models
from voi.execution import reports, steps, toolbox
from voi.orchestration import executor
from voi.runtime import supervisor
from voi.security import engine, files
from voi.security import models as security_models

__all__ = [
    "ALLOWANCE",
    "EXECUTOR_ID",
    "TOOL",
    "Plan",
    "PlanError",
    "SuiteRunner",
    "chooser",
    "judge",
    "own_plan",
    "plan_for",
    "run_plan",
]

EXECUTOR_ID: Final[str] = "tests"
"""The name tasks use to ask for this executor."""

TOOL: Final[str] = "tests.run"
"""The tool name a grant must allow."""

ALLOWANCE: Final[security_models.Allowance] = security_models.Allowance(
    tools=(TOOL,), risk=security_models.RiskLevel.REVERSIBLE
)
"""The most a test job can get, besides its folder. No server, so no network."""

_LANGUAGES: Final[tuple[str, ...]] = (
    "/opt/homebrew",
    "/opt/local",
    "/usr/local",
    "/Library/Frameworks",
    "/Library/Developer/CommandLineTools",
    "/Applications/Xcode.app/Contents/Developer",
)
_HOME_LANGUAGES: Final[tuple[str, ...]] = (
    ".local/share/uv/python",
    ".local/share/mise/installs",
    ".local/share/fnm/node-versions",
    "Library/Application Support/fnm/node-versions",
    ".pyenv/versions",
    ".rye/py",
    ".nvm/versions",
    ".asdf/installs",
    ".volta/tools",
    "miniconda3",
    "miniforge3",
    "anaconda3",
    "opt/anaconda3",
    "opt/miniconda3",
)
"""Where languages live: for the whole Mac, and inside the home folder."""

_SECONDS: Final[float] = 600.0
_OUTPUT: Final[int] = 1_000_000


class PlanError(Exception):
    """No recipe fits. The message is safe to show."""


@dataclass(frozen=True)
class Plan:
    """What to run, and what it may read besides the copy.

    - ``command``: the program and its arguments.
    - ``reads``: installed packages and the language itself.
    - ``links``: folders to link into the copy, such as ``node_modules``.
    - ``verdicts``: what each exit code means, and ``other`` for any other code.
    """

    name: str
    command: tuple[str, ...]
    reads: tuple[str, ...]
    links: tuple[tuple[str, str], ...] = ()
    verdicts: dict[int, str] = field(default_factory=dict)
    other: str = "The tests could not run properly."


def _home_of(program: str) -> str:
    """Return the folder a language is installed in, if it is a place for languages.

    The project decides where its "Python" link points. So the folder must be one where
    people really install languages. Otherwise ``~/bin/python`` would open up the whole
    home folder, and a link into Voi's own folder would open up Voi's database.
    """
    home = os.path.realpath(Path.home())
    prefix = os.path.realpath(Path(program).parents[1])
    allowed = (*_LANGUAGES, *(f"{home}/{place}" for place in _HOME_LANGUAGES))
    if not any(Path(prefix).is_relative_to(place) for place in allowed):
        raise PlanError("the language is installed in an unusual place")
    return prefix


def _is_real(path: Path, kind: Callable[[int], bool]) -> bool:
    """Return whether something is there and is not a link to somewhere else."""
    try:
        return kind(path.lstat().st_mode)
    except OSError:
        return False


def plan_for(folder: str, which: Callable[[str], str | None] = shutil.which) -> Plan:
    """Choose the recipe for a project. Raises ``PlanError`` if none fits."""
    root = Path(folder)
    for name in (".venv", "venv"):
        python = root / name / "bin" / "python"
        if python.exists():
            if not all(
                _is_real(place, stat.S_ISDIR)
                for place in (root / name, root / name / "bin")
            ):
                raise PlanError("the project's Python is behind a link")
            if not any((root / name).glob("lib/python*/site-packages/pytest")):
                raise PlanError("pytest is not installed in the project")
            return Plan(
                name="pytest",
                command=(str(python), "-m", "pytest", "-q", "-p", "no:cacheprovider"),
                reads=(str(root / name), _home_of(os.path.realpath(python))),
                verdicts={0: "The tests passed.", 1: "Some tests failed."},
            )
    if _is_real(root / "package.json", stat.S_ISREG):
        try:
            # Opened safely: a link swapped in at this moment is refused too.
            package = json.loads(files.read_file(str(root / "package.json")))
            script = package["scripts"]["test"]
        except (files.FileAccessError, ValueError, KeyError, TypeError, RecursionError):
            script = None
        node, npm = which("node"), which("npm")
        if not isinstance(script, str) or not script.strip():
            raise PlanError("package.json has no test script")
        if node is None or npm is None:
            raise PlanError("Node is not installed")
        modules = root / "node_modules"
        has_modules = _is_real(modules, stat.S_ISDIR)
        if not has_modules and os.path.lexists(modules):
            raise PlanError("node_modules is a link, so it is not used")
        real = os.path.realpath(node)
        return Plan(
            name="npm test",
            command=(real, os.path.realpath(npm), "test", "--silent"),
            reads=(
                _home_of(real),
                # npm is usually a link into its own package. The link's folder would
                # be the whole install place, with every other program's files.
                _home_of(os.path.realpath(npm)),
                *((str(modules),) if has_modules else ()),
            ),
            links=(("node_modules", str(modules)),) if has_modules else (),
            verdicts={
                0: "The tests passed.",
                1: "The test command failed.",
            },
        )
    raise PlanError("it is not known how this project is tested")


def own_plan(command: str) -> Plan:
    """Return the plan for a command that the user allowed for one project.

    It runs in the same locked room, with the programs that are installed on this Mac.
    """
    return Plan(
        name=command[:80],
        command=("/bin/sh", "-c", command),
        reads=toolbox.programs(),
        verdicts={0: "The tests passed."},
        other="The test command failed.",
    )


def chooser(remembered: Callable[[], Mapping[str, str]]) -> Callable[[str], Plan]:
    """Return a way to choose: the user's own command first, then the recipes.

    ``remembered`` reads the allowed commands fresh each time, by project folder.
    """

    def choose(folder: str) -> Plan:
        """Choose for one project."""
        command = remembered().get(folder)
        return plan_for(folder) if command is None else own_plan(command)

    return choose


class SuiteRunner:
    """Runs test jobs. Follows the ``TaskExecutor`` contract."""

    def __init__(
        self,
        processes: supervisor.ProcessSupervisor,
        permissions: Callable[[], engine.PermissionEngine],
        report_folder: Path,
        choose: Callable[[str], Plan] = plan_for,
        board: steps.StepBoard | None = None,
    ) -> None:
        """Remember who starts processes, who decides, and where reports go."""
        self._board = board or steps.StepBoard()
        self._processes = processes
        self._permissions = permissions
        self._reports = report_folder
        self._choose = choose

    async def execute(
        self,
        task: models.Task,
        attempt: models.ExecutionAttempt,
        cancellation: executor.CancellationToken,
    ) -> models.ExecutionResult:
        """Copy, run in the sandbox, and report what the exit code says.

        Raises ``PermissionDeniedError`` if it is not allowed, and ``RuntimeError`` if
        the tests could not be proved to have stopped.
        """
        if task.folder is None:
            return reports.failed(task, attempt, "no folder was chosen for this job")
        try:
            plan = await asyncio.to_thread(self._choose, task.folder)
        except PlanError as error:
            return reports.failed(task, attempt, f"the tests cannot be run: {error}")
        context = security_models.ExecutionContext(
            task_id=task.id, attempt_id=attempt.id, revision=attempt.task_revision
        )
        await self._permissions().require(
            context,
            security_models.Operation(
                tool=TOOL,
                risk=security_models.RiskLevel.REVERSIBLE,
                summary="run the project's tests on a copy",
                reads=(task.folder,),
                arguments=plan.command,
            ),
        )
        self._board.note(task.id, "copy")
        try:
            async with workspace.room(task.folder) as (room, copied):
                if cancellation.is_cancelled:
                    return reports.failed(task, attempt, "stopped before it started")
                self._board.note(task.id, "run", plan.name)
                outcome = await run_plan(
                    self._processes, room, plan, context, cancellation
                )
        except workspace.WorkspaceError as error:
            return reports.failed(task, attempt, str(error))
        if not outcome.verified:
            raise RuntimeError("the tests could not be proved to have stopped")
        if outcome.timed_out:
            return reports.failed(task, attempt, "the tests ran out of time")
        if outcome.stopped:
            return reports.failed(task, attempt, "the tests were stopped")
        verdict = judge(plan, outcome)
        printed = outcome.stdout.decode("utf-8", "replace").strip()
        output = f"{printed}\n{outcome.stderr.decode('utf-8', 'replace')}".strip()
        # The last line of normal output is usually the tally. Warnings come separately.
        last = (printed or output).splitlines()[-1:] or [""]
        facts = (
            f"{verdict} Exit code {outcome.exit_code} from {plan.name}, run on a copy"
            f" without network or secret files ({copied.left_out} things left out)."
        )
        return await reports.finished(
            task,
            attempt,
            self._reports,
            name="Test output",
            text=f"# {task.title}\n\n{facts}\n\n{_fenced(output)}\n",
            summary=f"{facts}\nLast line of the output: {last[0][:300]}",
            side_effect="The project's tests ran on a copy, which has been deleted.",
            verification=f"The process ended with exit code {outcome.exit_code}.",
        )

    async def interrupt(self, attempt_id: UUID) -> bool:
        """Stop whatever an attempt left running, and say whether that is proved."""
        return await self._processes.stop_attempt(attempt_id)


async def run_plan(
    processes: supervisor.ProcessSupervisor,
    room: str,
    plan: Plan,
    context: security_models.ExecutionContext,
    cancellation: executor.CancellationToken,
) -> supervisor.ProcessOutcome:
    """Start a plan behind the wall and wait for it to end or be stopped.

    Ask the permission engine first.
    """
    work, home = f"{room}/work", f"{room}/home"
    for name, target in plan.links:
        os.symlink(target, f"{work}/{name}")
    programs = f"{os.path.dirname(plan.command[0])}:{toolbox.search_path(work)}"
    return await processes.run(
        supervisor.CommandTemplate(
            name=TOOL,
            executable=sandbox.SANDBOX_EXEC,
            arguments=(
                "-p",
                sandbox.code_profile(room, plan.reads, never=toolbox.closed()),
                *plan.command,
            ),
            timeout_seconds=_SECONDS,
            max_output_bytes=_OUTPUT,
        ),
        work,
        context,
        cancellation,
        {
            "HOME": home,
            "TMPDIR": home,
            "PATH": programs,
            # First the copy, or an editable install would pull in the original.
            "PYTHONPATH": f"{work}:{work}/src",
            "PYTHONDONTWRITEBYTECODE": "1",
            "CI": "1",
            "NO_COLOR": "1",
            **toolbox.offline(home),
        },
        private_roots=(room,),
    )


def judge(plan: Plan, outcome: supervisor.ProcessOutcome) -> str:
    """Return Voi's one-sentence verdict. Only the exit code counts."""
    if outcome.quota_exceeded:
        return "The tests exceeded the disk quota."
    if outcome.timed_out:
        return "The tests ran out of time."
    if outcome.stopped:
        return "The tests were stopped."
    known = None
    if outcome.exit_code is not None:
        known = plan.verdicts.get(outcome.exit_code)
    return known or plan.other


def _fenced(output: str) -> str:
    """Put output in a Markdown code block that it cannot break out of."""
    longest = max((len(run) for run in re.findall("`+", output)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}text\n{output}\n{fence}"
