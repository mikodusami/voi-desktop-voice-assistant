"""The front door. Every ``voi something`` you type in the terminal lands here.

This file is a receptionist: it picks up, works out what you want, and sends you
to the part of Voi that does the real work. It is not paid enough to do more.

Who answers what:

- ``doctor``: "am I set up properly?"
- ``version``: "how old am I?"
- ``emergency-stop`` and ``emergency-reset``: the big red button, and un-pressing it.
- ``mic-check`` and ``choose-mic``: "hello? is this thing on?"
- ``claude-on`` and ``claude-off``: let Claude out of its box, or put it back.
- ``wake-on`` and ``wake-off``: "Hey Voi", or a bit of peace.
- ``places``: where Voi may look for your files.
- ``changes``, ``apply``, ``discard``, ``undo`` and ``auto-apply``: what Claude wants to
  change. They live next door, in ``change_commands.py``.
- ``costs`` and ``spending-limit``: the money, in ``money_commands.py``.
- ``start``: the actual talking.

If a command is not finished, it is not here. No fake buttons.

House rules:

- When Voi crashes, it must not print its variables. Your settings could be in
  there, and somebody always pastes an API key in the wrong place. That is why
  ``pretty_exceptions_show_locals`` is off. Leave it off.
- In the commands below, ``--help`` shows the text above ``\\f`` to users, so that
  part stays sensible. Everything after ``\\f`` is backstage. Swearing at the
  code goes there.

Requirements: R14.3 (terminal admin), R13.4 (no secrets on screen).
"""

import asyncio
import contextlib
import logging
import signal
import sys
from collections.abc import Awaitable, Callable
from importlib import metadata
from pathlib import Path
from typing import TYPE_CHECKING, Annotated
from uuid import uuid4

import typer

from voi import config
from voi.audio import backend
from voi.audio import mic_check as audio_mic_check
from voi.cli import (
    change_commands,
    control_commands,
    diagnostics,
    money_commands,
    project_commands,
    settings_file,
)
from voi.memory import database, ledger, state_store
from voi.security import credentials, engine, files
from voi.voice import provider as voice_provider

if TYPE_CHECKING:
    from voi.runtime import asking

__all__ = [
    "app",
    "choose_mic",
    "claude_off",
    "claude_on",
    "doctor",
    "emergency_reset",
    "emergency_stop",
    "mic_check",
    "places",
    "start",
    "version",
    "wake_off",
    "wake_on",
]

app = typer.Typer(
    name="voi",
    help="Administer Voi. Voice is the primary interface; this is for maintenance.",
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_show_locals=False,
)
"""The switchboard. Typer turns the functions below into terminal commands."""

change_commands.register(app)
control_commands.register(app)
money_commands.register(app)
project_commands.register(app)


@app.command()
def doctor() -> None:
    """Check this installation and report what is missing.

    \f

    Voi goes for a check-up. Any outright failure exits with code 1. Warnings do
    not: nobody calls an ambulance for a sneeze.

    It asks the Keychain whether your keys exist. It never looks at them.
    """
    results = diagnostics.run_diagnostics(diagnostics.default_environment())
    typer.echo(diagnostics.format_report(results))
    if diagnostics.has_failures(results):
        raise typer.Exit(code=1)


@app.command("google-sign-in")
def google_sign_in(
    key_file: Annotated[
        Path | None,
        typer.Argument(
            help='The JSON file of your own Google Cloud "Desktop app" sign-in key.'
            " Default: ~/.config/voi/google_credentials.json"
        ),
    ] = None,
) -> None:
    """Sign in to Google once, for Google Docs and Gmail drafts.

    \f

    Your browser opens Google's page, where you allow three things: files Voi makes in
    your Drive, reading mail, and making drafts. Voi never sends mail. The key and the
    long-lived pass go to the Keychain; nothing is written anywhere else.

    Voi ships with no Google project of its own. Everyone makes their own, so nobody
    who copies this code borrows yours (``docs/GOOGLE-SETUP.md``).
    """
    import webbrowser

    from voi.security import google_account

    key_file = key_file or Path.home() / ".config" / "voi" / "google_credentials.json"
    try:
        client = google_account.OAuthClient.from_json(
            key_file.expanduser().read_text(encoding="utf-8")
        )
    except OSError:
        typer.echo(
            f"No sign-in key can be read at {key_file}. Voi has no Google project of"
            " its own: make yours as docs/GOOGLE-SETUP.md explains."
        )
        raise typer.Exit(code=1) from None
    except google_account.GoogleSignInError as error:
        typer.echo(str(error))
        raise typer.Exit(code=1) from None
    typer.echo("Your browser opens Google's sign-in page. Allow all three permissions.")
    try:
        refresh = asyncio.run(google_account.sign_in(client, webbrowser.open))
        credentials.save_credential("GOOGLE_OAUTH_CLIENT", client.as_secret())
        credentials.save_credential("GOOGLE_REFRESH_TOKEN", refresh)
    except (google_account.GoogleSignInError, credentials.CredentialError) as error:
        typer.echo(f"FAILED: {error}")
        raise typer.Exit(code=1) from None
    typer.echo(
        "Signed in. Jobs can now write in Google Docs and make Gmail drafts. In"
        " Google's Testing mode, sign in again after seven days."
    )


