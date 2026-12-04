"""Unit tests for :mod:`voi.cli.diagnostics`.

Every system probe is faked, so no test reads the real Keychain, ``PATH`` or
``~/Library``. The Keychain lookup is security-critical (R13.4), so its exact
command, environment and stream handling are pinned; the other checks get
focused tests of Voi's own behaviour.

:requirements: R14.3 (diagnostics), R13.4 (no secret values in output), R13.2
    (unverified executable capabilities are not reported as ready).
"""

import os
import platform
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError

from voi.cli.diagnostics import (
    CheckResult,
    CheckStatus,
    DoctorEnvironment,
    check_claude_cli,
    check_claude_enabled,
    check_config,
    check_credential,
    check_macos,
    check_python,
    check_voice_model,
    default_environment,
    format_report,
    has_failures,
    run_diagnostics,
    run_keychain_lookup,
)
from voi.config import ConfigError, VoiSettings, default_config_path, load_settings
from voi.security import credentials

_CANARY = "sk-test-SECRET-1234567890"
"""A fake credential that must never appear in any output."""

_PATH = Path("/nonexistent/voi/config.toml")
"""A path used only as a value; no test touches it on disk."""

_LINE_BREAKS = ["\n", "\r", "\r\n", "\v", "\f", "\x85", "\u2028", "\u2029"]
"""Characters :meth:`str.splitlines` splits on."""


def _settings(**sections: object) -> VoiSettings:
    """Return validated settings with the given sections overridden."""
    return VoiSettings.model_validate(sections)


def _result(
    status: CheckStatus, name: str = "check", detail: str = "detail", *extra: str
) -> CheckResult:
    """Return a check result with short defaults."""
    return CheckResult(name=name, status=status, detail=detail, details=extra)


def _environment() -> DoctorEnvironment:
    """Return an environment in which every check except ``agents.claude`` passes."""
    return DoctorEnvironment(
        python_version=(3, 12, 14),
        macos_version=lambda: "15.1",
        config_path=_PATH,
        load_settings=lambda _path: _settings(voice={"model": "example-model"}),
        config_exists=lambda _path: True,
        which=lambda name: f"/opt/bin/{name}",
        keychain_lookup=lambda _name: 0,
    )


class _Runner:
    """A fake ``subprocess.run`` that records calls and returns or raises.

    :ivar calls: One ``(argv, keyword arguments)`` pair per call.
    """

    def __init__(self, outcome: int | Exception = 0) -> None:
        """Store the exit code to return or the exception to raise."""
        self.outcome = outcome
        self.calls: list[tuple[list[str], dict[str, Any]]] = []

    def __call__(
        self, argv: list[str], **kwargs: Any
    ) -> subprocess.CompletedProcess[Any]:
        """Record the call, then return or raise the configured outcome."""
        self.calls.append((argv, kwargs))
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return subprocess.CompletedProcess(argv, self.outcome)


# ---------------------------------------------------------------------------
# CheckResult
# ---------------------------------------------------------------------------


def test_check_result_rejects_empty_name() -> None:
    """A result without a name cannot be reported."""
    with pytest.raises(ValidationError, match="must not be empty"):
        _result(CheckStatus.PASS, name="")


@pytest.mark.parametrize("line_break", _LINE_BREAKS, ids=ascii)
@pytest.mark.parametrize("field", ["name", "detail", "details"])
def test_check_result_rejects_line_breaks(field: str, line_break: str) -> None:
    """No field may break the one-line-per-entry report, wherever the break is."""
    for text in (f"a{line_break}b", f"a{line_break}", line_break):
        data: dict[str, Any] = {
            "name": "n",
            "status": CheckStatus.PASS,
            "detail": "d",
            field: ("fine", text) if field == "details" else text,
        }
        with pytest.raises(ValidationError, match="single line"):
            CheckResult(**data)


def test_check_result_is_frozen() -> None:
    """A result cannot be changed after the check has reported it."""
    result = _result(CheckStatus.FAIL)
    field = "status"

    with pytest.raises(ValidationError):
        setattr(result, field, CheckStatus.PASS)


