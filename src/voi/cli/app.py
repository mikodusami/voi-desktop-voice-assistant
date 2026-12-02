"""The ``voi`` command: Voi's administrative terminal interface.

T01 provides ``voi doctor`` and ``voi version``. The other commands in comp12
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

from importlib import metadata

import typer

from voi.cli.diagnostics import (
    default_environment,
    format_report,
    has_failures,
    run_diagnostics,
)

__all__ = ["app", "doctor", "version"]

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

    :side effects: Reads the configuration file, starts up to three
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