@app.command()
def version() -> None:
    """Show the installed Voi version.

    \f

    The easiest job in the building. The number comes from the installed package,
    so there is no second copy to forget to update.
    """
    typer.echo(f"voi {metadata.version('voi')}")


Change = Callable[[engine.PermissionEngine, state_store.StateStore], Awaitable[None]]
"""Flips the latch, given the permission engine and the open database."""


def _change_latch(change: Change) -> None:
    """Press or un-press the big red button, then tidy up.

    The "latch" is a switch saved in the database. Both emergency commands need the
    same boring steps (open database, flip switch, close database), so they share
    this and only pass in which way to flip.

    If anything goes wrong it says FAILED and exits with code 1. An emergency stop
    that lies about working is just a decoration.
    """

    async def run() -> None:
        """Open, flip, close. The close happens even if the flip blows up."""
        store = await state_store.StateStore.open(
            database.default_database_path(Path.home())
        )
        try:
            await change(engine.PermissionEngine(store), store)
        finally:
            await store.close()

    try:
        asyncio.run(run())
    except Exception as error:
        typer.echo(f"FAILED: the latch was not changed ({type(error).__name__}).")
        raise typer.Exit(code=1) from None


async def _stop_all(
    permissions: engine.PermissionEngine, store: state_store.StateStore
) -> None:
    """Latch STOP, then cancel all unfinished work in the database.

    Voi may not be running, or may be frozen. Work that waited in the queue must not
    start later, after a reset, as if nothing had happened. A running Voi also stops
    its own work, as it does for any STOP.
    """
    from voi.orchestration import orchestrator

    await permissions.engage_emergency()
    async with store.transaction("emergency", uuid4()) as tx:
        await orchestrator.cancel_unfinished(tx)


@app.command("emergency-stop")
def emergency_stop() -> None:
    """Block all new work and stop everything Voi is running.

    \f

    The big red button. It works with no internet and needs no reply from a running
    Voi: it just writes "STOP" in the database, and a running Voi checks that about
    four times a second.

    It cannot un-send, un-delete or un-cook anything already done.
    """
    _change_latch(_stop_all)
    typer.echo("Emergency stop is active. New work is blocked; a running Voi stops.")
    typer.echo("Work already finished is not undone. Reset: voi emergency-reset")


@app.command("emergency-reset")
def emergency_reset() -> None:
    """Allow work again after an emergency stop.

    \f

    Asks "are you sure?" first, because past you pressed that button for a reason.
    Say no and nothing changes.

    Stopped work stays dead. Voi does not do zombies.
    """
    typer.confirm("Allow Voi to run work again?", abort=True)
    _change_latch(lambda permissions, _store: permissions.reset_emergency())
    typer.echo("Emergency stop is off. Stopped work was not restarted.")


