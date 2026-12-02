"""Installation checks reported by ``voi doctor``.

Each ``check_*`` function inspects one aspect of the installation and returns
a :class:`CheckResult`. :func:`run_diagnostics` runs them in a fixed order
against a :class:`DoctorEnvironment`, which holds every system probe (macOS
version, configuration loader, ``PATH`` lookup, Keychain lookup) as an
injected callable. Tests pass fake probes, so they never touch the real Mac,
``PATH`` or Keychain; :func:`default_environment` wires in the real ones.

Status meanings:

``PASS``
    The aspect is ready.
``WARN``
    Voi can start, but a capability is unavailable or unverified (for
    example a missing credential or a disabled Claude agent).
``FAIL``
    Voi must not start: wrong Python, unsupported macOS or an invalid
    configuration file. ``voi doctor`` exits 1 only when a check fails.
``NOT_CHECKED``
    The check could not run, for example because the configuration is
    invalid or the Keychain lookup did not complete.

.. important::

   **Secrets are never read.** The Keychain check runs
   ``/usr/bin/security find-generic-password`` without ``-w`` or ``-g``, so
   only the item's presence is tested and its value is never requested. The
   command's output is discarded, never captured. Environment variables are
   never consulted for credentials (``docs/SECURITY.md``: Keychain only).

:requirements: R14.3 (controlled startup and diagnostics), R13.4 (no secret
    values in output), R13.2 (unverified executable capabilities are not
    reported as ready).

.. seealso::

   ``docs/SECURITY.md``
      Credential storage and the Claude containment gate.
   ``docs/DECISIONS.md``
      ADR-01 (macOS 14+ provisional) and ADR-06 (no model ID pinned before
      provider access is validated).
"""

import os
import platform
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any, Final

from pydantic import BaseModel, ConfigDict, field_validator

from voi.config import ConfigError, VoiSettings, default_config_path, load_settings

__all__ = [
    "CREDENTIAL_NAMES",
    "KEYCHAIN_SERVICE",
    "CheckResult",
    "CheckStatus",
    "DoctorEnvironment",
    "check_claude_cli",
    "check_claude_enabled",
    "check_config",
    "check_credential",
    "check_macos",
    "check_python",
    "check_voice_model",
    "default_environment",
    "format_report",
    "has_failures",
    "run_diagnostics",
    "run_keychain_lookup",
]

KEYCHAIN_SERVICE: Final[str] = "Voi"
"""Keychain service name under which every Voi credential is stored."""

CREDENTIAL_NAMES: Final[tuple[str, ...]] = (
    "GEMINI_API_KEY",
    "ANTHROPIC_API_KEY",
    "PICOVOICE_ACCESS_KEY",
)
"""Credentials Voi looks up, in report order. Each is a Keychain account name."""

_SECURITY_BINARY: Final[str] = "/usr/bin/security"
_LOOKUP_ENV: Final[dict[str, str]] = {"PATH": "/usr/bin:/bin"}
_KEYCHAIN_PRESENT: Final[int] = 0
_KEYCHAIN_MISSING: Final[int] = 44
_MIN_MACOS_MAJOR: Final[int] = 14
_MACOS_VERSION: Final[re.Pattern[str]] = re.compile(r"[0-9]{1,9}(?:\.[0-9]{1,9}){0,2}")
"""``X``, ``X.Y`` or ``X.Y.Z`` in ASCII digits, at most nine per component.

The bound keeps :func:`int` far below Python's 4,300-digit conversion limit,
so an absurd version string is reported as unparseable instead of raising.
"""


class CheckStatus(StrEnum):
    """Outcome of one diagnostic check (meanings in the module docstring)."""

    PASS = "PASS"  # noqa: S105 (a status label, not a password)
    WARN = "WARN"
    FAIL = "FAIL"
    NOT_CHECKED = "NOT_CHECKED"


