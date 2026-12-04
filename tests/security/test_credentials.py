"""Tests for :mod:`voi.security.credentials` (R13.3, R13.4).

The Keychain is never read; a fake replaces the ``security`` command.
"""

import subprocess
from typing import Any

import pytest
from pydantic import SecretStr

from voi.security import credentials
from voi.security.credentials import CredentialError, read_credential

SECRET = "sk-test-SECRET-1234567890"  # noqa: S105 (fake)


def _runner(result: Any, calls: list[Any]) -> Any:
    """Return a fake ``subprocess.run`` that records and returns or raises."""

    def run(argv: list[str], **options: Any) -> Any:
        """Record the call."""
        calls.append((argv, options))
        if isinstance(result, Exception):
            raise result
        return result

    return run


def test_value_is_read_once_and_hidden() -> None:
    """The exact command runs, and the value does not show in text."""
    calls: list[Any] = []
    done = subprocess.CompletedProcess([], 0, stdout=f"{SECRET}\n".encode())

    value = read_credential("GEMINI_API_KEY", runner=_runner(done, calls))

    assert value.get_secret_value() == SECRET
    assert SECRET not in repr(value) + str(value)
    ((argv, options),) = calls
    assert argv == [
        "/usr/bin/security",
        "find-generic-password",
        "-s",
        "Voi",
        "-a",
        "GEMINI_API_KEY",
        "-w",
    ]
    assert options["env"] == {"PATH": "/usr/bin:/bin"}
    assert not options["shell"]


@pytest.mark.parametrize(
    "result",
    [
        subprocess.CompletedProcess([], 44, stdout=b""),
        subprocess.CompletedProcess([], 1, stdout=SECRET.encode()),
        subprocess.CompletedProcess([], 0, stdout=b" \n"),
        subprocess.CompletedProcess([], 0, stdout=None),
        subprocess.TimeoutExpired("security", 60, output=SECRET.encode()),
        FileNotFoundError("security"),
    ],
    ids=["missing", "failed", "blank", "nothing", "timeout", "no-command"],
)
def test_unusable_credential_is_an_error_without_the_value(result: Any) -> None:
    """Every failure is the same kind of error and reveals nothing."""
    with pytest.raises(CredentialError) as raised:
        read_credential("GEMINI_API_KEY", runner=_runner(result, []))
    assert SECRET not in str(raised.value)
    assert raised.value.__cause__ is None


def test_unlisted_name_runs_nothing() -> None:
    """Only Voi's own credentials can be read."""
    calls: list[Any] = []
    with pytest.raises(CredentialError, match="unknown"):
        read_credential("login", runner=_runner(None, calls))
    assert calls == []


def test_a_secret_is_saved_through_the_input_never_the_arguments() -> None:
    """Other programs can read arguments; the value goes in twice through the input."""
    calls: list[tuple[list[str], dict[str, Any]]] = []

    def runner(command: list[str], **options: Any) -> subprocess.CompletedProcess[Any]:
        """Note the call and succeed."""
        calls.append((command, options))
        return subprocess.CompletedProcess(command, 0)

    credentials.save_credential(
        "GOOGLE_REFRESH_TOKEN", SecretStr("1//secret-token"), runner=runner
    )
    [(command, options)] = calls
    assert "1//secret-token" not in " ".join(command)
    assert command[-1] == "-w"
    assert options["input"] == b"1//secret-token\n1//secret-token\n"


@pytest.mark.parametrize(
    ("name", "value", "code"),
    [
        ("GEMINI_API_KEY", "x", 0),
        ("GOOGLE_REFRESH_TOKEN", "", 0),
        ("GOOGLE_REFRESH_TOKEN", "two\nlines", 0),
        ("GOOGLE_REFRESH_TOKEN", "fine", 1),
    ],
)
def test_odd_saves_are_refused(name: str, value: str, code: int) -> None:
    """Only optional names, one line, and a Keychain that says yes."""
    with pytest.raises(credentials.CredentialError):
        credentials.save_credential(
            name,
            SecretStr(value),
            runner=lambda command, **_: subprocess.CompletedProcess(command, code),
        )


def test_optional_names_can_be_read_but_doctor_does_not_need_them() -> None:
    """Google's sign-in is read like any key, and is not a required one."""
    assert "GOOGLE_REFRESH_TOKEN" not in credentials.CREDENTIAL_NAMES
    found = credentials.read_credential(
        "GOOGLE_REFRESH_TOKEN",
        runner=lambda command, **_: subprocess.CompletedProcess(command, 0, b"tok\n"),
    )
    assert found.get_secret_value() == "tok"