@app.command("mic-check")
def mic_check() -> None:
    """Find out which microphone hears you. Keep talking while it runs.

    \f

    Opens every microphone for three seconds, one at a time, and scores how loud you
    were. One-two, one-two. It remembers one number per mic and no audio.

    Exits with code 1 if every single mic ignored you, or if the Mac will not even
    say which mics it has.
    """
    typer.echo("Keep talking normally. Nothing is recorded or sent.")
    levels = []
    try:
        for name, is_default in backend.list_microphones():
            label = f"{name} (system default)" if is_default else name
            typer.echo(f"  {label}: ", nl=False)
            levels.append(
                audio_mic_check.measure(
                    name, backend.SoundDeviceBackend(name, "default")
                )
            )
            typer.echo(audio_mic_check.describe(levels[-1]))
    except backend.AudioUnavailableError as error:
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

    This exists because Tish said "i should be able to set it myself cmon". Fair.

    Shows a numbered menu, keeps asking until you type a real number, saves it, then
    listens for three seconds to prove the thing works. Again: nothing is recorded.

    - Leave without choosing: nothing is saved.
    - Saving fails: it says so, exits with code 1, and your file is untouched.
    - Your pick is deaf: exits with code 1, but the choice stays saved.
    """
    path = config.default_config_path(Path.home())
    try:
        current = config.load_settings(path).audio.input_device
        names = ["default", *(name for name, _ in backend.list_microphones())]
        for number, name in enumerate(names):
            label = "Same as the Mac (System Settings > Sound)" if not number else name
            typer.echo(f"  {number}. {label}{'  <- now' if name == current else ''}")
        numbers = {str(number): name for number, name in enumerate(names)}
        while (answer := typer.prompt("Type a number").strip()) not in numbers:
            typer.echo(f"Please type a number from 0 to {len(names) - 1}.")
        chosen = numbers[answer]
        settings_file.save_microphone(path, chosen)
    except (
        backend.AudioUnavailableError,
        config.ConfigError,
        files.FileAccessError,
    ) as error:
        typer.echo(f"Nothing was changed: {error}")
        raise typer.Exit(code=1) from None
    typer.echo("Saved. Now talk for three seconds. Nothing is recorded or sent.")
    level = audio_mic_check.measure(
        chosen, backend.SoundDeviceBackend(chosen, "default")
    )
    typer.echo(f"Result: {audio_mic_check.describe(level)}")
    if not level.hears:
        typer.echo("Try another number: voi choose-mic. If none work, allow your")
        typer.echo("terminal app in System Settings > Privacy & Security > Microphone.")
        raise typer.Exit(code=1)
    typer.echo("Ready. Run: voi start --foreground")


@app.command("claude-on")
def claude_on(
    folder: Annotated[str, typer.Argument(help="The one folder Claude may read.")],
) -> None:
    """Let Claude read a copy of one folder when you ask Voi for it.

    \f

    Says exactly what that means and asks first, because code leaves this Mac. Then it
    saves the folder, and only after that the switch. If the second step fails, Claude
    stays off.

    Exits with code 1 if the folder will not do or nothing could be saved.
    """
    from voi.runtime import delegation

    try:
        real = delegation.check_folder(folder)
        delegation.find_claude()
    except delegation.DelegationError as error:
        typer.echo(f"Nothing was changed: {error}")
        raise typer.Exit(code=1) from None
    typer.echo(f"Folder: {real}")
    typer.echo("When you ask for a job, Claude reads a copy of it, which is sent to")
    typer.echo("Anthropic and billed to your API key. Known secret files are left out,")
    typer.echo("but a password typed inside ordinary code is not.")
    typer.confirm("Switch Claude on?", abort=True)
    path = config.default_config_path(Path.home())
    try:
        settings_file.save_setting(path, "agents.claude", "folder", real)
        settings_file.save_setting(path, "agents.claude", "enabled", True)
    except (config.ConfigError, files.FileAccessError) as error:
        typer.echo(f"Claude was not switched on: {error}")
        raise typer.Exit(code=1) from None
    typer.echo("Claude is on. It needs ANTHROPIC_API_KEY in the Keychain: voi doctor")
    typer.echo("Restart Voi if it is running.")


@app.command("claude-off")
def claude_off() -> None:
    """Stop Voi from using Claude.

    \f

    Only the switch changes; the folder is remembered. A Voi that is already running
    keeps going until you restart it. In a hurry? That is what ``emergency-stop`` is
    for.
    """
    path = config.default_config_path(Path.home())
    try:
        settings_file.save_setting(path, "agents.claude", "enabled", False)
    except (config.ConfigError, files.FileAccessError) as error:
        typer.echo(f"Nothing was changed: {error}")
        raise typer.Exit(code=1) from None
    typer.echo("Claude is off. Restart Voi if it is running.")


@app.command()
def places() -> None:
    """Choose where Voi may look for files.

    \f

    ``voi start`` asks the same question once. This is for changing your mind.
    """
    _ask_about_places()


def _ask_about_places() -> tuple[str, ...]:
    """Ask once where Voi may look, save the answer and return the places.

    The first yes also switches Claude on, and the question says what that means. A no
    is saved too, so Voi does not nag. If there is nobody to ask, or the answer cannot
    be saved, the answer is "nowhere", for now.
    """
    from voi.runtime import delegation

    usual = [f"~/{name}" for name in ("Projects", "Documents", "Desktop")]
    chosen = [place for place in usual if Path(place).expanduser().is_dir()]
    typer.echo("May Voi look for files in these places, when you ask it to?")
    typer.echo(f"  {', '.join(chosen) or '(none found)'}")
    typer.echo("It can look, not change. Matching names and files you ask about go to")
    typer.echo("Google. If you ask for work on a project, Claude gets a copy of that")
    typer.echo("one folder, which goes to Anthropic and is billed to your API key.")
    typer.echo(
        "Known secret files are left out. Changes to the copy reach your project"
    )
    typer.echo("only when you approve them.")
    try:
        answer = typer.prompt(
            "Press Enter for yes, type n for no, or type folders with commas between",
            default="yes",
            show_default=False,
        ).strip()
    except typer.Abort:
        typer.echo("")
        return ()
    if answer.casefold() in {"n", "no"}:
        chosen = []
    elif answer.casefold() not in {"y", "yes"}:
        chosen = []
        for place in filter(None, (part.strip() for part in answer.split(","))):
            try:
                # The real path, or "work" would mean another folder tomorrow.
                chosen.append(delegation.check_folder(place))
            except delegation.DelegationError as error:
                typer.echo(f"Left out {place}: {error}")
        if not chosen:
            typer.echo("None of that can be used, so nothing was saved. Try again with")
            typer.echo("voi places, or answer n if Voi should look nowhere.")
            return ()
    path = config.default_config_path(Path.home())
    try:
        first_time = config.load_settings(path).files.places is None
        settings_file.save_setting(path, "files", "places", chosen)
        # Only the first time: a later "voi claude-off" must stay off.
        if chosen and first_time:
            settings_file.save_setting(path, "agents.claude", "enabled", True)
    except (config.ConfigError, files.FileAccessError) as error:
        typer.echo(f"The answer was not saved: {error}")
        return ()
    typer.echo("Saved. Change it any time with: voi places")
    return tuple(chosen)


@app.command("wake-on")
def wake_on() -> None:
    """Let "Hey Voi" start a conversation while Voi is running.

    \f

    Says plainly that the microphone stays open, because the orange dot will tell on us
    anyway. Needs the Swift app, and says how to build it if it is missing.
    """
    from voi.runtime import wake as runtime_wake

    try:
        runtime_wake.find_app()
    except runtime_wake.WakeError as error:
        typer.echo(f"Nothing was changed: {error}")
        raise typer.Exit(code=1) from None
    typer.echo(
        "While Voi runs, the microphone stays open and macOS shows its orange dot."
    )
    typer.echo(
        "Speech is checked on this Mac only. Nothing is sent to Google until the"
    )
    typer.echo("wake phrase is heard. In Voi, m turns it off and on.")
    typer.confirm("Switch wake listening on?", abort=True)
    _save_wake(enabled=True)


@app.command("wake-off")
def wake_off() -> None:
    """Stop waiting for "Hey Voi". Enter still works."""
    _save_wake(enabled=False)


def _save_wake(*, enabled: bool) -> None:
    """Save the switch, or exit with code 1 and say why not."""
    path = config.default_config_path(Path.home())
    try:
        settings_file.save_setting(path, "audio", "wake_enabled", enabled)
    except (config.ConfigError, files.FileAccessError) as error:
        typer.echo(f"Nothing was changed: {error}")
        raise typer.Exit(code=1) from None
    typer.echo(
        f"Wake listening is {'on' if enabled else 'off'}. Restart Voi if it runs."
    )


async def _may_open(
    asks: "asking.ApprovalDesk",
    permissions: Callable[[], engine.PermissionEngine],
    where: str,
) -> bool:
    """Ask the user whether Voi's own browser window may open, unless STOP is on."""

    async def calm() -> bool:
        """Return whether the emergency stop is off."""
        return not await permissions().emergency_engaged()

    return await calm() and await asks.ask_arrangement(
        "Open Voi's browser window",
        f"Voi's own browser would open at: {where}\n\nIt is signed in wherever you"
        " signed in before. No AI watches it.",
        calm,
    )


