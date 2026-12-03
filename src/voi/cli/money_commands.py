"""Money in the terminal: what Voi has spent, and how much it may.

- ``costs``: this month's estimate.
- ``spending-limit``: the monthly limit for background jobs, or ``off``.

Only these commands and the settings file change the limit. No model can.

Requirements: R14.3, R19.3, R19.4, R19.5.
"""

import asyncio
import os
from pathlib import Path
from typing import Annotated, Final

import typer

from voi import config
from voi.cli import settings_file
from voi.memory import database, ledger, state_store
from voi.security import files

__all__ = ["monthly_limit", "register"]

_MOST: Final[float] = 100_000.0
"""The most that the settings accept as a monthly limit."""


_Seen = tuple[str, tuple[int, int, int, int] | None]
_last: tuple[_Seen, float | None] | None = None


def monthly_limit() -> float | None:
    """Read the limit from the settings file, right now. Raises ``ConfigError``.

    The panel asks often, so an unchanged file is not read again. "Unchanged" means the
    same file, size and times, and Voi replaces the whole file when it saves.
    """
    global _last
    path = config.default_config_path(Path.home())
    try:
        status = os.stat(path)
        mark = (status.st_ino, status.st_size, status.st_mtime_ns, status.st_ctime_ns)
        seen: _Seen | None = (str(path), mark)
    except OSError:
        # Missing or unreadable: the proper way decides what that means.
        seen = None
    kept = _last
    if seen is not None and kept is not None and kept[0] == seen:
        return kept[1]
    limit = config.load_settings(path).models.limit
    _last = None if seen is None else (seen, limit)
    return limit


def costs() -> None:
    """Show what Voi has spent this month, as an estimate."""

    async def read() -> ledger.Month:
        """Open the book, read one page and close it."""
        store = await state_store.StateStore.open(
            database.default_database_path(Path.home())
        )
        try:
            return await ledger.Ledger(store, monthly_limit).month()
        finally:
            await store.close()

    try:
        month = asyncio.run(read())
    except (config.ConfigError, database.DatabaseError) as error:
        typer.echo(f"The costs cannot be read: {error}")
        raise typer.Exit(code=1) from None
    typer.echo(f"This month, about ${month.known:.2f}.")
    if month.held:
        typer.echo(
            f"Also counted: ${month.held:.2f} for jobs that are running or whose cost"
            " is unknown."
        )
    if month.unknown:
        typer.echo(f"Entries without a known cost: {month.unknown}.")
    if month.left is None:
        typer.echo("There is no monthly limit. Set one with: voi spending-limit 20")
    else:
        typer.echo(
            f"Limit: ${month.limit:.2f}. Left for background jobs: ${month.left:.2f}."
        )
    typer.echo(
        "These are estimates from token counts and list prices. The bill is made"
    )
    typer.echo("by Anthropic and Google.")


def spending_limit(
    amount: Annotated[str, typer.Argument(help="Dollars per month, or: off")],
) -> None:
    """Set how much Voi's background jobs may cost per month."""
    path = config.default_config_path(Path.home())
    try:
        if amount.strip().lower() == "off":
            typer.echo("Without a limit, only each job's own budget holds Voi back.")
            typer.confirm("Switch the monthly limit off?", abort=True)
            settings_file.save_setting(path, "models", "limit_enabled", False)
            typer.echo("There is no monthly limit now.")
            return
        dollars = float(amount.strip().lstrip("$"))
        if not 0 <= dollars <= _MOST:  # Also false for "nan".
            raise ValueError
        settings_file.save_settings(
            path, "models", {"monthly_limit_usd": dollars, "limit_enabled": True}
        )
    except ValueError:
        typer.echo(
            "Nothing was changed: give an amount from 0 to 100000, such as 20, or off."
        )
        raise typer.Exit(code=2) from None
    except (config.ConfigError, files.FileAccessError) as error:
        typer.echo(f"Nothing was changed: {error}")
        raise typer.Exit(code=1) from None
    typer.echo(f"New background jobs stop at about ${dollars:.2f} a month.")
    typer.echo("Conversations count too, but are never blocked.")


def register(app: typer.Typer) -> None:
    """Add these commands to Voi's front door."""
    app.command()(costs)
    app.command("spending-limit")(spending_limit)
