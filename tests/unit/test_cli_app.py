"""Unit tests for :mod:`voi.cli.app`.

Commands run through Typer's test runner with faked diagnostics probes, so no
test reads the real Keychain or configuration.

:requirements: R14.3 (terminal administration), R13.4 (no secrets in output).
"""

import asyncio
import os
import tempfile
import threading
import time
from collections.abc import Callable
from importlib import metadata
from pathlib import Path
from typing import Any

import pytest
from pydantic import SecretStr
from store_builders import CORRELATION, make_task
from typer.testing import CliRunner

from voi import config
from voi.audio import backend, mic_check
from voi.cli import app as app_module
from voi.cli import diagnostics
from voi.ipc import control
from voi.memory import database, state_store
from voi.runtime import commands, delegation, instance, wake
from voi.security import credentials, engine

_CANARY = "sk-test-SECRET-1234567890"
"""A fake credential that must never appear in any output."""

_UseEnvironment = Callable[..., None]
"""Installs a faked environment for ``voi doctor``."""


@pytest.fixture(autouse=True)
def _no_real_app(monkeypatch: pytest.MonkeyPatch) -> None:
    """Never start the real Swift app from here, even if it happens to be built."""

    def missing() -> Path:
        """Pretend that it was never built."""
        raise wake.WakeError("not built")

    monkeypatch.setattr(wake, "find_app", missing)


@pytest.fixture
def use_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> _UseEnvironment:
    """Return a function that replaces the real probes used by ``voi doctor``."""

    def install(
        *,
        python_version: tuple[int, int, int] = (3, 12, 14),
        load: Callable[[Path], config.VoiSettings] = config.load_settings,
        keychain: int | None = 0,
    ) -> None:
        """Install an environment reading ``config.toml`` in ``tmp_path``."""
        env = diagnostics.DoctorEnvironment(
            python_version=python_version,
            macos_version=lambda: "15.1",
            config_path=tmp_path / "config.toml",
            load_settings=load,
            config_exists=Path.exists,
            which=lambda _name: None,
            keychain_lookup=lambda _name: keychain,
        )
        monkeypatch.setattr(diagnostics, "default_environment", lambda: env)

    return install


def test_version_prints_installed_version() -> None:
    """``voi version`` reports the package metadata version."""
    result = CliRunner().invoke(app_module.app, ["version"])

    assert result.exit_code == 0
    assert result.output == f"voi {metadata.version('voi')}\n"


@pytest.mark.parametrize("keychain", [0, 44, None], ids=["present", "missing", "n/a"])
def test_doctor_exits_zero_without_failures(
    use_environment: _UseEnvironment, keychain: int | None
) -> None:
    """Warnings and unchecked items are reported but do not fail the command."""
    use_environment(keychain=keychain)

    result = CliRunner().invoke(app_module.app, ["doctor"])

    assert result.exit_code == 0
    assert "0 fail" in result.output


def test_doctor_exits_one_on_failure(use_environment: _UseEnvironment) -> None:
    """A failed check gives exit code 1, and the full report is still printed."""
    use_environment(python_version=(3, 9, 6))

    result = CliRunner().invoke(app_module.app, ["doctor"])

    assert result.exit_code == 1
    assert "Python 3.9.6 found" in result.output
    assert "1 fail" in result.output


def test_doctor_reports_invalid_file_without_its_secret(
    use_environment: _UseEnvironment, tmp_path: Path
) -> None:
    """A real invalid file fails the command without echoing its content."""
    (tmp_path / "config.toml").write_text(f'[voice]\napi_key = "{_CANARY}"\n')
    use_environment()

    result = CliRunner().invoke(app_module.app, ["doctor"])

    assert result.exit_code == 1
    assert "voice: unknown key not allowed" in result.output
    assert _CANARY not in result.output


def test_unexpected_error_is_not_hidden(use_environment: _UseEnvironment) -> None:
    """An unexpected loader error surfaces instead of looking like a clean report."""

    def load(_path: Path) -> config.VoiSettings:
        """Raise an error that is not a ``ConfigError``."""
        raise RuntimeError("unexpected")

    use_environment(load=load)

    result = CliRunner().invoke(app_module.app, ["doctor"])

    assert isinstance(result.exception, RuntimeError)
    assert "pass," not in result.output


def test_tracebacks_never_show_local_variables() -> None:
    """Locals can hold raw configuration content, so they stay hidden (R13.4)."""
    assert app_module.app.pretty_exceptions_show_locals is False


