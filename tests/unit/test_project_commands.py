"""Test commands for projects that Voi does not know (R12.2, R20.2)."""

import asyncio
from pathlib import Path

import pytest
from typer import testing

from voi import config
from voi.cli import app as app_module
from voi.cli import project_commands
from voi.memory import state_store
from voi.runtime import asking
from voi.security import engine


@pytest.fixture(autouse=True)
def project(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Give every test its own home folder with a project."""
    home = tmp_path.resolve() / "home"
    made = home / "Projects" / "shop"
    made.mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    return made


def _run(*words: str) -> testing.Result:
    """Type a command."""
    return testing.CliRunner().invoke(app_module.app, ["test-command", *words])


def test_by_hand(project: Path) -> None:
    """Saved, replaced and forgotten again. Odd commands are refused."""
    assert project_commands.remembered() == {}
    assert _run(str(project), "make test").exit_code == 0
    assert _run(str(project), "make check").exit_code == 0
    assert project_commands.remembered() == {str(project): "make check"}
    for words in ((), ("make", "--off"), ("a\nb",), ("a‮b",)):
        assert _run(str(project), *words).exit_code == 2
    assert _run("~", "make").exit_code == 1
    assert _run(str(project), "--off").exit_code == 0
    assert project_commands.remembered() == {}
    path = config.default_config_path(Path.home())
    path.write_text("[broken")
    assert project_commands.remembered() == {}


class Window:
    """Shows the question and clicks."""

    def __init__(self, yes: bool) -> None:
        """Decide beforehand."""
        self.yes = yes
        self.detail = ""
        self.desk: asking.ApprovalDesk

    def ask_step(self, number: str, _title: str, detail: str) -> bool:
        """Click a moment later."""
        self.detail = detail
        asyncio.get_running_loop().call_soon(self.desk.hear, number, self.yes)
        return True

    def end_ask(self, _number: str) -> None:
        """Nothing to take away."""


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("yes", "stopped", "saved"),
    [(True, False, True), (False, False, False), (True, True, False)],
)
async def test_proposed_by_voice(
    store: state_store.StateStore, project: Path, yes: bool, stopped: bool, saved: bool
) -> None:
    """Only with a click, inside the places, and not during an emergency stop."""
    permissions = engine.PermissionEngine(store)
    if stopped:
        await permissions.engage_emergency()
    shown: list[str] = []
    desk = asking.ApprovalDesk(lambda: permissions, shown.append, seconds=1)
    window = Window(yes)
    desk.window, window.desk = window, desk
    propose = project_commands.proposer(
        desk, lambda: permissions, (str(project.parent),), shown.append
    )
    propose(str(project), "make test")
    await asyncio.sleep(0.2)
    assert ("make test" in window.detail) is not stopped  # Not even shown during STOP.
    assert (str(project) in project_commands.remembered()) is saved


def test_what_cannot_be_remembered(project: Path) -> None:
    """A folder with the separator in its name, and an empty command."""
    odd = project.parent / "a :: b"
    odd.mkdir()
    for folder, command in ((str(odd), "make"), (str(project), "  ")):
        with pytest.raises(config.ConfigError):
            project_commands.remember(folder, command)
    assert _run(str(odd), "make").exit_code == 1
    assert project_commands.remembered() == {}