# ---------------------------------------------------------------------------
# Python and macOS
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("version", "status"),
    [
        ((3, 12, 0), CheckStatus.PASS),
        ((3, 12, 14), CheckStatus.PASS),
        ((3, 11, 9), CheckStatus.FAIL),
        ((3, 13, 0), CheckStatus.FAIL),
        ((4, 12, 0), CheckStatus.FAIL),
    ],
)
def test_check_python(version: tuple[int, int, int], status: CheckStatus) -> None:
    """Only Python 3.12.x passes, and the detail names the version found."""
    result = check_python(version)

    assert result.status is status
    assert ".".join(map(str, version)) in result.detail


@pytest.mark.parametrize(
    ("version", "status"),
    [
        ("14", CheckStatus.PASS),
        ("14.0", CheckStatus.PASS),
        ("26.6.0", CheckStatus.PASS),
        ("13.7.9", CheckStatus.FAIL),
        ("10.15", CheckStatus.FAIL),
        ("", CheckStatus.FAIL),
        ("14.", CheckStatus.WARN),
        ("14.0.0.0", CheckStatus.WARN),
        ("-14", CheckStatus.WARN),
        (" 14", CheckStatus.WARN),
        ("14\n", CheckStatus.WARN),
        ("١٤", CheckStatus.WARN),
        ("9" * 5000, CheckStatus.WARN),
    ],
    ids=lambda value: ascii(value)[:20],
)
def test_check_macos(version: str, status: CheckStatus) -> None:
    """14 and later pass; older or absent fails; anything malformed warns."""
    assert check_macos(version).status is status


@given(version=st.text())
def test_check_macos_never_raises(version: str) -> None:
    """Any version string gives a result instead of an exception."""
    assert check_macos(version).name == "macos"


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("exists", "expected"),
    [(True, f"loaded {_PATH}"), (False, f"no file at {_PATH}; defaults in use")],
)
def test_check_config_passes_and_returns_settings(exists: bool, expected: str) -> None:
    """A valid or missing file passes, and the report says which it was."""
    settings = VoiSettings()

    result, loaded = check_config(_PATH, lambda _path: settings, lambda _path: exists)

    assert (result.status, result.detail) == (CheckStatus.PASS, expected)
    assert loaded is settings


def test_check_config_reports_every_problem() -> None:
    """An invalid file fails, lists each sanitized problem and gives no settings."""

    def load(path: Path) -> VoiSettings:
        """Raise a two-problem configuration error."""
        raise ConfigError(path, ["voice: bad", "logging.level: bad"])

    result, loaded = check_config(_PATH, load, lambda _path: True)

    assert result.status is CheckStatus.FAIL
    assert result.details == ("voice: bad", "logging.level: bad")
    assert loaded is None


def test_check_config_does_not_summarise_unexpected_errors() -> None:
    """Only ``ConfigError`` text is known to be safe, so other errors propagate."""

    def load(_path: Path) -> VoiSettings:
        """Raise an error that is not sanitized."""
        raise RuntimeError("unexpected")

    with pytest.raises(RuntimeError, match="unexpected"):
        check_config(_PATH, load, lambda _path: True)


def test_check_config_escapes_control_characters_in_path() -> None:
    """A path with a line break or escape sequence cannot forge report lines."""
    path = Path("/tmp/x\nPASS  fake\x1b[2J/config.toml")  # noqa: S108 (never opened)

    result, _ = check_config(path, lambda _path: VoiSettings(), lambda _path: True)

    assert "\n" not in result.detail
    assert "\x1b" not in result.detail


@pytest.mark.parametrize(
    "content",
    [
        f'[voice]\napi_key = "{_CANARY}"\n',
        f"[voice]\n{_CANARY} = 1\n",
        f'[logging]\nlevel = "{_CANARY}"\n',
        f"[{_CANARY}]\n[{_CANARY}]\n",
    ],
    ids=["value", "key-name", "literal", "duplicate-table"],
)
def test_report_never_contains_a_secret_from_an_invalid_file(
    tmp_path: Path, content: str
) -> None:
    """With the real loader, a secret pasted into a bad file stays out of the report."""
    path = tmp_path / "config.toml"
    path.write_text(content, encoding="utf-8")
    env = replace(_environment(), config_path=path, load_settings=load_settings)

    results = run_diagnostics(env)

    assert has_failures(results)
    assert _CANARY not in format_report(results)