async def _cancelled(job: asyncio.Task[None]) -> None:
    """Stop a background job and wait until it really has stopped."""
    job.cancel()
    await asyncio.gather(job, return_exceptions=True)


def _voice_cost(prices: config.ModelSettings, used: voice_provider.TokensUsed) -> float:
    """Return roughly what a stretch of conversation costs, in dollars."""
    return (
        used.text_in * prices.voice_text_input
        + used.audio_in * prices.voice_audio_input
        + used.image_in * prices.voice_image_input
        + used.text_out * prices.voice_text_output
        + used.audio_out * prices.voice_audio_output
    ) / 1_000_000


@app.command()
def start(
    foreground: Annotated[
        bool, typer.Option("--foreground", help="Run in this terminal.")
    ] = False,
    detached: Annotated[bool, typer.Option("--detached", hidden=True)] = False,
) -> None:
    """Start Voi in the background, or in this terminal with --foreground.

    \f

    The main event. Before the show it checks three things: your settings make
    sense, you named a voice model, and the Gemini key is in the Keychain. Miss one
    and it tells you which and exits with code 1.

    ``--foreground`` means "live in this terminal window", where Enter starts and ends a
    conversation. Without it, Voi moves out and lives in the menu bar, which needs the
    Swift app. ``--detached`` is how the one that moves out is told that it did. It has
    no keyboard and says nothing on any screen.

    While a conversation is open, your voice goes to Google. Voi prints that before
    you start. No small print.

    A broken database also stops the show with code 1. Trouble with Claude does not: Voi
    says what is wrong and carries on as chat only.
    """
    from voi.runtime import instance, logs

    if instance.is_running(Path.home()):
        typer.echo("Voi is already running. See: voi status")
        raise typer.Exit(code=1)
    try:
        settings = config.load_settings(config.default_config_path(Path.home()))
        if settings.voice.model is None:
            typer.echo("No voice model is set. Add this to config.toml and try again:")
            typer.echo('[voice]\nmodel = "gemini-3.8-live"')
            raise typer.Exit(code=1)
        key = credentials.read_credential("GEMINI_API_KEY")
    except (config.ConfigError, credentials.CredentialError) as error:
        typer.echo(f"Cannot start: {error}")
        raise typer.Exit(code=1) from None

    # Gemini's library takes ages to get out of bed, so we only wake it when we
    # need it. ``voi version`` should not have to wait for Google.
    from voi.agents import steering
    from voi.audio import companion as audio_companion
    from voi.audio import wake as audio_wake
    from voi.browser import by_hand, chrome
    from voi.context import screen
    from voi.conversation import file_tools
    from voi.events import bus as event_bus
    from voi.execution import (
        bookings,
        documents,
        file_map,
        google_api,
        steps,
        suite,
    )
    from voi.ipc import companion, control, sockets
    from voi.memory import notices
    from voi.notifications import announcer
    from voi.notifications import voice as local_voice
    from voi.runtime import asking, commands, delegation, supervisor, switchboard
    from voi.runtime import foreground as runtime_foreground
    from voi.runtime import wake as runtime_wake
    from voi.security import google_account
    from voi.voice import gemini
    from voi.voice import session as voice_session

    try:
        phrase = audio_wake.WakePhrase(settings.audio.wake_word)
    except ValueError as error:
        typer.echo(f"Cannot start: {error}")
        raise typer.Exit(code=1) from None
    model = settings.voice.model
    limits = settings.agents.claude
    helper: delegation.Setup | None = None
    if settings.files.places is None:
        spots = delegation.check_places(_ask_about_places())
        # Read again, because a yes may just have switched Claude on.
        limits = config.load_settings(
            config.default_config_path(Path.home())
        ).agents.claude
    else:
        spots = delegation.check_places(settings.files.places)
    # With Claude off, its folder is nobody's business either.
    usual = delegation.check_places(
        [limits.folder] if limits.folder and limits.enabled else []
    )
    allowed = file_map.FileMap(tuple(dict.fromkeys(spots + usual)))
    if allowed.places:
        typer.echo(f"Voi may look in: {', '.join(allowed.places)}")
    if not foreground and not detached:
        control_commands.start_detached()
        return
    if limits.enabled:
        try:
            helper = delegation.prepare()
            typer.echo("Claude is on. Each job gets a copy of one folder only.")
        except (delegation.DelegationError, credentials.CredentialError) as error:
            typer.echo(f"Claude is unavailable: {error}")

    async def run() -> None:
        """Plug all the parts together, then do what you type until you quit.

        Database, Gemini, microphone, emergency button: everyone meets here. The
        database gets closed no matter how the party ends.
        """
        loop = asyncio.get_running_loop()
        for number in (signal.SIGTERM, signal.SIGHUP):
            loop.add_signal_handler(number, stop)
        location = database.default_database_path(Path.home())
        store = await state_store.StateStore.open(location)
        keeper: list[engine.PermissionEngine] = []
        book = ledger.Ledger(store, money_commands.monthly_limit)
        board = steps.StepBoard()
        asks = asking.ApprovalDesk(lambda: keeper[0], typer.echo)
        hands: by_hand.BrowserDesk | None = None
        if settings.browser.enabled and chrome.is_installed():
            hands = by_hand.BrowserDesk(
                chrome.profile_folder(Path.home()),
                may_open=lambda where: _may_open(asks, lambda: keeper[0], where),
            )
        desk, changed = change_commands.make_desk(lambda: keeper[0], allowed.places)
        # The app connects later; jobs look for it when they start.
        app_line: list[companion.Companion] = []

        def the_app() -> companion.Companion | None:
            """Return the Voi app while it is connected."""
            return app_line[0] if app_line and app_line[0].is_connected else None

        google_line: list[google_api.Google] = []

        def the_google() -> google_api.Google | None:
            """Your Google account once you have signed in, looked up at each job until
            then. The Keychain is read only here."""
            if not google_line:
                tokens = google_account.load()
                if tokens is not None:
                    google_line.append(google_api.Google(tokens))
            return google_line[0] if google_line else None

        # Changes you make reach running jobs here, never while STOP is on.
        wheel = steering.SteeringDesk(lambda: keeper[0].emergency_engaged())

        policies = delegation.make_policies(
            store,
            lambda: keeper[0],
            settings,
            helper,
            key,
            bool(allowed.places),
            location.parent / "reports",
            book,
            desk,
            changed,
            board,
            asks,
            hands,
            suite.chooser(project_commands.remembered),
            pages=the_app,
            screen=the_app,
            wheel=wheel,
            google=the_google,
        )
        permissions = engine.PermissionEngine(
            store, delegation.grant_template(allowed.places, policies)
        )
        keeper.append(permissions)
        try:
            async with contextlib.AsyncExitStack() as running:
                news = notices.Notices(store)
                tasks = await running.enter_async_context(
                    delegation.delegation(
                        store,
                        permissions,
                        settings,
                        policies,
                        allowed,
                        usual[0] if usual else None,
                        desk,
                        book,
                        hands,
                        project_commands.proposer(
                            asks, lambda: keeper[0], allowed.places, typer.echo
                        ),
                        news,
                        wheel,
                    )
                )
                bus = event_bus.EventBus(store.events_after)
                store.set_commit_listener(bus.notify)
                herald = announcer.Announcer(
                    store,
                    bus,
                    local_voice.LocalVoice(),
                    typer.echo,
                    permissions.emergency_engaged,
                    notices=news,
                    silent=settings.notifications.mode == "silent",
                    wakes=lambda text: phrase.command_in(text) is not None,
                    window_seconds=settings.notifications.consolidation_window_seconds,
                )
                calling = asyncio.create_task(herald.run())
                running.push_async_callback(_cancelled, calling)
                offered = runtime_foreground.TOOLS + tasks.declarations
                offered += (
                    runtime_foreground.SPENDING_TOOL,
                    runtime_foreground.NEWS_TOOL,
                )
                looking: file_tools.FileTools | None = None
                if allowed.places:
                    looking = file_tools.FileTools(
                        allowed,
                        permissions,
                        documents.Reader(supervisor.ProcessSupervisor(store)),
                    )
                    offered += file_tools.DECLARATIONS
                microphone: backend.AudioBackend = backend.SoundDeviceBackend(
                    settings.audio.input_device, settings.audio.output_device
                )
                stage: runtime_foreground.Foreground | None = None
                line: companion.Companion | None = None
                seeing: screen.ScreenTools | None = None
                booking: bookings.BookingTools | None = None
                waking = settings.audio.wake_enabled
                if runtime_wake.is_built() or waking:
                    try:
                        bundle = runtime_wake.find_app()
                        socket = runtime_wake.socket_path(Path.home())
                        line = companion.Companion(
                            socket,
                            phrase.words,
                            settings.audio.input_device,
                            lambda: stage.wake() if stage else None,
                            typer.echo,
                            lambda action, on: (
                                stage.menu(action, on) if stage else None
                            ),
                            desk.hear,
                            asks.hear,
                            settings.audio.wake_language,
                        )
                        async with contextlib.AsyncExitStack() as trying:
                            await trying.enter_async_context(line)
                            await runtime_wake.start_app(bundle, socket)
                            # It works, so the line stays open until the end. If it had
                            # not, it would be closed right here.
                            running.push_async_exit(trying.pop_all().__aexit__)
                        desk.window = asks.window = line
                        app_line.append(line)
                        offered += (
                            runtime_foreground.PANEL_TOOL,
                            runtime_foreground.VITALS_TOOL,
                            runtime_foreground.MAP_TOOL,
                            *screen.DECLARATIONS,
                        )
                        seeing = screen.ScreenTools(
                            line, allowed, permissions, typer.echo
                        )
                        booking = bookings.BookingTools(
                            line, asks, permissions, typer.echo, bookings.local_zone()
                        )
                        offered += bookings.DECLARATIONS
                        microphone = audio_companion.CompanionAudio(
                            line,
                            microphone,
                            # Without a terminal, only the app may have the microphone.
                            lambda: (
                                detached or (stage.wake_enabled if stage else waking)
                            ),
                        )
                        if waking:
                            typer.echo(
                                f'Say "{settings.audio.wake_word}" or press Enter.'
                            )
                    except (runtime_wake.WakeError, companion.CompanionError) as error:
                        if detached:
                            raise  # No keyboard and no app: nobody could talk to Voi.
                        line = desk.window = asks.window = None
                        typer.echo(
                            f"No pill, panel or wake phrase. Enter works: {error}"
                        )
                talker = gemini.GeminiProvider(
                    key,
                    model,
                    runtime_foreground.load_instruction(
                        workers=tasks.workers,
                        can_look=looking is not None,
                        can_see=seeing is not None,
                        can_book=booking is not None,
                    ),
                    offered,
                )
                running.push_async_callback(talker.close)
                stage = runtime_foreground.Foreground(
                    store,
                    talker,
                    microphone,
                    permissions,
                    typer.echo,
                    limits=voice_session.SessionLimits(
                        idle=settings.voice.inactivity_timeout_seconds
                    ),
                    tasks=tasks,
                    announcer=herald,
                    line=line,
                    wake_enabled=waking,
                    looking=looking,
                    seeing=seeing,
                    booking=booking,
                    desk=desk,
                    book=book,
                    voice_price=lambda used: _voice_cost(settings.models, used),
                    voice_model=model,
                    notices=news,
                    board=board,
                    save_wake=lambda on: settings_file.save_setting(
                        config.default_config_path(Path.home()),
                        "audio",
                        "wake_enabled",
                        on,
                    ),
                )
                announce, refresh = bus.notify, stage.note_commit

                def committed() -> None:
                    """Something was saved: tell the bus and the panel."""
                    announce()
                    refresh()

                store.set_commit_listener(committed)
                answers = switchboard.Switchboard(stage, tasks, stop)
                try:
                    await running.enter_async_context(
                        control.ControlServer(
                            control.socket_path(Path.home()), answers.handle
                        )
                    )
                except sockets.SocketError as error:
                    typer.echo(f"voi status and voi stop do not work now: {error}")
                await stage.run(
                    commands.until(over)
                    if detached
                    else runtime_foreground.typed_commands(keyboard.read)
                )
        finally:
            await store.close()

    typer.echo("While a conversation is open, your speech is sent to Google Gemini.")
    logs.start(Path.home(), settings.logging)
    keyboard = commands.Keyboard(sys.stdin)
    over = asyncio.Event()

    def stop() -> None:
        """End Voi in good order, whoever asked: the terminal, or macOS."""
        keyboard.close()
        over.set()

    try:
        with instance.only_one(Path.home()):
            asyncio.run(run())
    except (
        database.DatabaseError,
        instance.AlreadyRunningError,
        runtime_wake.WakeError,
        companion.CompanionError,
    ) as error:
        # The diary gets only the kind of problem: the message can name private paths.
        logging.getLogger(__name__).error("Voi did not start: %s", type(error).__name__)
        typer.echo(f"Cannot start: {error}")
        raise typer.Exit(code=1) from None
    except KeyboardInterrupt:
        typer.echo("Stopped.")
