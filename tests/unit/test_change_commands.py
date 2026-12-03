"""Reviewing changes in the terminal (R09.3, R12.2, R14.3)."""

import asyncio
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from typer import testing

from voi import config
from voi.cli import app as app_module
from voi.cli import change_commands
from voi.execution import changes
from voi.memory import database, state_store
from voi.security import engine


@pytest.fixture(autouse=True)
def project(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Give every test its own home folder with one allowed project."""
    home = tmp_path.resolve() / "home"
    made = home / "Projects" / "shop"
    made.mkdir(parents=True)
    (made / "app.py").write_text("old\n")
    monkeypatch.setenv("HOME", str(home))
    path = config.default_config_path(home)
    path.parent.mkdir(parents=True, mode=0o700)
    path.write_text('[files]\nplaces = ["~/Projects"]\n')
    return made


def _propose(project: Path, title: str = "Fix") -> changes.ChangeSet:
    """Store one waiting change."""
    _, store = change_commands.make_desk(lambda: engine.PermissionEngine, ())  # type: ignore[arg-type,return-value]
    before, after = (project.parents[2] / str(uuid4()) for _ in range(2))
    for place, text in ((before, "old\n"), (after, "new \x1b[31m\n")):
        place.mkdir()
        (place / "app.py").write_text(text)
    found, refused, contents = changes.compare(before, after)
    made = changes.ChangeSet(
        id=uuid4(),
        title=title,
        folder=str(project),
        files=found,
        refused=refused,
        created_at=datetime.now(UTC),
    )
    store.save(made, contents)
    return made


def _run(*words: str, answer: str = "") -> testing.Result:
    """Type a command."""
    return testing.CliRunner().invoke(app_module.app, list(words), input=answer)


def test_from_list_to_undo(project: Path) -> None:
    """See it, refuse once, approve, and change your mind."""
    assert "No changes yet." in _run("changes").output
    assert _run("apply").exit_code == 1
    found = _propose(project)
    start = str(found.id)[:8]
    listed = _run("changes").output
    assert start in listed
    assert "waiting" in listed
    whole = _run("changes", start).output
    assert "+new" in whole
    assert "\x1b" not in whole

    assert _run("apply", answer="n\n").exit_code == 1
    assert (project / "app.py").read_text() == "old\n"
    assert "Undo with" in _run("apply", start, answer="y\n").output
    assert (project / "app.py").read_text().startswith("new")
    assert "Undone" in _run("undo").output
    assert (project / "app.py").read_text() == "old\n"
    assert _run("discard", start).exit_code == 1


def test_discard_and_unclear_ids(project: Path) -> None:
    """Thrown away without touching anything. A vague ID does nothing."""
    _propose(project)
    _propose(project)
    assert _run("discard", "").exit_code == 1
    assert "Discarded" in _run("discard").output
    assert (project / "app.py").read_text() == "old\n"


def test_old_and_half_applied_changes_are_found(project: Path) -> None:
    """Twenty newer sets hide nothing, and a crash in the middle can be undone."""
    first = _propose(project, "First")
    _, store = change_commands.make_desk(lambda: engine.PermissionEngine, ())  # type: ignore[arg-type,return-value]
    for _ in range(21):
        store.discard(_propose(project).id)
    assert "First" in _run("discard").output

    crashed = _propose(project, "Crashed")
    (project / "app.py").write_text("new \x1b[31m\n")
    store._set_state(crashed.id, changes.ChangeState.APPLYING)
    assert "Undone: Crashed" in _run("undo").output
    assert (project / "app.py").read_text() == "old\n"
    for vague in ("", "  "):
        assert "give the start" in _run("changes", vague).output
    assert first.title in _run("changes", str(first.id).upper()).output


def test_auto_apply_knows_a_folder_by_any_spelling(project: Path) -> None:
    """Written by hand with a tilde, taken back with the full path, and it works."""
    path = config.default_config_path(Path.home())
    text = '[agents.claude]\nauto_apply = ["~/Projects/../Projects/shop"]\n'
    path.write_text(path.read_text() + text)
    assert change_commands.arranged_folders() == {str(project)}
    assert _run("auto-apply", str(project), "--off").exit_code == 0
    assert change_commands.arranged_folders() == frozenset()


def test_claudes_folder_is_no_place_while_claude_is_off(project: Path) -> None:
    """``voi claude-off`` takes the folder back as well."""
    other = project.parents[1] / "other"
    other.mkdir()
    path = config.default_config_path(Path.home())
    for on, places in ((True, 2), (False, 1)):
        path.write_text(
            '[files]\nplaces = ["~/Projects"]\n[agents.claude]\n'
            f'enabled = {str(on).lower()}\nfolder = "{other}"\n'
        )
        assert len(change_commands._places()) == places


def test_emergency_stop_also_stops_the_terminal(project: Path) -> None:
    """The red button does not care where the yes comes from."""
    _propose(project)
    assert _run("emergency-stop").exit_code == 0
    refused = _run("apply", answer="y\n")
    assert refused.exit_code == 1
    assert "not allowed" in refused.output
    assert (project / "app.py").read_text() == "old\n"


def test_auto_apply_on_and_off(project: Path) -> None:
    """Off by default, on only after a yes, and removable even if the folder is gone."""
    assert change_commands.arranged_folders() == frozenset()
    assert _run("auto-apply", str(project), answer="n\n").exit_code == 1
    assert change_commands.arranged_folders() == frozenset()
    assert _run("auto-apply", str(project), answer="y\n").exit_code == 0
    assert change_commands.arranged_folders() == {str(project)}
    (project / "app.py").unlink()
    project.rmdir()
    assert _run("auto-apply", str(project)).exit_code == 1
    assert _run("auto-apply", str(project), "--off").exit_code == 0
    assert change_commands.arranged_folders() == frozenset()


def test_broken_settings_change_nothing(project: Path) -> None:
    """No settings, no places, no standing approval."""
    _propose(project)
    config.default_config_path(Path.home()).write_text("[broken")
    assert change_commands.arranged_folders() == frozenset()
    assert _run("apply", answer="y\n").exit_code == 1
    assert _run("auto-apply", str(project), answer="y\n").exit_code == 1


def test_the_private_folder_is_used() -> None:
    """Old file contents lie next to the database, for this user only."""

    async def touch() -> None:
        """Create the database."""
        location = database.default_database_path(Path.home())
        await (await state_store.StateStore.open(location)).close()

    asyncio.run(touch())
    _, store = change_commands.make_desk(lambda: engine.PermissionEngine, ())  # type: ignore[arg-type,return-value]
    place = database.default_database_path(Path.home()).parent / "changes"
    assert store._root == place