# ---------------------------------------------------------------------------
# Voice model, Claude setting and Claude CLI
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("check", [check_voice_model, check_claude_enabled])
def test_settings_checks_are_not_checked_without_settings(
    check: Callable[[VoiSettings | None], CheckResult],
) -> None:
    """An invalid configuration gives ``NOT_CHECKED``, not a guess from defaults."""
    assert check(None).status is CheckStatus.NOT_CHECKED


def test_check_voice_model() -> None:
    """An unset model warns; a set model passes and is named, escaped if needed."""
    unset = check_voice_model(VoiSettings())
    named = check_voice_model(_settings(voice={"model": "example-model"}))
    hostile = check_voice_model(_settings(voice={"model": "a\nb\x1b[2J"}))

    assert unset.status is CheckStatus.WARN
    assert (named.status, named.detail) == (
        CheckStatus.PASS,
        "voice.model = example-model",
    )
    assert "\x1b" not in hostile.detail


@pytest.mark.parametrize("enabled", [False, True])
def test_check_claude_enabled_never_passes(enabled: bool) -> None:
    """Doctor cannot verify containment, so even an enabled agent only warns (R13.2)."""
    result = check_claude_enabled(_settings(agents={"claude": {"enabled": enabled}}))

    assert result.status is CheckStatus.WARN


def test_check_claude_cli() -> None:
    """The CLI is looked up by name; a missing one is a warning, not a failure."""
    asked: list[str] = []

    def which(name: str) -> str | None:
        """Record the name and report it found."""
        asked.append(name)
        return "/opt/bin/claude"

    found = check_claude_cli(which)
    missing = check_claude_cli(lambda _name: None)

    assert asked == ["claude"]
    assert found.status is CheckStatus.PASS
    assert "/opt/bin/claude" in found.detail
    assert missing.status is CheckStatus.WARN


