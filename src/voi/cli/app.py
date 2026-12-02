"""The ``voi`` command: Voi's administrative terminal interface.

It provides ``voi doctor``, ``voi version`` (T01), ``voi emergency-stop`` and
``voi emergency-reset`` (T05). The other commands in comp12
section 10 are added by the tasks that implement their behaviour, so no
command here is a placeholder.

.. important::

   ``pretty_exceptions_show_locals`` is ``False`` explicitly. Local variables
   can hold raw configuration content, which must never reach the terminal
   through a traceback (R13.4).

:requirements: R14.3 (local terminal administration and diagnostics), R13.4
    (no secret values in output).

.. seealso::

   ``docs/product-and-systemdesign-docs/LLD/comp12-processsupervisorapplicatonlifecycle.md``
      Section 10 (terminal interface).
"""

import asyncio
from collections.abc import Awaitable, Callable
from importlib import metadata
from pathlib import Path

import typer

from voi.cli.diagnostics import (
    default_environment,
    format_report,
    has_failures,
    run_diagnostics,
)
from voi.memory.database import default_database_path
from voi.memory.state_store import StateStore
from voi.security.engine import PermissionEngine

__all__ = ["app", "doctor", "emergency_reset", "emergency_stop", "version"]

app = typer.Typer(
    name="voi",
    help="Administer Voi. Voice is the primary interface; this is for maintenance.",
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_show_locals=False,
)
"""The Typer application run by the ``voi`` console script."""


@app.command()
def doctor() -> None:
    """Check this installation and report what is missing.

    \f

    :raises typer.Exit: With code 1 if any check fails. Warnings and checks
        that could not run do not change the exit code.

    :side effects: Reads the configuration file, starts up to two
        short-lived Keychain presence lookups and prints the report. No
        secret is read.
    """
    results = run_diagnostics(default_environment())
    typer.echo(format_report(results))
    if has_failures(results):
        raise typer.Exit(code=1)


@app.command()
def version() -> None:
    """Show the installed Voi version.

    \f

    :raises importlib.metadata.PackageNotFoundError: If the package is not
        installed.

    :side effects: Prints the version from the installed package metadata.
    """
    typer.echo(f"voi {metadata.version('voi')}")


def _change_latch(change: Callable[[PermissionEngine], Awaitable[None]]) -> None:
    """Open the database, change the emergency latch and close it again.

    :param change: What to do with the latch.
    :raises typer.Exit: With code 1 if the latch could not be changed.
    """

    async def run() -> None:
        """Apply the change to the stored latch."""
        store = await StateStore.open(default_database_path(Path.home()))
        try:
            await change(PermissionEngine(store))
        finally:
            await store.close()

    try:
        asyncio.run(run())
    except Exception as error:
        typer.echo(f"FAILED: the latch was not changed ({type(error).__name__}).")
        raise typer.Exit(code=1) from None


@app.command("emergency-stop")
def emergency_stop() -> None:
    """Block all new work and stop everything Voi is running.

    \f

    Works offline and without a reply from a running Voi, which notices the
    stored latch by itself.

    :raises typer.Exit: With code 1 if the latch could not be stored.

    :side effects: Writes the emergency latch to the database.
    """
    _change_latch(lambda engine: engine.engage_emergency())
    typer.echo("Emergency stop is active. New work is blocked; a running Voi stops.")
    typer.echo("Work already finished is not undone. Reset: voi emergency-reset")


@app.command("emergency-reset")
def emergency_reset() -> None:
    """Allow work again after an emergency stop.

    \f

    :raises typer.Abort: If the user declines.
    :raises typer.Exit: With code 1 if the latch could not be stored.

    :side effects: Clears the emergency latch. Stopped work is not restarted.
    """
    typer.confirm("Allow Voi to run work again?", abort=True)
    _change_latch(lambda engine: engine.reset_emergency())
    typer.echo("Emergency stop is off. Stopped work was not restarted.")
