"""Reviewing Claude's changes in the terminal, for people who like to read diffs there.

- ``changes``: what is waiting, or one change set in full.
- ``apply``, ``discard`` and ``undo``: yes, no, and "on second thoughts".
- ``auto-apply``: a standing yes for one project. Off unless you set it.

These work whether Voi is running or not. The store has a lock, so the terminal and the
window cannot apply the same thing twice.

Requirements: R09.2, R09.3, R12.2, R14.3; ADR-42.
"""

import asyncio
import os
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated

import typer

from voi import config
from voi.cli import settings_file
from voi.execution import changes
from voi.memory import database, state_store
from voi.runtime import delegation, review
from voi.security import engine, files
from voi.security import models as security_models

__all__ = ["arranged_folders", "make_desk", "register", "save_arrangement"]


def arranged_folders() -> frozenset[str]:
    """Read which projects have a standing approval, right now. Trouble means none."""
    try:
        settings = config.load_settings(config.default_config_path(Path.home()))
    except config.ConfigError:
        return frozenset()
    return frozenset(map(_real, settings.agents.claude.auto_apply))


def _real(folder: str) -> str:
    """Return a folder's real path, spelled as on disk, even if it has vanished."""
    return files.true_path(os.path.expanduser(folder))


def save_arrangement(folder: str, on: bool) -> None:
    """Add or remove a standing approval. Raises if it cannot be saved."""
    path = config.default_config_path(Path.home())
    current = config.load_settings(path).agents.claude.auto_apply
    # Two spellings of the same folder are the same folder.
    chosen = [place for place in current if _real(place) != _real(folder)]
    if on:
        chosen.append(folder)
    settings_file.save_setting(path, "agents.claude", "auto_apply", chosen)


def make_desk(
    permissions: Callable[[], engine.PermissionEngine], places: tuple[str, ...]
) -> tuple[review.Reviewer, changes.ChangeStore]:
    """Return the desk and the store behind it, in Voi's private folder."""
    location = database.default_database_path(Path.home()).parent / "changes"
    store = changes.ChangeStore(location)
    desk = review.Reviewer(
        store,
        permissions,
        places,
        arranged=arranged_folders,
        arrange=save_arrangement,
        show=typer.echo,
    )
    return desk, store


def _places() -> tuple[str, ...]:
    """Return where the user allows Voi to work."""
    settings = config.load_settings(config.default_config_path(Path.home()))
    limits = settings.agents.claude
    usual = limits.folder if limits.enabled else None
    return delegation.check_places(
        [*(settings.files.places or ()), *([usual] if usual else [])]
    )


def _with_desk(
    work: Callable[[review.Reviewer, changes.ChangeStore], Awaitable[None]],
) -> None:
    """Do something at the desk. Any trouble is explained and gives exit code 1."""

    async def run() -> None:
        """Open the database for the permission engine, and close it again."""
        store = await state_store.StateStore.open(
            database.default_database_path(Path.home())
        )
        try:
            permissions = engine.PermissionEngine(store)
            await work(*make_desk(lambda: permissions, _places()))
        finally:
            await store.close()

    try:
        asyncio.run(run())
    except (changes.ChangeError, config.ConfigError, database.DatabaseError) as error:
        typer.echo(f"Not done: {error}")
        raise typer.Exit(code=1) from None


def _find(
    store: changes.ChangeStore, start: str | None, *states: changes.ChangeState
) -> changes.ChangeSet:
    """Return the one change set whose ID starts like this, or the newest in a state."""
    if start is None:
        for found, now in store.recent(None):
            if now in states:
                return found
        raise changes.ChangeError(f"no changes are {' or '.join(states)}")
    if not start.strip():
        raise changes.ChangeError("give the start of an ID, or nothing at all")
    matches = store.matching(start.strip().lower())
    if len(matches) != 1:
        raise changes.ChangeError("the ID fits no changes, or more than one")
    return matches[0]


def _describe(found: changes.ChangeSet, state: changes.ChangeState) -> None:
    """Print one change set in two lines."""
    typer.echo(f"{str(found.id)[:8]}  {state.value:9}  {changes.visible(found.title)}")
    typer.echo(f"          {changes.facts_about(found)}")


