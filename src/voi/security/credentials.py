"""Reading provider credentials from the macOS Keychain.

A value is read only when a provider is about to be used, is wrapped so that it
does not appear in ``repr`` or logs, and is never written anywhere.

:requirements: R13.3, R13.4; ``docs/SECURITY.md`` (Keychain only).
"""

import subprocess
from collections.abc import Callable
from typing import Any, Final

from pydantic import SecretStr

__all__ = [
    "CREDENTIAL_NAMES",
    "KEYCHAIN_SERVICE",
    "OPTIONAL_NAMES",
    "CredentialError",
    "read_credential",
    "save_credential",
]

KEYCHAIN_SERVICE: Final[str] = "Voi"
"""Keychain service name under which every Voi credential is stored."""

CREDENTIAL_NAMES: Final[tuple[str, ...]] = ("GEMINI_API_KEY", "ANTHROPIC_API_KEY")
"""Credentials Voi uses. Each is a Keychain account name."""

OPTIONAL_NAMES: Final[tuple[str, ...]] = ("GOOGLE_OAUTH_CLIENT", "GOOGLE_REFRESH_TOKEN")
"""Credentials for features you may never switch on, such as Google Docs and Gmail.
``voi doctor`` does not ask for them."""


class CredentialError(Exception):
    """A credential is missing or cannot be read. The message has no value."""


def read_credential(
    name: str,
    *,
    runner: Callable[..., subprocess.CompletedProcess[Any]] = subprocess.run,
) -> SecretStr:
    """Return a credential from the Keychain.

    :param name: One of :data:`CREDENTIAL_NAMES`.
    :param runner: Replaces :func:`subprocess.run` in tests.
    :returns: The value, protected from accidental display.
    :raises CredentialError: If it is unknown, missing, empty or unreadable.

    :side effects: Runs ``/usr/bin/security`` once. macOS may ask the user.
    """
    if name not in (*CREDENTIAL_NAMES, *OPTIONAL_NAMES):
        raise CredentialError("unknown credential")
    try:
        completed = runner(
            [
                "/usr/bin/security",
                "find-generic-password",
                "-s",
                KEYCHAIN_SERVICE,
                "-a",
                name,
                "-w",
            ],
            shell=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env={"PATH": "/usr/bin:/bin"},
            timeout=60,
            check=False,
            close_fds=True,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise CredentialError(f"the Keychain could not be read for {name}") from None
    value = bytes(completed.stdout or b"").decode("utf-8", "replace").strip()
    if completed.returncode != 0 or not value:
        raise CredentialError(f"{name} is not in the Keychain; run: voi doctor")
    return SecretStr(value)


def save_credential(
    name: str,
    value: SecretStr,
    *,
    runner: Callable[..., subprocess.CompletedProcess[Any]] = subprocess.run,
) -> None:
    """Store an optional credential in the Keychain, replacing an older one.

    The value goes to ``security`` through its input, never as an argument, because
    other programs on this Mac can read a program's arguments. Raises
    ``CredentialError`` if the name is not an optional one or the Keychain refuses.
    """
    if name not in OPTIONAL_NAMES:
        raise CredentialError("unknown credential")
    secret = value.get_secret_value()
    if not secret or "\n" in secret:
        raise CredentialError(f"{name} must be one line")
    try:
        completed = runner(
            [
                "/usr/bin/security",
                "add-generic-password",
                "-U",
                "-s",
                KEYCHAIN_SERVICE,
                "-a",
                name,
                "-w",
            ],
            shell=False,
            # Asked for twice: once, and once more to confirm.
            input=f"{secret}\n{secret}\n".encode(),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env={"PATH": "/usr/bin:/bin"},
            timeout=60,
            check=False,
            close_fds=True,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise CredentialError(f"the Keychain could not store {name}") from None
    if completed.returncode != 0:
        raise CredentialError(f"the Keychain refused to store {name}")