def test_help_lists_only_implemented_commands() -> None:
    """Help shows both commands and stops before the developer docstring fields."""
    runner = CliRunner()

    top = runner.invoke(app_module.app, ["--help"])
    doctor = runner.invoke(app_module.app, ["doctor", "--help"])

    assert "doctor" in top.output
    assert "version" in top.output
    assert "emergency-stop" in top.output
    assert "cancel-all" in top.output
    assert "approve" not in top.output
    assert ":raises" not in doctor.output


def test_unknown_command_is_a_usage_error() -> None:
    """An unimplemented command exits 2 instead of appearing to work."""
    assert CliRunner().invoke(app_module.app, ["approve"]).exit_code == 2


def _latch_is_engaged() -> bool:
    """Read the stored latch under the test's home folder."""

    async def read() -> bool:
        """Open the database and ask the engine."""
        store = await state_store.StateStore.open(
            database.default_database_path(Path.home())
        )
        try:
            return await engine.PermissionEngine(store).emergency_engaged()
        finally:
            await store.close()

    return asyncio.run(read())


def _queue_one() -> None:
    """Put one task in the queue, as an earlier Voi would have left it."""

    async def run() -> None:
        """Open the database and add it."""
        store = await state_store.StateStore.open(
            database.default_database_path(Path.home())
        )
        try:
            async with store.transaction("test", CORRELATION) as tx:
                await tx.add_task(make_task())
        finally:
            await store.close()

    asyncio.run(run())


def _waiting() -> int:
    """Count the unfinished tasks."""

    async def run() -> int:
        """Open the database and look."""
        store = await state_store.StateStore.open(
            database.default_database_path(Path.home())
        )
        try:
            return len(await store.list_unfinished())
        finally:
            await store.close()

    return asyncio.run(run())


def test_emergency_stop_and_reset() -> None:
    """The latch works with no running Voi, and only a confirmed reset clears it.

    Work that waited in the queue is cancelled, so a reset does not start it.
    """
    runner = CliRunner()
    _queue_one()

    stopped = runner.invoke(app_module.app, ["emergency-stop"])
    assert (stopped.exit_code, _latch_is_engaged()) == (0, True)
    assert _waiting() == 0
    declined = runner.invoke(app_module.app, ["emergency-reset"], input="n\n")
    assert (declined.exit_code, _latch_is_engaged()) == (1, True)
    accepted = runner.invoke(app_module.app, ["emergency-reset"], input="y\n")
    assert (accepted.exit_code, _latch_is_engaged()) == (0, False)