# ---------------------------------------------------------------------------
# Keychain lookup (security-critical, R13.4)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", credentials.CREDENTIAL_NAMES)
def test_keychain_lookup_runs_exactly_the_presence_command(
    name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The command never asks for the secret, captures output or inherits env.

    The exact ``argv`` proves that ``-w`` and ``-g``, which print the
    password, are absent.
    """
    monkeypatch.setenv(name, _CANARY)
    runner = _Runner()

    assert run_keychain_lookup(name, runner=runner) == 0

    assert runner.calls == [
        (
            [
                "/usr/bin/security",
                "find-generic-password",
                "-s",
                credentials.KEYCHAIN_SERVICE,
                "-a",
                name,
            ],
            {
                "shell": False,
                "stdin": subprocess.DEVNULL,
                "stdout": subprocess.DEVNULL,
                "stderr": subprocess.DEVNULL,
                "env": {"PATH": "/usr/bin:/bin"},
                "timeout": 5.0,
                "check": False,
                "close_fds": True,
            },
        )
    ]


@pytest.mark.parametrize(
    "name",
    [
        "",
        "gemini_api_key",
        "GEMINI_API_KEY ",
        "GEMINI_API_KEY\n",
        "-w",
        "GEMINI_API_KEY; rm -rf /",
        _CANARY,
    ],
    ids=ascii,
)
def test_keychain_lookup_rejects_unlisted_names(name: str) -> None:
    """Only allow-listed names reach a process, and the error does not echo input."""
    runner = _Runner()

    with pytest.raises(ValueError, match=r"^unknown credential name$"):
        run_keychain_lookup(name, runner=runner)

    assert runner.calls == []


@pytest.mark.parametrize("code", [0, 44, 1, 51, -9])
def test_keychain_lookup_returns_exit_code(code: int) -> None:
    """The exit code is passed through, including death by signal."""
    assert (
        run_keychain_lookup(credentials.CREDENTIAL_NAMES[0], runner=_Runner(code))
        == code
    )


@pytest.mark.parametrize(
    "error",
    [
        subprocess.TimeoutExpired("security", 5.0),
        FileNotFoundError("security"),
        PermissionError("security"),
    ],
    ids=["timeout", "missing-binary", "not-executable"],
)
def test_keychain_lookup_returns_none_when_it_cannot_complete(error: Exception) -> None:
    """A timeout or an unstartable binary means "unknown", never "present"."""
    assert (
        run_keychain_lookup(credentials.CREDENTIAL_NAMES[0], runner=_Runner(error))
        is None
    )


@pytest.mark.parametrize(
    ("code", "status"),
    [
        (0, CheckStatus.PASS),
        (44, CheckStatus.WARN),
        (None, CheckStatus.NOT_CHECKED),
        (1, CheckStatus.NOT_CHECKED),
        (51, CheckStatus.NOT_CHECKED),
        (-9, CheckStatus.NOT_CHECKED),
    ],
)
def test_check_credential_status(code: int | None, status: CheckStatus) -> None:
    """Only exit 0 counts as present; unknown outcomes are never a pass."""
    assert check_credential("GEMINI_API_KEY", lambda _name: code).status is status


def test_check_credential_ignores_environment_variables(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A key in the environment does not count as present and is not printed."""
    monkeypatch.setenv("GEMINI_API_KEY", _CANARY)

    result = check_credential("GEMINI_API_KEY", lambda _name: 44)

    assert result.status is CheckStatus.WARN
    assert _CANARY not in result.detail


def test_missing_credential_hint_prompts_for_the_secret() -> None:
    """The suggested command ends in a bare ``-w``, so no secret is typed inline."""
    result = check_credential("GEMINI_API_KEY", lambda _name: 44)

    assert result.detail.endswith(
        "security add-generic-password -s Voi -a GEMINI_API_KEY -w"
    )


# ---------------------------------------------------------------------------
# run_diagnostics, has_failures, format_report
# ---------------------------------------------------------------------------


def test_run_diagnostics_order() -> None:
    """Checks are reported in the documented order."""
    results = run_diagnostics(_environment())

    assert [result.name for result in results] == [
        "python",
        "macos",
        "config",
        "voice.model",
        "agents.claude",
        "claude cli",
        *credentials.CREDENTIAL_NAMES,
    ]
    assert not has_failures(results)


def test_run_diagnostics_continues_after_failures() -> None:
    """Early failures do not hide later checks."""

    def load(path: Path) -> VoiSettings:
        """Raise a configuration error."""
        raise ConfigError(path, ["voice: bad"])

    env = replace(
        _environment(),
        python_version=(3, 9, 6),
        macos_version=lambda: "",
        load_settings=load,
    )

    statuses = [result.status for result in run_diagnostics(env)]

    assert statuses == [
        CheckStatus.FAIL,
        CheckStatus.FAIL,
        CheckStatus.FAIL,
        CheckStatus.NOT_CHECKED,
        CheckStatus.NOT_CHECKED,
        *[CheckStatus.PASS] * (1 + len(credentials.CREDENTIAL_NAMES)),
    ]


def test_has_failures_only_for_fail() -> None:
    """Warnings and unchecked items do not count as failures."""
    others = [
        _result(status) for status in CheckStatus if status is not CheckStatus.FAIL
    ]

    assert not has_failures([])
    assert not has_failures(others)
    assert has_failures([*others, _result(CheckStatus.FAIL)])


def test_format_report_aligns_columns_and_counts() -> None:
    """Columns line up, extra lines are indented and the totals are last."""
    report = format_report(
        [
            _result(CheckStatus.PASS, "a", "one"),
            _result(CheckStatus.NOT_CHECKED, "long", "two", "extra"),
            _result(CheckStatus.WARN, "b", ""),
        ]
    )

    assert report.split("\n") == [
        "PASS         a     one",
        "NOT_CHECKED  long  two",
        "                   - extra",
        "WARN         b",
        "1 pass, 1 warn, 0 fail, 1 not checked",
    ]


def test_format_report_without_results() -> None:
    """An empty report is just the totals line."""
    assert format_report([]) == "0 pass, 0 warn, 0 fail, 0 not checked"


# ---------------------------------------------------------------------------
# default_environment
# ---------------------------------------------------------------------------


def test_default_environment_uses_real_probes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The real system is wired in, using a stand-in home directory."""
    monkeypatch.setenv("HOME", str(tmp_path))

    env = default_environment()

    assert env.python_version == sys.version_info[:3]
    assert env.macos_version() == platform.mac_ver()[0]
    assert env.config_path == default_config_path(tmp_path)
    assert env.load_settings is load_settings
    assert env.config_exists is os.path.lexists
    assert env.which is shutil.which
    assert env.keychain_lookup is run_keychain_lookup


def test_default_environment_accepts_config_path() -> None:
    """An explicit configuration path replaces the default one."""
    assert default_environment(_PATH).config_path == _PATH