def _print_all(store: changes.ChangeStore, found: changes.ChangeSet) -> None:
    """Print a whole change set, or admit that it is cut."""
    text, complete = changes.diff_of(store, found)
    typer.echo(f"Folder: {changes.visible(found.folder)}")
    typer.echo(text)
    if not complete:
        typer.echo("NOT EVERYTHING IS SHOWN: the changes are too long.")


_Which = Annotated[
    str | None, typer.Argument(help="The start of the ID. Default: the newest.")
]


def show_changes(
    which: Annotated[
        str | None, typer.Argument(help="The start of an ID, to see everything.")
    ] = None,
) -> None:
    """List Claude's changes, or show one set in full."""

    async def work(_desk: review.Reviewer, store: changes.ChangeStore) -> None:
        """Print what was asked for."""
        if which is not None:
            found = _find(store, which, changes.ChangeState.WAITING)
            _describe(found, store.get(found.id)[1])
            _print_all(store, found)
            return
        recent = store.recent()
        for found, state in recent:
            _describe(found, state)
        if not recent:
            typer.echo("No changes yet.")

    _with_desk(work)


def apply(which: _Which = None) -> None:
    """Show waiting changes, ask, and apply exactly those to the project."""

    async def work(desk: review.Reviewer, store: changes.ChangeStore) -> None:
        """Show, ask and apply. The fingerprint is of what was shown."""
        found = _find(store, which, changes.ChangeState.WAITING)
        _print_all(store, found)
        _describe(found, store.get(found.id)[1])
        typer.confirm("Apply these changes?", abort=True)
        await desk.apply(found.id, found.digest, security_models.Approval.TERMINAL)
        typer.echo(f"Applied. Undo with: voi undo {str(found.id)[:8]}")

    _with_desk(work)


def undo(which: _Which = None) -> None:
    """Put back the files as they were before changes were applied."""

    async def work(desk: review.Reviewer, store: changes.ChangeStore) -> None:
        """Undo one change set."""
        # "Applying" is what is left if the Mac died in the middle.
        found = _find(
            store, which, changes.ChangeState.APPLIED, changes.ChangeState.APPLYING
        )
        await desk.undo(found.id, security_models.Approval.TERMINAL)
        typer.echo(f"Undone: {changes.visible(found.title)}")

    _with_desk(work)


def discard(which: _Which = None) -> None:
    """Throw waiting changes away. The project is not touched."""

    async def work(desk: review.Reviewer, store: changes.ChangeStore) -> None:
        """Discard one change set."""
        found = _find(store, which, changes.ChangeState.WAITING)
        await desk.discard(found.id)
        typer.echo(f"Discarded: {changes.visible(found.title)}")

    _with_desk(work)


def auto_apply(
    folder: Annotated[str, typer.Argument(help="The project folder.")],
    off: Annotated[bool, typer.Option("--off", help="Ask every time again.")] = False,
) -> None:
    """Apply changes in one project without asking, if its tests pass."""
    try:
        # A vanished folder must still be removable.
        real = _real(folder)
        if not off:
            real = delegation.check_folder(folder)
            typer.echo(f"Project: {real}")
            typer.echo("Claude's changes there will be applied at once if the tests")
            typer.echo("pass, no existing test was changed, and nothing was flagged.")
            typer.echo("You can undo each one. Everything else still waits for you.")
            typer.confirm("Switch this on?", abort=True)
        save_arrangement(real, not off)
    except (
        config.ConfigError,
        delegation.DelegationError,
        files.FileAccessError,
    ) as error:
        typer.echo(f"Nothing was changed: {error}")
        raise typer.Exit(code=1) from None
    typer.echo("Voi asks about every change there." if off else "Standing approval on.")


def register(app: typer.Typer) -> None:
    """Add these commands to Voi's front door."""
    app.command("changes")(show_changes)
    app.command()(apply)
    app.command()(undo)
    app.command()(discard)
    app.command("auto-apply")(auto_apply)
