"""How your projects are tested, when Voi does not know: proposed once, then remembered.

Voi proposes a command, you see it on the screen and decide with a click. The same can
be done here: ``voi test-command FOLDER "make test"``, or ``--off``.

Requirements: R07.2, R12.2, R14.3, R20.2; ADR-49.
"""

import asyncio
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Annotated

import typer

from voi import config
from voi.cli import settings_file
from voi.execution import changes
from voi.runtime import asking, delegation
from voi.security import engine, files

__all__ = ["proposer", "register", "remember", "remembered"]


def remembered() -> Mapping[str, str]:
    """Read the allowed commands, right now, by folder as spelled on disk.

    Trouble means none.
    """
    try:
        settings = config.load_settings(config.default_config_path(Path.home()))
    except config.ConfigError:
        return {}
    return {
        files.true_path(place): words
        for place, words in settings.testing.by_folder.items()
    }


_MARK = " :: "
"""Between the folder and the command in the settings file."""


def remember(folder: str, command: str | None) -> None:
    """Save a project's command, or forget it with ``None``. Raises if that fails.

    A folder whose name contains the mark between folder and command cannot be saved:
    read back, part of its name would become part of the command.
    """
    if _MARK in folder:
        problem = f'a folder name with "{_MARK.strip()}"'
        raise config.ConfigError(Path(folder), (problem,))
    if command is not None and not command.strip():
        raise config.ConfigError(Path(folder), ("an empty command",))
    path = config.default_config_path(Path.home())
    folder = files.true_path(folder)
    # One entry per folder, however it was spelled when it was saved.
    known = {
        files.true_path(place): words
        for place, words in config.load_settings(path).testing.by_folder.items()
    }
    known.pop(folder, None)
    if command is not None:
        known[folder] = command
    lines = [f"{place}{_MARK}{words}" for place, words in known.items()]
    settings_file.save_setting(path, "testing", "commands", lines)


def proposer(
    desk: asking.ApprovalDesk,
    permissions: Callable[[], engine.PermissionEngine],
    places: tuple[str, ...],
    show: Callable[[str], None],
) -> Callable[[str, str], None]:
    """Return a function that shows a proposal and returns at once."""
    waiting: set[asyncio.Task[None]] = set()

    async def ask(folder: str, command: str) -> None:
        """Ask, and save after a yes. While STOP is on, nothing is even shown."""
        if await permissions().emergency_engaged():
            show("The test command was not proposed, because STOP is on.")
            return
        yes = await desk.ask_arrangement(
            f"How {Path(folder).name} is tested",
            f"Voi wants to remember this command for {folder}:\n\n{command}\n\nIt runs"
            " only on a copy, in the locked room without internet.",
            lambda: permissions().may_arrange(folder, places, on=True),
        )
        if not yes:
            return
        try:
            await asyncio.to_thread(remember, folder, command)
        except (config.ConfigError, files.FileAccessError) as error:
            show(f"The test command was not saved: {error}")
            return
        show(f"Remembered for {Path(folder).name}: {changes.visible(command)}")

    def propose(folder: str, command: str) -> None:
        """Start asking."""
        job = asyncio.ensure_future(ask(folder, command))
        waiting.add(job)
        job.add_done_callback(waiting.discard)

    return propose


def test_command(
    folder: Annotated[str, typer.Argument(help="The project folder.")],
    command: Annotated[str, typer.Argument(help="Such as: make test")] = "",
    off: Annotated[bool, typer.Option("--off", help="Forget it.")] = False,
) -> None:
    """Set how one project is tested. It only ever runs in the locked room."""
    if off == bool(command.strip()) or not command.isprintable():
        typer.echo('Give a command, such as "make test", or --off.')
        raise typer.Exit(code=2)
    try:
        real = delegation.check_folder(folder)
        remember(real, None if off else command.strip())
    except (
        config.ConfigError,
        delegation.DelegationError,
        files.FileAccessError,
    ) as error:
        typer.echo(f"Nothing was changed: {error}")
        raise typer.Exit(code=1) from None
    typer.echo("Forgotten." if off else f"Remembered for {real}.")


def register(app: typer.Typer) -> None:
    """Add this command to Voi's front door."""
    app.command("test-command")(test_command)
