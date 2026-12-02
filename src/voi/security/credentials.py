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
    "CredentialError",
    "read_credential",
]

KEYCHAIN_SERVICE: Final[str] = "Voi"
"""Keychain service name under which every Voi credential is stored."""

CREDENTIAL_NAMES: Final[tuple[str, ...]] = ("GEMINI_API_KEY", "ANTHROPIC_API_KEY")
"""Credentials Voi uses. Each is a Keychain account name."""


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
    if name not in CREDENTIAL_NAMES:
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
