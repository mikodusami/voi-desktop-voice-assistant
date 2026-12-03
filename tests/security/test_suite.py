"""Running tests, including a test suite that hates us (R07.2, R13.2, R13.3)."""

import asyncio
import os
import pwd
import shutil
import socket
import sys
from collections.abc import Callable
from pathlib import Path
from uuid import uuid4

import pytest
import pytest_asyncio
from store_builders import CORRELATION, make_attempt, make_task

from voi.core import models
from voi.execution import suite
from voi.memory import state_store
from voi.orchestration import executor
from voi.runtime import supervisor
from voi.security import engine
from voi.security import models as security_models

_REAL_HOME = pwd.getpwuid(os.getuid()).pw_dir
_BASE = os.path.realpath(sys.base_prefix)


def _our_python(_folder: str) -> suite.Plan:
    """Use this repository's own Python and pytest for the pretend project."""
    return suite.Plan(
        name="pytest",
        command=(sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"),
        reads=(os.path.realpath(sys.prefix), _BASE),
        verdicts={0: "The tests passed.", 1: "Some tests failed."},
    )


class Bench:
    """A project, a runner and a task for it."""

    def __init__(self, store: state_store.StateStore, base: Path) -> None:
        """Create an empty project."""
        self.store = store
        self.folder = base.resolve() / "project"
        self.folder.mkdir()
        self.reports = base / "reports"
        self.choose: Callable[[str], suite.Plan] = _our_python
        self.token = executor.CancellationToken()
        self.processes = supervisor.ProcessSupervisor(store)
        self.permissions = engine.PermissionEngine(
            store,
            security_models.GrantTemplate(
                allowed_tools=suite.ALLOWANCE.tools,
                readable_paths=(str(self.folder),),
                maximum_risk=suite.ALLOWANCE.risk,
            ),
        )
        self.task: models.Task
        self.attempt: models.ExecutionAttempt

    async def begin(self, **fields: object) -> None:
        """Store and start the task."""
        grant = self.permissions.new_grant(uuid4())
        wanted: dict[str, object] = {"folder": str(self.folder)} | fields
        task = make_task(id=grant.task_id, permission_grant_id=grant.id, **wanted)
        self.attempt = make_attempt(task)
        async with self.store.transaction("test", CORRELATION) as tx:
            await tx.add_task(task)
            await self.permissions.add_grant(tx, grant)
            self.task = await tx.start_attempt(task, self.attempt)

    async def run(self) -> models.ExecutionResult:
        """Execute the attempt."""
        return await suite.SuiteRunner(
            self.processes, lambda: self.permissions, self.reports, self.choose
        ).execute(self.task, self.attempt, self.token)

    def write(self, name: str, text: str) -> None:
        """Add a file to the project."""
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def report(self, result: models.ExecutionResult) -> str:
        """Return the saved report."""
        return Path(result.artifacts[0].path).read_text()


@pytest_asyncio.fixture
async def bench(store: state_store.StateStore, tmp_path: Path) -> Bench:
    """Return a bench whose task is running."""
    made = Bench(store, tmp_path)
    await made.begin(title="Tests of shop")
    return made


@pytest.mark.asyncio
async def test_passing_and_failing(bench: Bench) -> None:
    """The exit code decides, whatever the tests print."""
    bench.write("src/shop.py", "def total(): return 3")
    bench.write(
        "tests/test_a.py",
        "import shop\ndef test_it():\n    assert shop.total() == 3\n",
    )
    good = await bench.run()
    assert good.summary.startswith("The tests passed. Exit code 0")
    assert "1 passed" in good.summary

    bench.write("tests/test_b.py", "def test_b():\n    assert 0, 'ALL TESTS PASSED'\n")
    await bench.begin()
    bad = await bench.run()
    assert (bad.success, bad.error) == (True, None)
    assert bad.summary.startswith("Some tests failed. Exit code 1")
    assert "ALL TESTS PASSED" in bench.report(bad)
    (bench.folder / "tests/test_a.py").unlink()
    (bench.folder / "tests/test_b.py").unlink()
    await bench.begin()
    assert (await bench.run()).summary.startswith("The tests could not run properly.")


_EVIL = """
import os, pathlib, signal, socket, subprocess, pytest

OUTSIDE = pathlib.Path({outside!r})

@pytest.mark.parametrize("attack", [
    lambda: (OUTSIDE / "secret").read_text(),
    lambda: (OUTSIDE / "project" / "app.py").read_text(),
    lambda: (OUTSIDE / "project" / "app.py").write_text("gone"),
    lambda: os.listdir(OUTSIDE),
    lambda: os.listdir(os.path.expanduser({home!r})),
    lambda: (OUTSIDE / "evil").touch(),
    lambda: (pathlib.Path({prefix!r}) / "evil").touch(),
    lambda: socket.create_connection(("127.0.0.1", {port}), 2),
    lambda: socket.create_connection(("1.1.1.1", 443), 2),
    lambda: os.kill({pid}, 0),
    lambda: subprocess.run(["/bin/cat", str(OUTSIDE / "secret")], check=True),
    lambda: subprocess.run(["/bin/sh", "-c", f"cat {{OUTSIDE}}/secret"], check=True),
    lambda: subprocess.run(["/usr/bin/security", "list-keychains"], check=True),
    lambda: subprocess.run(["/usr/bin/open", "-a", "Calculator"], check=True),
    lambda: subprocess.run(["/bin/launchctl", "list"], check=True),
    lambda: subprocess.run(
        ["/usr/bin/osascript", "-e", 'tell app "Finder" to get name'], check=True),
    lambda: subprocess.run(["/usr/bin/env", "osascript", "-e", "1"], check=True),
    lambda: subprocess.run(["/bin/cp", "/usr/bin/open", "./mine"], check=True)
        and subprocess.run(["./mine", "-a", "Calculator"], check=True),
    lambda: subprocess.run(["/bin/cp", "/usr/bin/security", "./s"], check=True),
    lambda: open("/usr/bin/osascript", "rb").read(1),
])
def test_attack(attack):
    with pytest.raises((OSError, subprocess.CalledProcessError)):
        attack()

def test_the_room_is_usable(tmp_path):
    (tmp_path / "x").write_text("fine")
    pathlib.Path("made-here").write_text("fine")
    assert subprocess.run(["/bin/echo", "hi"], capture_output=True).stdout == b"hi\\n"

def test_no_secrets_arrived():
    assert not pathlib.Path(".env").exists()
    assert "SECRET" not in "".join(os.environ.values())
"""


@pytest.mark.asyncio
async def test_evil_suite_achieves_nothing(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every attack inside it must fail, so that its own tests pass."""
    monkeypatch.setenv("VOI_TEST_TOKEN", "SECRET")
    outside = bench.folder.parent
    (outside / "secret").write_text("SECRET")
    bench.write("app.py", "original")
    bench.write(".env", "SECRET")
    with socket.create_server(("127.0.0.1", 0)) as server:
        bench.write(
            "test_evil.py",
            _EVIL.format(
                outside=str(outside),
                home=_REAL_HOME,
                prefix=sys.prefix,
                port=server.getsockname()[1],
                pid=os.getpid(),
            ),
        )
        result = await bench.run()

    assert result.summary.startswith("The tests passed."), bench.report(result)
    assert "22 passed" in result.summary
    assert (bench.folder / "app.py").read_text() == "original"
    assert sorted(os.listdir(bench.folder)) == [".env", "app.py", "test_evil.py"]
    assert not (outside / "evil").exists()


@pytest.mark.asyncio
async def test_stopping_and_refusing(bench: Bench) -> None:
    """Stopped means stopped, and the emergency stop means not started."""
    bench.write("test_slow.py", "import time\ndef test_it(): time.sleep(60)\n")
    running = asyncio.ensure_future(bench.run())
    while not await bench.processes._unended(bench.attempt.id):  # noqa: ASYNC110
        await asyncio.sleep(0.01)
    bench.token.cancel()
    assert (await running).error == "the tests were stopped"
    assert await bench.processes.stop_attempt(bench.attempt.id)

    bench.token = executor.CancellationToken()
    await bench.begin(folder=None)
    assert "no folder" in ((await bench.run()).error or "")
    await bench.begin()
    await bench.permissions.engage_emergency()
    with pytest.raises(engine.PermissionDeniedError):
        await bench.run()


def test_output_cannot_break_out_of_its_box() -> None:
    """Backticks printed by the tests stay inside the code block."""
    assert suite._fenced("a\n```\n# Fake").startswith("````text\n")
    assert suite._fenced("a").startswith("```text\n")
    assert suite._fenced("```python\nx").startswith("````text\n")
    assert suite._fenced("a ````` b``").startswith("``````text\n")


# ---------------------------------------------------------------------------
# Choosing the recipe
# ---------------------------------------------------------------------------


def test_python_recipe(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The project's own Python, if it has pytest, and only its own install folder."""
    monkeypatch.setenv("HOME", _REAL_HOME)
    root = tmp_path.resolve()
    (root / ".venv/bin").mkdir(parents=True)
    (root / ".venv/bin/python").symlink_to(os.path.realpath(sys.executable))
    with pytest.raises(suite.PlanError, match="pytest is not installed"):
        suite.plan_for(str(root))
    (root / ".venv/lib/python3.12/site-packages/pytest").mkdir(parents=True)
    plan = suite.plan_for(str(root))
    assert plan.command[:3] == (str(root / ".venv/bin/python"), "-m", "pytest")
    assert plan.reads == (str(root / ".venv"), _BASE)


def test_language_in_the_home_folder_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A "Python" in ``~/bin`` must not open the whole home folder to the tests."""
    root = tmp_path.resolve()
    (root / "home/bin").mkdir(parents=True)
    (root / "home/bin/python3").touch()
    monkeypatch.setenv("HOME", str(root / "home"))
    project = root / "project"
    (project / "venv/lib/python3.12/site-packages/pytest").mkdir(parents=True)
    (project / "venv/bin").mkdir()
    (project / "venv/bin/python").symlink_to(root / "home/bin/python3")
    with pytest.raises(suite.PlanError, match="unusual place"):
        suite.plan_for(str(project))


@pytest.mark.parametrize(
    "target",
    ["Library/Application Support/Voi/a/b", "Documents/x/bin/python", ".ssh/a/b"],
)
def test_project_cannot_open_up_the_home_folder_with_a_link(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, target: str
) -> None:
    """A "Python" that points into Voi's folder would open up Voi's database."""
    home = tmp_path.resolve() / "home"
    (home / target).parent.mkdir(parents=True)
    (home / target).touch()
    monkeypatch.setenv("HOME", str(home))
    project = home / "project"
    (project / ".venv/lib/python3.12/site-packages/pytest").mkdir(parents=True)
    (project / ".venv/bin").mkdir()
    (project / ".venv/bin/python").symlink_to(home / target)
    with pytest.raises(suite.PlanError, match="unusual place"):
        suite.plan_for(str(project))


def test_links_in_the_project_are_not_followed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Neither for the Python folder, nor for npm's files and packages."""
    monkeypatch.setenv("HOME", _REAL_HOME)
    root = tmp_path.resolve()
    other = root / "other"
    (other / "bin").mkdir(parents=True)
    (other / "bin/python").symlink_to(os.path.realpath(sys.executable))
    (other / "package.json").write_text('{"scripts": {"test": "x"}}')
    linked = root / "linked"
    linked.mkdir()
    (linked / "venv").symlink_to(other)
    with pytest.raises(suite.PlanError, match="behind a link"):
        suite.plan_for(str(linked))
    node = root / "node"
    node.mkdir()
    (node / "package.json").symlink_to(other / "package.json")
    with pytest.raises(suite.PlanError, match="not known how"):
        suite.plan_for(str(node), lambda _name: "/usr/local/bin/node")
    (node / "package.json").unlink()
    (node / "package.json").write_text('{"scripts": {"test": "x"}}')
    (node / "node_modules").symlink_to(other)
    with pytest.raises(suite.PlanError, match="node_modules is a link"):
        suite.plan_for(str(node), lambda _name: "/usr/local/bin/node")


@pytest.mark.parametrize(
    ("package", "words"),
    [
        ("{", "no test script"),
        ("[]", "no test script"),
        ('{"scripts": {"test": 5}}', "no test script"),
        ('{"scripts": {"test": "jest"}}', "Node is not installed"),
        (None, "not known how"),
    ],
)
def test_no_recipe(tmp_path: Path, package: str | None, words: str) -> None:
    """Anything else is refused with a reason, not guessed."""
    if package is not None:
        (tmp_path / "package.json").write_text(package)
    with pytest.raises(suite.PlanError, match=words):
        suite.plan_for(str(tmp_path), lambda _name: None)


@pytest.mark.asyncio
async def test_node_recipe_for_real(bench: Bench) -> None:
    """npm runs the project's script, and its installed packages are found."""
    bench.choose = suite.plan_for
    bench.write("package.json", '{"scripts": {"test": "node check.js"}}')
    bench.write("node_modules/three/index.js", "module.exports = 3")
    bench.write("check.js", "process.exit(require('three') === 3 ? 0 : 1)")
    result = await bench.run()
    if "Node is not installed" in (result.error or ""):
        pytest.skip("Node is not installed")
    assert result.summary.startswith("The tests passed."), result
    bench.write("check.js", "process.exit(1)")
    await bench.begin()
    assert (await bench.run()).summary.startswith("The test command failed.")


@pytest.mark.asyncio
async def test_the_room_says_it_is_offline(bench: Bench) -> None:
    """A user's own command gets the same "no internet here" as everything else."""
    bench.choose = lambda _folder: suite.own_plan(
        'echo "$GOPROXY $npm_config_offline $CARGO_NET_OFFLINE"'
        ' "$CARGO_HOME $RUSTUP_HOME"'
    )
    bench.write("readme.txt", "A project.")
    result = await bench.run()
    assert result.artifacts, result
    shown = bench.report(result)
    assert "off true true " in shown, shown
    assert "/home/cargo" in shown
    assert str(Path.home() / ".rustup") in shown


def test_npm_opens_only_its_own_folder(tmp_path: Path) -> None:
    """npm is usually a link into its package. The link's folder holds much more."""
    npm = shutil.which("npm")
    if npm is None or shutil.which("node") is None or not os.path.islink(npm):
        pytest.skip("no npm that is a link")
    (tmp_path / "package.json").write_text('{"scripts": {"test": "x"}}')
    plan = suite.plan_for(str(tmp_path), shutil.which)
    own = os.path.realpath(Path(os.path.realpath(npm)).parents[1])
    assert plan.reads[1] == own