def test_a_running_voi_answers_the_terminal_and_ends(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The whole way: start, ask through the side door, stop, and everything is gone."""
    with tempfile.TemporaryDirectory(dir="/tmp") as home:
        monkeypatch.setenv("HOME", os.path.realpath(home))
        _configure('[voice]\nmodel = "m"\n')
        monkeypatch.setattr(credentials, "read_credential", _key)

        def wait(keyboard: commands.Keyboard) -> str:
            """Never press a key."""
            keyboard._over.wait(20)
            return ""

        monkeypatch.setattr(commands.Keyboard, "read", wait)
        door = control.socket_path(Path.home())
        answers: list[dict[str, Any] | None] = []

        def visit() -> None:
            """Be another terminal window."""
            for _ in range(200):
                if (answer := asyncio.run(control.ask(door, "status"))) is not None:
                    answers.append(answer)
                    break
                time.sleep(0.05)
            answers.append(asyncio.run(control.ask(door, "stop")))

        visitor = threading.Thread(target=visit)
        visitor.start()
        result = CliRunner().invoke(app_module.app, ["start", "--foreground"])
        visitor.join(20)
        assert result.exit_code == 0, result.output
        assert answers[0] is not None
        assert answers[0]["talking"] is False
        assert answers[1] == {"ok": True}
        assert not door.exists()
        assert not instance.is_running(Path.home())


def test_only_one_voi_starts() -> None:
    """The second one says so and leaves the first one alone."""
    with instance.only_one(Path.home()):
        result = CliRunner().invoke(app_module.app, ["start", "--foreground"])
    assert result.exit_code == 1
    assert "already running" in result.output


def _configure(content: str) -> None:
    """Write a configuration file in the test's home folder."""
    path = config.default_config_path(Path.home())
    path.parent.mkdir(parents=True)
    if "[files]" not in content and "[voice]" in content:
        content += "\n[files]\nplaces = []\n"  # Already asked: nowhere.
    path.write_text(content)


def _key(_name: str) -> SecretStr:
    """Return a fake key instead of reading the Keychain."""
    return SecretStr(_CANARY)


def _no_key(_name: str) -> SecretStr:
    """Behave as if the Keychain had no key."""
    raise credentials.CredentialError(
        "GEMINI_API_KEY is not in the Keychain; run: voi doctor"
    )


@pytest.mark.parametrize(
    ("settings_text", "key", "expected"),
    [
        ("", _key, "No voice model is set"),
        ("[voice]\nmodel = 5\n", _key, "Cannot start"),
        ('[voice]\nmodel = "m"\n', _no_key, "not in the Keychain"),
    ],
    ids=["no-model", "bad-config", "no-key"],
)
def test_start_explains_what_is_missing(
    monkeypatch: pytest.MonkeyPatch,
    settings_text: str,
    key: Callable[[str], SecretStr],
    expected: str,
) -> None:
    """Each missing part stops the start with a reason."""
    _configure(settings_text)
    monkeypatch.setattr(credentials, "read_credential", key)

    result = CliRunner().invoke(app_module.app, ["start", "--foreground"])

    assert result.exit_code == 1
    assert expected in result.output


def test_start_runs_until_quit(monkeypatch: pytest.MonkeyPatch) -> None:
    """With everything in place it waits for commands and shows no key."""
    _configure('[voice]\nmodel = "m"\n')
    monkeypatch.setattr(credentials, "read_credential", _key)

    result = CliRunner().invoke(
        app_module.app, ["start", "--foreground"], input="m\nq\n"
    )

    assert result.exit_code == 0
    assert "sent to Google Gemini" in result.output
    assert "already closed" in result.output
    assert _CANARY not in result.output


def test_start_refuses_a_broken_database(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without a usable store, Voi does not start (fail closed)."""
    _configure('[voice]\nmodel = "m"\n')
    database.default_database_path(Path.home()).write_bytes(b"not a database" * 100)
    monkeypatch.setattr(credentials, "read_credential", _key)

    result = CliRunner().invoke(app_module.app, ["start", "--foreground"], input="q\n")

    assert result.exit_code == 1
    assert "cannot open database" in result.output


def test_mic_check_compares_microphones(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every microphone gets a verdict, and the loudest is recommended."""
    peaks: dict[str, int | None] = {"Headset": 0, "Desk": 9000, "Gone": None}
    monkeypatch.setattr(
        backend,
        "list_microphones",
        lambda: tuple((name, name == "Headset") for name in peaks),
    )
    monkeypatch.setattr(
        mic_check,
        "measure",
        lambda name, _audio: mic_check.MicrophoneLevel(name, peaks[name]),
    )

    result = CliRunner().invoke(app_module.app, ["mic-check"])

    assert result.exit_code == 0
    assert "Headset (system default)" in result.output
    assert "Loudest: Desk. To use it, run: voi choose-mic" in result.output
    peaks["Desk"] = 0
    silent = CliRunner().invoke(app_module.app, ["mic-check"])
    assert silent.exit_code == 1
    assert "Privacy & Security" in silent.output


@pytest.fixture
def two_microphones(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Offer a deaf and a working microphone, and return what was listened to."""
    tried: list[str] = []

    def listen(name: str, _audio: object) -> mic_check.MicrophoneLevel:
        """Hear speech only on the desk microphone."""
        tried.append(name)
        return mic_check.MicrophoneLevel(name, 9000 if name == "Desk" else 0)

    monkeypatch.setattr(
        backend, "list_microphones", lambda: (("Headset", True), ("Desk", False))
    )
    monkeypatch.setattr(mic_check, "measure", listen)
    return tried


def test_choose_mic_saves_and_tries_the_choice(two_microphones: list[str]) -> None:
    """Out-of-range and non-numeric answers are asked again, and 0 goes back."""
    _configure('[voice]\nmodel = "m"\n')
    path = config.default_config_path(Path.home())

    desk = CliRunner().invoke(app_module.app, ["choose-mic"], input="9\n-1\nx\n2\n")
    assert desk.exit_code == 0
    assert "hears you" in desk.output
    assert config.load_settings(path).audio.input_device == "Desk"
    assert config.load_settings(path).voice.model == "m"

    again = CliRunner().invoke(app_module.app, ["choose-mic"], input="0\n")
    assert "2. Desk  <- now" in again.output
    assert config.load_settings(path).audio.input_device == "default"
    assert two_microphones == ["Desk", "default"]


def test_choose_mic_reports_a_deaf_choice(two_microphones: list[str]) -> None:
    """A saved microphone that hears nothing is not called ready."""
    result = CliRunner().invoke(app_module.app, ["choose-mic"], input="1\n")

    assert result.exit_code == 1
    assert "Saved." in result.output
    assert "Privacy & Security" in result.output
    assert "Ready" not in result.output
    assert two_microphones == ["Headset"]


def test_choose_mic_changes_nothing_without_a_valid_choice(
    two_microphones: list[str],
) -> None:
    """Leaving the prompt or a broken file saves nothing and opens nothing."""
    path = config.default_config_path(Path.home())
    left = CliRunner().invoke(app_module.app, ["choose-mic"], input="")
    assert (left.exit_code, path.exists()) == (1, False)

    _configure(f"[audio\n{_CANARY}")
    broken = CliRunner().invoke(app_module.app, ["choose-mic"], input="2\n")
    assert broken.exit_code == 1
    assert "Nothing was changed" in broken.output
    assert _CANARY not in broken.output
    assert path.read_text() == f"[audio\n{_CANARY}"
    assert two_microphones == []


def test_claude_on_and_off(monkeypatch: pytest.MonkeyPatch) -> None:
    """Switching on needs a fit folder and a yes. Switching off needs nothing."""
    monkeypatch.setattr(delegation, "find_claude", lambda: "/claude")
    project = Path.home() / "project"
    project.mkdir()
    path = config.default_config_path(Path.home())
    run = CliRunner().invoke

    assert run(app_module.app, ["claude-on", str(Path.home())]).exit_code == 1
    assert run(app_module.app, ["claude-on", str(project)], input="n\n").exit_code == 1
    assert not path.exists()

    on = run(app_module.app, ["claude-on", str(project)], input="y\n")
    assert on.exit_code == 0
    assert "sent to" in on.output
    saved = config.load_settings(path).agents.claude
    assert (saved.enabled, saved.folder) == (True, str(project.resolve()))

    assert run(app_module.app, ["claude-off"]).exit_code == 0
    assert config.load_settings(path).agents.claude.enabled is False

    path.write_text("[broken")
    for command in (["claude-on", str(project)], ["claude-off"]):
        failed = run(app_module.app, command, input="y\n")
        assert failed.exit_code == 1
        assert path.read_text() == "[broken"


@pytest.mark.parametrize("ready", [True, False])
def test_start_with_claude(monkeypatch: pytest.MonkeyPatch, ready: bool) -> None:
    """Claude joins if everything is in place. Otherwise Voi says so and still chats."""
    project = Path.home() / "Projects"
    project.mkdir()
    _configure(
        '[voice]\nmodel = "m"\n\n[agents.claude]\nenabled = true\n\n'
        '[files]\nplaces = ["~/Projects", "~/gone"]\n'
    )
    monkeypatch.setattr(credentials, "read_credential", _key)

    def missing() -> delegation.Setup:
        """Pretend that Claude Code is not installed."""
        raise delegation.DelegationError("Claude Code is not installed")

    monkeypatch.setattr(delegation, "prepare", missing)
    if ready:
        setup = delegation.Setup("/claude", SecretStr(_CANARY))
        monkeypatch.setattr(delegation, "prepare", lambda: setup)

    result = CliRunner().invoke(app_module.app, ["start", "--foreground"], input="q\n")

    assert result.exit_code == 0
    assert f"may look in: {project.resolve()}\n" in result.output
    assert ("one folder only" in result.output) is ready
    assert ("Claude is unavailable" in result.output) is not ready
    assert _CANARY not in result.output


def test_wake_on_and_off(monkeypatch: pytest.MonkeyPatch) -> None:
    """Switching on needs the app and a yes, and says that the microphone stays open."""
    path = config.default_config_path(Path.home())
    run = CliRunner().invoke

    def missing() -> Path:
        """Pretend that the app was never built."""
        raise wake.WakeError("the app is not built")

    monkeypatch.setattr(wake, "find_app", missing)
    assert "not built" in run(app_module.app, ["wake-on"]).output
    monkeypatch.setattr(wake, "find_app", lambda: Path("/Voi.app"))
    assert run(app_module.app, ["wake-on"], input="n\n").exit_code == 1
    assert not path.exists()
    on = run(app_module.app, ["wake-on"], input="y\n")
    assert "stays open" in on.output
    assert config.load_settings(path).audio.wake_enabled is True
    assert run(app_module.app, ["wake-off"]).exit_code == 0
    assert config.load_settings(path).audio.wake_enabled is False
    path.write_text("[broken")
    assert run(app_module.app, ["wake-off"]).exit_code == 1


@pytest.mark.parametrize("works", [True, False])
@pytest.mark.parametrize("waking", [True, False])
def test_start_with_the_app(
    monkeypatch: pytest.MonkeyPatch, works: bool, waking: bool
) -> None:
    """It starts even without wake listening. If it cannot, Enter still works."""
    switch = str(waking).lower()
    _configure(f'[voice]\nmodel = "m"\n\n[audio]\nwake_enabled = {switch}\n')
    monkeypatch.setattr(credentials, "read_credential", _key)
    monkeypatch.setattr(wake, "find_app", lambda: Path("/Voi.app"))

    async def start_app(_app: Path, _socket: Path) -> None:
        """Start nothing."""
        if not works:
            raise wake.WakeError("the app could not be started")

    monkeypatch.setattr(wake, "start_app", start_app)
    with tempfile.TemporaryDirectory(dir="/tmp") as folder:
        socket = Path(folder) / "voi.sock"
        monkeypatch.setattr(wake, "socket_path", lambda _home: socket)
        result = CliRunner().invoke(
            app_module.app, ["start", "--foreground"], input="q\n"
        )
    assert result.exit_code == 0
    assert ('Say "Hey Voi"' in result.output) is (works and waking)
    assert ("Enter works" in result.output) is not works


def test_start_refuses_an_empty_wake_phrase(monkeypatch: pytest.MonkeyPatch) -> None:
    """A phrase without words would match everything."""
    _configure('[voice]\nmodel = "m"\n\n[audio]\nwake_word = "..."\n')
    monkeypatch.setattr(credentials, "read_credential", _key)
    result = CliRunner().invoke(app_module.app, ["start", "--foreground"])
    assert result.exit_code == 1
    assert "no words" in result.output


@pytest.mark.parametrize(
    ("answer", "places", "claude"),
    [
        ("\n", ("~/Projects", "~/Desktop"), True),
        ("n\n", (), False),
        ("~/Projects, ~/gone, ~\n", ("HOME/Projects",), True),
    ],
)
def test_first_start_asks_once(
    monkeypatch: pytest.MonkeyPatch,
    answer: str,
    places: tuple[str, ...],
    claude: bool,
) -> None:
    """Yes, no or other folders. The answer is kept, and Claude joins at once."""
    for name in ("Projects", "Desktop"):
        (Path.home() / name).mkdir()
    path = config.default_config_path(Path.home())
    path.parent.mkdir(parents=True)
    path.write_text('[voice]\nmodel = "m"\n')
    monkeypatch.setattr(credentials, "read_credential", _key)
    setup = delegation.Setup("/claude", SecretStr(_CANARY))
    monkeypatch.setattr(delegation, "prepare", lambda: setup)
    run = CliRunner().invoke

    first = run(app_module.app, ["start", "--foreground"], input=f"{answer}q\n")
    assert first.exit_code == 0
    saved = config.load_settings(path)
    home = os.path.realpath(Path.home())
    expected = tuple(place.replace("HOME", home) for place in places)
    assert (saved.files.places, saved.agents.claude.enabled) == (expected, claude)
    assert ("Claude is on" in first.output) is claude
    again = run(app_module.app, ["start", "--foreground"], input="q\n")
    assert "May Voi look" not in again.output


def test_a_mistyped_folder_is_not_an_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    """It must not be saved as "nowhere", and the first yes still counts later."""
    (Path.home() / "Projects").mkdir()
    path = config.default_config_path(Path.home())
    run = CliRunner().invoke
    assert (
        "nothing was saved" in run(app_module.app, ["places"], input="~/Pro\n").output
    )
    assert not path.exists()
    monkeypatch.chdir(Path.home())
    assert run(app_module.app, ["places"], input="Projects\n").exit_code == 0
    saved = config.load_settings(path)
    assert saved.files.places == (os.path.realpath(Path.home() / "Projects"),)
    assert saved.agents.claude.enabled


def test_changing_places_keeps_claude_off() -> None:
    """Somebody who switched Claude off does not get it back by the side door."""
    (Path.home() / "Projects").mkdir()
    _configure("[files]\nplaces = []\n\n[agents.claude]\nenabled = false\n")
    assert CliRunner().invoke(app_module.app, ["places"], input="y\n").exit_code == 0
    saved = config.load_settings(config.default_config_path(Path.home()))
    assert (saved.files.places, saved.agents.claude.enabled) == (("~/Projects",), False)


def test_nobody_to_ask_means_nowhere() -> None:
    """No answer, or one that cannot be saved, allows nothing."""
    path = config.default_config_path(Path.home())
    assert CliRunner().invoke(app_module.app, ["places"], input="").exit_code == 0
    assert not path.exists()
    path.parent.mkdir(parents=True)
    path.write_text("[broken")
    failed = CliRunner().invoke(app_module.app, ["places"], input="y\n")
    assert "not saved" in failed.output


def test_emergency_stop_reports_failure() -> None:
    """If the latch cannot be stored, the command must not claim success."""
    path = database.default_database_path(Path.home())
    path.parent.mkdir(parents=True)
    path.write_bytes(b"not a database" * 100)

    result = CliRunner().invoke(app_module.app, ["emergency-stop"])

    assert result.exit_code == 1
    assert "FAILED" in result.output
    assert "is active" not in result.output


class _Desk:
    """An approval desk that answers as told."""

    def __init__(self, yes: bool) -> None:
        """Remember the answer."""
        self.yes = yes
        self.asked: list[str] = []

    async def ask_arrangement(self, title: str, detail: str, allowed: Any) -> bool:
        """Note the question and answer it; the engine has the last word."""
        self.asked.append(detail)
        return self.yes and await allowed()


class _Latch:
    """A permission engine reduced to its emergency stop."""

    def __init__(self, on: bool) -> None:
        """Set the stop."""
        self.on = on

    async def emergency_engaged(self) -> bool:
        """Say whether STOP is on."""
        return self.on


@pytest.mark.asyncio
async def test_the_browser_window_needs_a_click_and_no_stop() -> None:
    """The window opens only on a yes, never while STOP is on, and names the place."""
    for yes, on, expected, asked in (
        (True, False, True, 1),
        (False, False, False, 1),
        (True, True, False, 0),
    ):
        desk = _Desk(yes)
        latch: Any = _Latch(on)
        given: Any = desk
        engine_now: Any = lambda latch=latch: latch  # noqa: E731
        opened = await app_module._may_open(given, engine_now, "https://a.example/")
        assert opened is expected
        assert len(desk.asked) == asked
        assert all("https://a.example/" in text for text in desk.asked)


def test_google_sign_in_needs_your_own_key(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Without a key in the usual place, Voi points to the setup guide."""
    monkeypatch.setenv("HOME", str(tmp_path))
    result = CliRunner().invoke(app_module.app, ["google-sign-in"])
    assert result.exit_code == 1
    assert "google_credentials.json" in result.output
    assert "GOOGLE-SETUP.md" in result.output


def test_google_sign_in_reads_the_usual_place(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The key is found at ~/.config/voi, and its secret is never printed."""
    from voi.security import google_account

    folder = tmp_path / ".config" / "voi"
    folder.mkdir(parents=True)
    (folder / "google_credentials.json").write_text(
        '{"installed": {"client_id": "9-z.apps.googleusercontent.com",'
        f' "client_secret": "{_CANARY}"}}}}'
    )
    monkeypatch.setenv("HOME", str(tmp_path))
    saved: dict[str, str] = {}

    async def signed(*_args: Any, **_kwargs: Any) -> SecretStr:
        """Google says yes without a browser."""
        return SecretStr("1//refresh")

    monkeypatch.setattr(google_account, "sign_in", signed)
    monkeypatch.setattr(
        credentials,
        "save_credential",
        lambda name, value, *_rest: saved.__setitem__(name, value.get_secret_value()),
    )
    result = CliRunner().invoke(app_module.app, ["google-sign-in"])
    assert result.exit_code == 0, result.output
    assert saved["GOOGLE_REFRESH_TOKEN"] == "1//refresh"  # noqa: S105 (a fake)
    assert _CANARY in saved["GOOGLE_OAUTH_CLIENT"]
    assert _CANARY not in result.output
