"""The ``voi`` command: Voi's administrative terminal interface.

It provides ``voi doctor``, ``voi version`` (T01), ``voi emergency-stop``,
``voi emergency-reset`` (T05), ``voi start --foreground``, ``voi mic-check`` and
``voi choose-mic`` (T06). The other commands in comp12 section 10 are added by
the tasks that implement their behaviour, so no command here is a placeholder.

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
import sys
from collections.abc import Awaitable, Callable
from importlib import metadata
from pathlib import Path
from typing import Annotated

import typer

from voi.audio.backend import (
    AudioUnavailableError,
    SoundDeviceBackend,
    list_microphones,
)
from voi.audio.mic_check import describe, measure
from voi.cli.diagnostics import (
    default_environment,
    format_report,
    has_failures,
    run_diagnostics,
)
from voi.cli.settings_file import save_microphone
from voi.config import ConfigError, default_config_path, load_settings
from voi.memory.database import DatabaseError, default_database_path
from voi.memory.state_store import StateStore
from voi.security.credentials import CredentialError, read_credential
from voi.security.engine import PermissionEngine
from voi.security.files import FileAccessError

__all__ = [
    "app",
    "choose_mic",
    "doctor",
    "emergency_reset",
    "emergency_stop",
    "mic_check",
    "start",
    "version",
]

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


@app.command("mic-check")
def mic_check() -> None:
    """Find out which microphone hears you. Keep talking while it runs.

    \f

    :raises typer.Exit: With code 1 if no microphone hears anything.

    :side effects: Opens each microphone for three seconds. Nothing is stored or
        sent.
    """
    typer.echo("Keep talking normally. Nothing is recorded or sent.")
    levels = []
    try:
        for name, is_default in list_microphones():
            label = f"{name} (system default)" if is_default else name
            typer.echo(f"  {label}: ", nl=False)
            levels.append(measure(name, SoundDeviceBackend(name, "default")))
            typer.echo(describe(levels[-1]))
    except AudioUnavailableError as error:
        typer.echo(f"Cannot check: {error}")
        raise typer.Exit(code=1) from None
    heard = [level for level in levels if level.hears]
    if not heard:
        typer.echo("No microphone hears you. Allow your terminal app in System")
        typer.echo("Settings > Privacy & Security > Microphone, then reopen it.")
        raise typer.Exit(code=1)
    best = max(heard, key=lambda level: level.peak or 0)
    typer.echo(f"Loudest: {best.name}. To use it, run: voi choose-mic")


@app.command("choose-mic")
def choose_mic() -> None:
    """Pick the microphone Voi listens to, then try it.

    \f

    :raises typer.Abort: If the user leaves without choosing.
    :raises typer.Exit: With code 1 if the choice cannot be saved or the
        microphone does not hear the user. In the second case it stays saved.

    :side effects: Saves the choice in the configuration file, then opens that
        microphone for three seconds. Nothing heard is stored or sent.
    """
    path = default_config_path(Path.home())
    try:
        current = load_settings(path).audio.input_device
        names = ["default", *(name for name, _ in list_microphones())]
        for number, name in enumerate(names):
            label = "Same as the Mac (System Settings > Sound)" if not number else name
            typer.echo(f"  {number}. {label}{'  <- now' if name == current else ''}")
        numbers = {str(number): name for number, name in enumerate(names)}
        while (answer := typer.prompt("Type a number").strip()) not in numbers:
            typer.echo(f"Please type a number from 0 to {len(names) - 1}.")
        chosen = numbers[answer]
        save_microphone(path, chosen)
    except (AudioUnavailableError, ConfigError, FileAccessError) as error:
        typer.echo(f"Nothing was changed: {error}")
        raise typer.Exit(code=1) from None
    typer.echo("Saved. Now talk for three seconds. Nothing is recorded or sent.")
    level = measure(chosen, SoundDeviceBackend(chosen, "default"))
    typer.echo(f"Result: {describe(level)}")
    if not level.hears:
        typer.echo("Try another number: voi choose-mic. If none work, allow your")
        typer.echo("terminal app in System Settings > Privacy & Security > Microphone.")
        raise typer.Exit(code=1)
    typer.echo("Ready. Run: voi start --foreground")


@app.command()
def start(
    foreground: Annotated[
        bool, typer.Option("--foreground", help="Run in this terminal.")
    ] = False,
) -> None:
    """Talk to Voi. Press Enter to start and end a conversation.

    \f

    :param foreground: Required for now; background operation arrives with T12.
    :raises typer.Exit: With code 1 if Voi cannot start, 2 without the option.

    :side effects: Reads the Gemini key from the Keychain. During a conversation
        it uses the microphone and sends that audio to Gemini.
    """
    if not foreground:
        typer.echo("Background operation is not available yet. Use: --foreground")
        raise typer.Exit(code=2)
    try:
        settings = load_settings(default_config_path(Path.home()))
        if settings.voice.model is None:
            typer.echo("No voice model is set. Add this to config.toml and try again:")
            typer.echo('[voice]\nmodel = "gemini-3.8-live"')
            raise typer.Exit(code=1)
        key = read_credential("GEMINI_API_KEY")
    except (ConfigError, CredentialError) as error:
        typer.echo(f"Cannot start: {error}")
        raise typer.Exit(code=1) from None

    # Imported here so that the other commands stay fast.
    from voi.runtime.foreground import (
        TOOLS,
        Foreground,
        load_instruction,
        typed_commands,
    )
    from voi.voice.gemini import GeminiProvider
    from voi.voice.session import SessionLimits

    model = settings.voice.model

    async def run() -> None:
        """Open the store and obey typed commands until the user quits."""
        store = await StateStore.open(default_database_path(Path.home()))
        try:
            await Foreground(
                store,
                GeminiProvider(key, model, load_instruction(), TOOLS),
                SoundDeviceBackend(
                    settings.audio.input_device, settings.audio.output_device
                ),
                PermissionEngine(store),
                typer.echo,
                limits=SessionLimits(idle=settings.voice.inactivity_timeout_seconds),
            ).run(typed_commands(sys.stdin.readline))
        finally:
            await store.close()

    typer.echo("While a conversation is open, your speech is sent to Google Gemini.")
    try:
        asyncio.run(run())
    except DatabaseError as error:
        typer.echo(f"Cannot start: {error}")
        raise typer.Exit(code=1) from None
    except KeyboardInterrupt:
        typer.echo("Stopped.")
