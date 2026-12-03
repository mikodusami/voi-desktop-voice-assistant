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
    """Read the allowed commands, right now. Trouble means none."""
    try:
        settings = config.load_settings(config.default_config_path(Path.home()))
    except config.ConfigError:
        return {}
    return settings.testing.by_folder


def remember(folder: str, command: str | None) -> None:
    """Save a project's command, or forget it with ``None``. Raises if that fails."""
    path = config.default_config_path(Path.home())
    known = dict(config.load_settings(path).testing.by_folder)
    known.pop(folder, None)
    if command is not None:
        known[folder] = command
    lines = [f"{place} :: {words}" for place, words in known.items()]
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
        """Ask, and save after a yes."""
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