class CheckResult(BaseModel):
    """The result of one diagnostic check.

    :ivar name: Short check name shown in the report, such as ``"macos"``.
    :vartype name: str
    :ivar status: The check outcome.
    :vartype status: CheckStatus
    :ivar detail: One line explaining the outcome.
    :vartype detail: str
    :ivar details: Extra lines printed beneath, such as configuration
        problems.
    :vartype details: tuple[str, ...]

    :invariant: ``name`` is non-empty and neither ``name``, ``detail`` nor
        any entry of ``details`` contains a line break, so the report keeps
        one line per entry.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    name: str
    status: CheckStatus
    detail: str
    details: tuple[str, ...] = ()

    @field_validator("name")
    @classmethod
    def _name_not_empty(cls, value: str) -> str:
        """Reject an empty check name.

        :param value: The proposed name.
        :returns: ``value`` unchanged.
        :raises ValueError: If ``value`` is empty.
        """
        if not value:
            raise ValueError("check name must not be empty")
        return value

    @field_validator("name", "detail")
    @classmethod
    def _single_line(cls, value: str) -> str:
        """Reject a name or detail containing a line break.

        :param value: The proposed name or detail.
        :returns: ``value`` unchanged.
        :raises ValueError: If ``value`` contains a line break.
        """
        _require_single_line(value)
        return value

    @field_validator("details")
    @classmethod
    def _single_line_details(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        """Reject extra lines that themselves contain a line break.

        :param value: The proposed extra lines.
        :returns: ``value`` unchanged.
        :raises ValueError: If any entry contains a line break.
        """
        for entry in value:
            _require_single_line(entry)
        return value


def _require_single_line(text: str) -> None:
    """Raise unless ``text`` contains no line break.

    A line break is any character :meth:`str.splitlines` splits on, which
    includes ``\\n``, ``\\r``, ``\\v``, ``\\f`` and U+2028.

    :param text: The text to check.
    :raises ValueError: If ``text`` contains a line break. The message does
        not repeat ``text``.
    """
    if "".join(text.splitlines()) != text:
        raise ValueError("text must be a single line")


@dataclass(frozen=True)
class DoctorEnvironment:
    """The system probes used by :func:`run_diagnostics`.

    Every field is required, so a test cannot reach a real probe by
    omission. :func:`default_environment` supplies the real system.

    :ivar python_version: ``(major, minor, micro)`` of the running Python.
    :ivar macos_version: Returns the macOS version string, ``""`` off macOS.
    :ivar config_path: Configuration file location.
    :ivar load_settings: Loads settings, raising
        :class:`voi.config.ConfigError` for an invalid file.
    :ivar config_exists: Reports whether a directory entry exists at a path.
    :ivar which: Resolves an executable name on ``PATH``, or ``None``.
    :ivar keychain_lookup: Returns the Keychain lookup exit code for a
        credential name, or ``None`` when the lookup did not complete.
    """

    python_version: tuple[int, int, int]
    macos_version: Callable[[], str]
    config_path: Path
    load_settings: Callable[[Path], VoiSettings]
    config_exists: Callable[[Path], bool]
    which: Callable[[str], str | None]
    keychain_lookup: Callable[[str], int | None]


def _printable(text: str) -> str:
    """Return ``text`` for display on one line.

    :param text: Text that may come from the user or the system.
    :returns: ``text`` if every character is printable, otherwise its
        :func:`repr`, which escapes line breaks and control characters.
    """
    return text if text.isprintable() else repr(text)


def check_python(version: tuple[int, int, int]) -> CheckResult:
    """Check that the interpreter is Python 3.12.

    :param version: ``(major, minor, micro)``.
    :returns: ``PASS`` for 3.12.x, otherwise ``FAIL``.
    """
    found = ".".join(str(part) for part in version)
    if version[:2] == (3, 12):
        return CheckResult(
            name="python", status=CheckStatus.PASS, detail=f"Python {found}"
        )
    return CheckResult(
        name="python",
        status=CheckStatus.FAIL,
        detail=f"Python {found} found; Voi requires Python 3.12",
    )


def check_macos(version_string: str) -> CheckResult:
    """Check that the macOS version is supported (ADR-01: 14+ provisional).

    :param version_string: ``platform.mac_ver()[0]``, ``""`` off macOS.
    :returns: ``PASS`` for 14 or later, ``FAIL`` for older or undetected
        macOS, ``WARN`` when the string is not ``X``, ``X.Y`` or ``X.Y.Z``
        in ASCII digits. Never raises.
    """
    if version_string == "":
        return CheckResult(
            name="macos",
            status=CheckStatus.FAIL,
            detail="macOS not detected; Voi supports macOS only",
        )
    if _MACOS_VERSION.fullmatch(version_string) is None:
        return CheckResult(
            name="macos",
            status=CheckStatus.WARN,
            detail="could not parse macOS version",
        )
    major = int(version_string.split(".", 1)[0])
    if major >= _MIN_MACOS_MAJOR:
        return CheckResult(
            name="macos", status=CheckStatus.PASS, detail=f"macOS {version_string}"
        )
    return CheckResult(
        name="macos",
        status=CheckStatus.FAIL,
        detail=(
            f"macOS {version_string} is older than {_MIN_MACOS_MAJOR}; "
            "ADR-01 sets 14+ provisional"
        ),
    )


def check_config(
    path: Path,
    load: Callable[[Path], VoiSettings],
    exists: Callable[[Path], bool],
) -> tuple[CheckResult, VoiSettings | None]:
    """Load the configuration file and report whether it is valid.

    :param path: Configuration file location.
    :param load: The settings loader, normally :func:`voi.config.load_settings`.
    :param exists: Reports whether a directory entry exists at ``path``.
    :returns: ``(result, settings)``. ``settings`` is ``None`` when the file
        is invalid.
    :raises Exception: Any exception from ``load`` other than
        :class:`voi.config.ConfigError` propagates. Only ``ConfigError`` is
        known to carry sanitized text, so other errors fail loudly instead of
        being summarised with a message that could echo file content.

    :postcondition: On ``FAIL``, ``details`` is exactly the error's
        sanitized ``problems``; no other exception text is used (R13.4).
    """
    shown = _printable(str(path))
    try:
        settings = load(path)
    except ConfigError as error:
        return (
            CheckResult(
                name="config",
                status=CheckStatus.FAIL,
                detail=f"invalid configuration at {shown}",
                details=tuple(_printable(problem) for problem in error.problems),
            ),
            None,
        )
    if not exists(path):
        detail = f"no file at {shown}; defaults in use"
    else:
        detail = f"loaded {shown}"
    return CheckResult(name="config", status=CheckStatus.PASS, detail=detail), settings


def check_voice_model(settings: VoiSettings | None) -> CheckResult:
    """Report whether a realtime voice model is configured (ADR-06).

    :param settings: Loaded settings, or ``None`` when the file is invalid.
    :returns: ``NOT_CHECKED`` without settings, ``WARN`` when
        ``voice.model`` is unset, otherwise ``PASS`` naming the model (a
        model ID is not secret).
    """
    if settings is None:
        return CheckResult(
            name="voice.model",
            status=CheckStatus.NOT_CHECKED,
            detail="configuration invalid",
        )
    model = settings.voice.model
    if model is None:
        return CheckResult(
            name="voice.model",
            status=CheckStatus.WARN,
            detail=(
                "voice.model not set; set it after the F1 probe verifies an "
                "authorised model"
            ),
        )
    return CheckResult(
        name="voice.model",
        status=CheckStatus.PASS,
        detail=f"voice.model = {_printable(model)}",
    )


def check_claude_enabled(settings: VoiSettings | None) -> CheckResult:
    """Report the Claude agent setting without implying readiness (R13.2).

    :param settings: Loaded settings, or ``None`` when the file is invalid.
    :returns: ``NOT_CHECKED`` without settings, otherwise ``WARN``: disabled
        means Claude tasks are unavailable, and enabled is still unverified
        because doctor does not check containment.
    """
    if settings is None:
        return CheckResult(
            name="agents.claude",
            status=CheckStatus.NOT_CHECKED,
            detail="configuration invalid",
        )
    if not settings.agents.claude.enabled:
        return CheckResult(
            name="agents.claude",
            status=CheckStatus.WARN,
            detail=(
                "agents.claude.enabled = false; Claude tasks unavailable "
                "(default until containment gate passes)"
            ),
        )
    return CheckResult(
        name="agents.claude",
        status=CheckStatus.WARN,
        detail=(
            "enabled in configuration; doctor does not verify containment (SECURITY.md)"
        ),
    )


def check_claude_cli(which: Callable[[str], str | None]) -> CheckResult:
    """Report whether the ``claude`` CLI is on ``PATH``. It is never executed.

    :param which: Resolves an executable name, normally :func:`shutil.which`.
    :returns: ``PASS`` with the resolved path, otherwise ``WARN``.
    """
    location = which("claude")
    if location is None:
        return CheckResult(
            name="claude cli",
            status=CheckStatus.WARN,
            detail="claude CLI not on PATH; CLI fallback unavailable",
        )
    return CheckResult(
        name="claude cli",
        status=CheckStatus.PASS,
        detail=f"claude found at {_printable(location)}; not executed",
    )


def run_keychain_lookup(
    name: str,
    *,
    runner: Callable[..., subprocess.CompletedProcess[Any]] = subprocess.run,
    timeout: float = 5.0,
) -> int | None:
    """Test whether a Voi credential exists in the Keychain, without reading it.

    Runs exactly ``/usr/bin/security find-generic-password -s Voi -a <name>``
    with ``shell=False``, all three streams set to
    :data:`subprocess.DEVNULL`, ``env={"PATH": "/usr/bin:/bin"}``,
    ``close_fds=True`` and ``check=False``.

    :param name: One of :data:`CREDENTIAL_NAMES`.
    :param runner: Process runner with the :func:`subprocess.run` signature;
        injected by tests.
    :param timeout: Seconds before the lookup is abandoned.
    :returns: The exit code (0 present, 44 missing), or ``None`` if the
        lookup timed out or the binary could not be started.
    :raises ValueError: If ``name`` is not in :data:`CREDENTIAL_NAMES`. The
        message does not repeat ``name``, and no process is started.

    :side effects: Starts at most one short-lived ``security`` process.
    :thread safety: Safe to call from any thread; it shares no state.

    .. important::

       ``-w`` and ``-g`` are never passed, so ``security`` never requests the
       secret and no Keychain access prompt appears. Output is discarded, not
       captured, and the child gets no inherited environment, so neither the
       item's attributes nor any API key variable in Voi's environment can
       reach Voi's output or the child.
    """
    if name not in CREDENTIAL_NAMES:
        raise ValueError("unknown credential name")
    argv = [
        _SECURITY_BINARY,
        "find-generic-password",
        "-s",
        KEYCHAIN_SERVICE,
        "-a",
        name,
    ]
    try:
        # argv is a fixed absolute binary plus an allow-listed account name,
        # and shell=False, so no shell parses any of it. (Ruff's S603 does not
        # fire on the injected runner, so no noqa is needed.)
        completed = runner(
            argv,
            shell=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=dict(_LOOKUP_ENV),
            timeout=timeout,
            check=False,
            close_fds=True,
        )
    except (subprocess.TimeoutExpired, OSError):
        return None
    return int(completed.returncode)


def check_credential(name: str, lookup: Callable[[str], int | None]) -> CheckResult:
    """Report whether credential ``name`` is present in the Keychain.

    Only the lookup's exit code is used; environment variables are never
    consulted (``docs/SECURITY.md``: Keychain only).

    :param name: One of :data:`CREDENTIAL_NAMES`.
    :param lookup: Keychain presence lookup, normally
        :func:`run_keychain_lookup`.
    :returns: ``PASS`` for exit 0, ``WARN`` for exit 44 (missing) with the
        command to add it, ``NOT_CHECKED`` for any other result.
    :raises ValueError: Propagated from ``lookup`` for an unknown name.
    """
    code = lookup(name)
    if code == _KEYCHAIN_PRESENT:
        status = CheckStatus.PASS
        detail = (
            f"{name} present in Keychain (service {KEYCHAIN_SERVICE}); value not read"
        )
    elif code == _KEYCHAIN_MISSING:
        # A trailing -w with no value makes security prompt for the secret,
        # so it never lands in shell history.
        status = CheckStatus.WARN
        detail = (
            f"{name} missing from Keychain; add with: security "
            f"add-generic-password -s {KEYCHAIN_SERVICE} -a {name} -w"
        )
    elif code is None:
        status = CheckStatus.NOT_CHECKED
        detail = "Keychain lookup timed out or unavailable"
    else:
        status = CheckStatus.NOT_CHECKED
        detail = f"Keychain lookup exited {code}"
    return CheckResult(name=name, status=status, detail=detail)


def run_diagnostics(env: DoctorEnvironment) -> tuple[CheckResult, ...]:
    """Run every check in a fixed order.

    Order: python, macos, config, voice.model, agents.claude, claude cli,
    then one credential check per :data:`CREDENTIAL_NAMES` entry. A failing
    check never stops later ones; checks that need settings report
    ``NOT_CHECKED`` when the configuration is invalid.

    :param env: The probes to use.
    :returns: One result per check.
    :raises Exception: Whatever :func:`check_config` lets propagate.
    """
    python_result = check_python(env.python_version)
    macos_result = check_macos(env.macos_version())
    config_result, settings = check_config(
        env.config_path, env.load_settings, env.config_exists
    )
    return (
        python_result,
        macos_result,
        config_result,
        check_voice_model(settings),
        check_claude_enabled(settings),
        check_claude_cli(env.which),
        *(check_credential(name, env.keychain_lookup) for name in CREDENTIAL_NAMES),
    )


def has_failures(results: Sequence[CheckResult]) -> bool:
    """Return whether any result is ``FAIL``.

    :param results: Check results.
    :returns: ``True`` iff some result has status ``FAIL``.
    """
    return any(result.status is CheckStatus.FAIL for result in results)


def format_report(results: Sequence[CheckResult]) -> str:
    """Format results as an aligned plain-text report.

    Each result is one line, ``STATUS  name  detail``, with the status and
    name columns padded to their widest entry. Extra ``details`` follow on
    their own lines, indented to the detail column and prefixed ``- ``. The
    last line is ``"N pass, N warn, N fail, N not checked"``.

    :param results: Check results, in display order.
    :returns: The report, without a trailing newline.
    """
    status_width = max((len(result.status.value) for result in results), default=0)
    name_width = max((len(result.name) for result in results), default=0)
    indent = " " * (status_width + 2 + name_width + 2)
    lines: list[str] = []
    for result in results:
        line = (
            f"{result.status.value:<{status_width}}  "
            f"{result.name:<{name_width}}  {result.detail}"
        )
        lines.append(line.rstrip())
        lines.extend(f"{indent}- {extra}" for extra in result.details)
    counts = {status: 0 for status in CheckStatus}
    for result in results:
        counts[result.status] += 1
    lines.append(
        f"{counts[CheckStatus.PASS]} pass, {counts[CheckStatus.WARN]} warn, "
        f"{counts[CheckStatus.FAIL]} fail, "
        f"{counts[CheckStatus.NOT_CHECKED]} not checked"
    )
    return "\n".join(lines)


def _macos_version() -> str:
    """Return ``platform.mac_ver()[0]``: the macOS version, ``""`` off macOS."""
    return platform.mac_ver()[0]


def default_environment(config_path: Path | None = None) -> DoctorEnvironment:
    """Build a :class:`DoctorEnvironment` from the real system.

    :param config_path: Configuration file to check; defaults to
        :func:`voi.config.default_config_path` under :meth:`Path.home`.
    :returns: The environment. No probe runs until :func:`run_diagnostics`.
    """
    if config_path is None:
        config_path = default_config_path(Path.home())
    major, minor, micro = sys.version_info[:3]
    return DoctorEnvironment(
        python_version=(major, minor, micro),
        macos_version=_macos_version,
        config_path=config_path,
        load_settings=load_settings,
        config_exists=os.path.lexists,
        which=shutil.which,
        keychain_lookup=run_keychain_lookup,
    )
