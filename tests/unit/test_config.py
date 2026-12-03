"""Unit and property tests for :mod:`voi.config`.

The tests pin the approved contract of the settings models,
:data:`NonBlankStr`, :class:`ConfigError`, :func:`default_config_path`, the
private loading helpers (:func:`_read_config_bytes`, :func:`_parse_toml`,
:func:`_problems_from_validation_error`) and :func:`load_settings`. Every
filesystem test uses pytest's ``tmp_path`` (or
:class:`tempfile.TemporaryDirectory` inside Hypothesis tests), so the real
``~/Library`` is never touched. The only path outside a temporary directory
is ``/dev/null``, reached through a symbolic link and only opened for
reading. No test uses the network, sleeps, or asserts on wall-clock timing.

Requirement mapping:

comp12 section 5 (invalid configuration rejects startup)
    Directories, FIFOs, devices, broken symbolic links (at the path or at
    any ancestor), symbolic link loops, paths under a regular file,
    unreadable, oversized, non-UTF-8, malformed, out-of-range and
    over-nested TOML, and schema-invalid files all raise
    :class:`ConfigError`. Read failures from ``os.fstat`` and ``os.read``
    are injected through wrappers that delegate to the real functions, to
    prove the descriptor is always closed. Unknown keys, including
    security-like keys such as ``allow_arbitrary_shell`` (R13.3), are
    rejected. Models are strict and frozen, and blank strings are rejected.
    R12.4 (fail closed) supports the same behaviour.
``R14.3`` (controlled startup and diagnostics)
    Missing, empty and valid files (including through a symbolic link) load
    deterministically; short reads are reassembled; every failure is a
    :class:`ConfigError` naming the path and listing fixed, diagnosable
    problems; the error survives pickling and copying; schema validation
    reports every problem; :func:`default_config_path` is pure; loading
    never writes.
``R13.4`` (no secret values in error output)
    A canary secret placed in the file as a value, a key name, a table name
    or a duplicated table name never appears in ``ConfigError.problems`` or
    ``str(error)``. Unknown keys are reported by their parent table only,
    TOML syntax errors by fixed text with the trailing line and column, and
    no :class:`ConfigError` is chained to the original exception.
``R05`` (bounded concurrency and queue limits)
    Concurrency and queue ceilings (3 tasks, 50 queued, 2 Claude sessions)
    and the finiteness ceilings on timeouts, turns, the consolidation window
    and retention (ADR-21) are enforced at and above their limits. Relations
    between limits are runtime orchestrator rules (D-013), so lowering one
    limit alone, or more Claude sessions than task slots, still loads.

.. note::

   :mod:`voi.config` is synchronous and holds no shared mutable state, so
   there are no concurrency or cancellation tests. The FIFO tests run the
   loader in a worker thread only as a hang guard: if the loader ever
   blocks on the pipe, the test fails after :data:`_HANG_GUARD_SECONDS`
   instead of hanging the suite, and the pipe is then opened for writing to
   release the blocked thread. This is not a timing assertion.

.. note::

   The private base class ``_SettingsSection`` has no behaviour of its own;
   its ``frozen``, ``extra="forbid"`` and ``strict`` options are verified
   through every subclass.
"""

import contextlib
import copy
import errno
import math
import os
import pickle
import re
import tempfile
import tomllib
from collections.abc import Callable, Iterator, Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import BaseModel, TypeAdapter, ValidationError

from voi.config import (
    MAX_CONFIG_BYTES,
    AgentsSettings,
    AudioSettings,
    BrowserSettings,
    ClaudeAgentSettings,
    ConfigError,
    FilesSettings,
    LoggingSettings,
    ModelSettings,
    NonBlankStr,
    NotificationSettings,
    OrchestrationSettings,
    ResearchSettings,
    TestingSettings,
    VoiceSettings,
    VoiSettings,
    _parse_toml,
    _problems_from_validation_error,
    _read_config_bytes,
    default_config_path,
    load_settings,
)

# ---------------------------------------------------------------------------
# Shared constants
# ---------------------------------------------------------------------------

_DEFAULTS: dict[str, dict[str, Any]] = {
    "orchestration": {
        "max_concurrent_tasks": 3,
        "max_queued_tasks": 50,
        "default_task_timeout_seconds": 1800,
    },
    "agents": {
        "claude": {
            "enabled": False,
            "max_concurrent_sessions": 2,
            "attempt_timeout_seconds": 900,
            "max_turns": 25,
            "max_budget_usd": 1.0,
            "folder": None,
            "model": "auto",
            "auto_apply": (),
        },
    },
    "voice": {
        "provider": "gemini",
        "model": None,
        "inactivity_timeout_seconds": 30,
    },
    "audio": {
        "wake_word": "Hey Voi",
        "wake_word_sensitivity": 0.5,
        "wake_enabled": False,
        "wake_language": "en_US",
        "input_device": "default",
        "output_device": "default",
    },
    "files": {"places": None},
    "research": {"model": "gemini-3.8-flash"},
    "browser": BrowserSettings().model_dump(),
    "testing": {"commands": ()},
    "models": ModelSettings().model_dump(),
    "notifications": {
        "mode": "normal",
        "consolidation_window_seconds": 5,
    },
    "logging": {
        "level": "INFO",
        "retention_days": 30,
    },
}
"""The specification defaults for the whole document, as ``model_dump()`` output."""

_SECTION_MODELS: dict[str, type[BaseModel]] = {
    "orchestration": OrchestrationSettings,
    "agents": AgentsSettings,
    "voice": VoiceSettings,
    "audio": AudioSettings,
    "files": FilesSettings,
    "research": ResearchSettings,
    "browser": BrowserSettings,
    "testing": TestingSettings,
    "models": ModelSettings,
    "notifications": NotificationSettings,
    "logging": LoggingSettings,
}
"""Top-level TOML table name mapped to the model that validates it."""

_CANARY = "sk-test-SECRET-1234567890"
"""A distinctive fake credential used to prove that file content is never echoed.

It is also a valid TOML bare key, so it can be pasted as a key or table name.
"""

_BARE_KEY = re.compile(r"[A-Za-z0-9_-]+")
"""Characters allowed in a TOML bare key."""

_HANG_GUARD_SECONDS = 5.0
"""How long a FIFO test waits before declaring the loader hung."""

# Fixed problem texts from the contract in ``voi.config``.
_BROKEN_LINK = "configuration path is a broken symbolic link"
_BROKEN_PARENT = "a parent of the configuration path is a broken symbolic link"
_PARENT_NOT_DIRECTORY = "a parent of the configuration path is not a directory"
_UNREADABLE = "configuration file could not be read"
_NOT_REGULAR = "configuration path is not a regular file"
_TOO_LARGE = "configuration file is larger than 65536 bytes"
_NOT_UTF8 = "configuration is not valid UTF-8"
_SYNTAX = "invalid TOML syntax"
_BAD_VALUE = "invalid TOML value"
_TOO_DEEP = "TOML nesting too deep"
_UNKNOWN_KEY = "unknown key not allowed"
_PATTERN_MESSAGE = "String should match pattern '\\S'"
"""Pydantic 2.14.4's message for a blank string; it shows the pattern only."""

_BIG_INTEGER = "1" * 5000
"""Longer than Python's 4,300-digit int conversion limit; a plain ``ValueError``."""

_HUGE_INTEGER = "9" * 4000
"""Within the int conversion limit, so it parses; before ADR-21 it loaded as a
timeout and later overflowed float conversion (review 2 evidence, D-025)."""

_READ_BUDGET = MAX_CONFIG_BYTES + 1
"""Most bytes :func:`_read_config_bytes` may read or have outstanding at once."""

_DEEP_OPEN = b"x = " + b"[" * 60_000
"""60,000 unclosed nested arrays: under 64 KiB, and ``tomllib`` raises
``RecursionError`` before it notices the missing brackets (verified in .venv)."""

_DEEP_CLOSED = b"x = " + b"[" * 60_000 + b"]" * 60_000
"""60,000 closed nested arrays. Over 64 KiB, so used only with ``_parse_toml``."""

_STRING_FIELDS = [
    pytest.param(VoiceSettings, "model", id="voice-model"),
    pytest.param(AudioSettings, "wake_word", id="wake-word"),
    pytest.param(AudioSettings, "input_device", id="input-device"),
    pytest.param(AudioSettings, "output_device", id="output-device"),
]
"""Every free-text field; each uses :data:`NonBlankStr`."""

_WHITESPACE = [" ", "\t", "\n", "\r", "\x0b", "\x0c", "\u00a0", "\u2003", "\u3000"]
"""Whitespace characters that ``NonBlankStr`` must not count as content."""

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_Builder = Callable[[Path], Path]
"""Creates a configuration case inside a directory and returns its path."""


def _load_error(path: Path) -> ConfigError:
    """Call :func:`load_settings` and return the :class:`ConfigError` it raises.

    The test fails if any other exception escapes or if no exception is
    raised, which enforces the "only ConfigError escapes" postcondition.

    :param path: The configuration path to load.
    :type path: pathlib.Path
    :returns: The raised error.
    :rtype: ConfigError
    """
    with pytest.raises(ConfigError) as excinfo:
        load_settings(path)
    return excinfo.value


def _assert_not_chained(error: BaseException) -> None:
    """Assert that ``error`` carries no reference to an earlier exception.

    ``raise ... from None`` clears ``__cause__`` but still leaves
    ``__context__`` set, and a traceback can print it, so both must be
    ``None``.

    :param error: The exception to inspect.
    :type error: BaseException
    """
    assert error.__cause__ is None
    assert error.__context__ is None


def _text_without_path(error: ConfigError, path: Path) -> str:
    """Return ``str(error)`` with the configuration path removed.

    Temporary paths contain pytest-generated numbers, so they are removed
    before asserting that specific numbers or secrets are absent.

    :param error: The error to render.
    :type error: ConfigError
    :param path: The path to strip from the rendered text.
    :type path: pathlib.Path
    :returns: The rendered error text without the path.
    :rtype: str
    """
    return str(error).replace(str(path), "")


def _locations(exc: ValidationError) -> list[tuple[int | str, ...]]:
    """Return the Pydantic location tuple of every reported error.

    :param exc: The validation error.
    :type exc: pydantic.ValidationError
    :returns: One location per reported error.
    :rtype: list[tuple[int | str, ...]]
    """
    return [error["loc"] for error in exc.errors()]


def _validation_error(data: object) -> ValidationError:
    """Return the :class:`ValidationError` that ``data`` raises for ``VoiSettings``.

    :param data: Invalid settings input.
    :type data: object
    :returns: The raised error.
    :rtype: pydantic.ValidationError
    """
    with pytest.raises(ValidationError) as excinfo:
        VoiSettings.model_validate(data)
    return excinfo.value


def _write(path: Path, text: str) -> Path:
    """Write ``text`` to ``path`` as UTF-8 and return ``path``.

    :param path: Destination file.
    :type path: pathlib.Path
    :param text: TOML content.
    :type text: str
    :returns: ``path``.
    :rtype: pathlib.Path
    """
    path.write_text(text, encoding="utf-8")
    return path


def _with_overrides(overrides: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Return a deep copy of :data:`_DEFAULTS` with section keys replaced.

    :param overrides: Section name mapped to the keys to replace in it. Only
        flat sections are supported; ``agents`` overrides replace keys of
        ``agents.claude``.
    :type overrides: collections.abc.Mapping[str, collections.abc.Mapping[str, Any]]
    :returns: The expected ``model_dump()`` output.
    :rtype: dict[str, Any]
    """
    expected: dict[str, Any] = copy.deepcopy(_DEFAULTS)
    for section, values in overrides.items():
        target = (
            expected["agents"]["claude"] if section == "agents" else expected[section]
        )
        target.update(values)
    return expected


def _padded_config(size: int) -> bytes:
    """Build a valid TOML document of exactly ``size`` bytes.

    The document sets ``logging.level = "DEBUG"`` and is padded with one
    ASCII comment line, so its length is controlled exactly and it is valid
    TOML at every size.

    :param size: Required document length in bytes.
    :type size: int
    :returns: The encoded document.
    :rtype: bytes
    :raises ValueError: If ``size`` is too small to hold the content.
    """
    prefix = b'[logging]\nlevel = "DEBUG"\n'
    padding = size - len(prefix) - len(b"#\n")
    if padding < 0:
        raise ValueError("size is too small for the padded document")
    content = prefix + b"#" + b"x" * padding + b"\n"
    assert len(content) == size
    return content


def _syntax_at(line: int, column: int) -> str:
    """Return the fixed TOML syntax problem for a position.

    :param line: 1-based line number reported by ``tomllib``.
    :type line: int
    :param column: 1-based column number reported by ``tomllib``.
    :type column: int
    :returns: ``"invalid TOML syntax at line L, column C"``.
    :rtype: str
    """
    return f"{_SYNTAX} at line {line}, column {column}"


def _content(data: bytes) -> _Builder:
    """Return a builder that writes ``data`` to ``config.toml``.

    :param data: File content.
    :type data: bytes
    :returns: A builder for :data:`_Builder` parametrisation.
    :rtype: collections.abc.Callable[[pathlib.Path], pathlib.Path]
    """

    def build(directory: Path) -> Path:
        """Write the captured content and return the file path.

        :param directory: Directory to create the file in.
        :type directory: pathlib.Path
        :returns: The written file.
        :rtype: pathlib.Path
        """
        path = directory / "config.toml"
        path.write_bytes(data)
        return path

    return build


def _make_directory(directory: Path) -> Path:
    """Create a directory named ``config.toml``.

    :param directory: Parent directory.
    :type directory: pathlib.Path
    :returns: The directory path.
    :rtype: pathlib.Path
    """
    path = directory / "config.toml"
    path.mkdir()
    return path


def _make_symlink_to_directory(directory: Path) -> Path:
    """Create ``config.toml`` as a symbolic link to a directory.

    :param directory: Parent directory.
    :type directory: pathlib.Path
    :returns: The link path.
    :rtype: pathlib.Path
    """
    target = directory / "target-directory"
    target.mkdir()
    link = directory / "config.toml"
    link.symlink_to(target)
    return link


def _make_symlink_to_device(directory: Path) -> Path:
    """Create ``config.toml`` as a symbolic link to ``/dev/null``.

    :param directory: Parent directory.
    :type directory: pathlib.Path
    :returns: The link path, which resolves to a character device.
    :rtype: pathlib.Path
    """
    link = directory / "config.toml"
    link.symlink_to(os.devnull)
    return link


def _make_broken_symlink(directory: Path) -> Path:
    """Create ``config.toml`` as a symbolic link to a file that does not exist.

    :param directory: Parent directory.
    :type directory: pathlib.Path
    :returns: The dangling link path.
    :rtype: pathlib.Path
    """
    link = directory / "config.toml"
    link.symlink_to(directory / "absent.toml")
    return link


def _make_broken_parent_link(directory: Path) -> Path:
    """Return a path whose parent directory is a dangling symbolic link.

    This models a ``Voi`` directory linked to a drive that is not mounted.

    :param directory: Parent directory.
    :type directory: pathlib.Path
    :returns: ``<dangling link>/config.toml``.
    :rtype: pathlib.Path
    """
    parent = directory / "Voi"
    parent.symlink_to(directory / "unmounted-drive" / "Voi")
    return parent / "config.toml"


def _make_broken_ancestor_link(directory: Path) -> Path:
    """Return a path whose grandparent directory is a dangling symbolic link.

    :param directory: Parent directory.
    :type directory: pathlib.Path
    :returns: ``<dangling link>/Voi/config.toml``.
    :rtype: pathlib.Path
    """
    volume = directory / "Volume"
    volume.symlink_to(directory / "unmounted-drive")
    return volume / "Voi" / "config.toml"


def _make_symlink_loop(directory: Path) -> Path:
    """Create ``config.toml`` as a symbolic link to itself.

    Opening it raises a plain :class:`OSError` with ``errno.ELOOP``, which is
    neither :class:`FileNotFoundError` nor :class:`PermissionError`.

    :param directory: Parent directory.
    :type directory: pathlib.Path
    :returns: The looping link path.
    :rtype: pathlib.Path
    """
    link = directory / "config.toml"
    link.symlink_to(link)
    return link


def _make_path_under_file(directory: Path) -> Path:
    """Return a path whose parent component is a regular file.

    Opening it raises :class:`NotADirectoryError`, and
    ``os.path.lexists`` returns ``False`` for it.

    :param directory: Parent directory.
    :type directory: pathlib.Path
    :returns: ``<regular file>/config.toml``.
    :rtype: pathlib.Path
    """
    parent = directory / "not-a-directory"
    parent.write_text("x", encoding="utf-8")
    return parent / "config.toml"


def _make_fifo(directory: Path) -> Path:
    """Create a named pipe called ``config.toml`` with no writer.

    :param directory: Parent directory.
    :type directory: pathlib.Path
    :returns: The FIFO path.
    :rtype: pathlib.Path
    """
    path = directory / "config.toml"
    os.mkfifo(path)
    return path


def _release_fifo_reader(path: Path) -> None:
    """Unblock a thread that is waiting to open or read the FIFO at ``path``.

    Opening the write end lets a blocked reader's ``open`` return, and
    closing it gives that reader end-of-file. Errors are ignored: if no
    reader is waiting, a non-blocking write open fails with ``ENXIO``.

    :param path: The FIFO path.
    :type path: pathlib.Path
    :side effects: Briefly opens and closes the FIFO for writing.
    """
    with contextlib.suppress(OSError):
        os.close(os.open(path, os.O_WRONLY | os.O_NONBLOCK))


def _config_error_with_hang_guard(
    function: Callable[[Path], object], path: Path
) -> ConfigError:
    """Run ``function(path)`` in a worker thread and return its ``ConfigError``.

    If the call does not finish within :data:`_HANG_GUARD_SECONDS`,
    :class:`TimeoutError` propagates and fails the test; the FIFO is then
    opened for writing so the blocked thread can finish and the executor can
    shut down.

    :param function: The loader under test.
    :type function: collections.abc.Callable[[pathlib.Path], object]
    :param path: A FIFO path.
    :type path: pathlib.Path
    :returns: The raised error.
    :rtype: ConfigError
    :raises TimeoutError: If the call blocks.
    """
    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(function, path)
    try:
        with pytest.raises(ConfigError) as excinfo:
            future.result(timeout=_HANG_GUARD_SECONDS)
    finally:
        if not future.done():
            _release_fifo_reader(path)
        executor.shutdown(wait=True)
    return excinfo.value


@contextlib.contextmanager
def _recording_os_open(
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[list[tuple[int, int]]]:
    """Record every successful ``os.open`` call as ``(descriptor, flags)``.

    The real ``os.open`` still runs; only its results are observed.

    :param monkeypatch: pytest's monkeypatch fixture, which restores
        ``os.open`` afterwards.
    :type monkeypatch: pytest.MonkeyPatch
    :yields: The list that receives one entry per successful call.
    :yieldtype: list[tuple[int, int]]
    """
    calls: list[tuple[int, int]] = []
    real_open = os.open

    def recording_open(
        path: Any, flags: int, mode: int = 0o777, *, dir_fd: int | None = None
    ) -> int:
        """Call the real ``os.open`` and record the descriptor and flags.

        :param path: Path to open.
        :type path: Any
        :param flags: ``os.O_*`` flags.
        :type flags: int
        :param mode: Creation mode.
        :type mode: int
        :param dir_fd: Optional directory descriptor.
        :type dir_fd: int | None
        :returns: The new descriptor.
        :rtype: int
        """
        descriptor = real_open(path, flags, mode, dir_fd=dir_fd)
        calls.append((descriptor, flags))
        return descriptor

    monkeypatch.setattr(os, "open", recording_open)
    yield calls
    monkeypatch.setattr(os, "open", real_open)


def _assert_descriptor_closed(descriptor: int) -> None:
    """Assert that ``descriptor`` is no longer open in this process.

    :param descriptor: A descriptor returned earlier by ``os.open``.
    :type descriptor: int
    """
    with pytest.raises(OSError, match=r"Bad file descriptor"):
        os.fstat(descriptor)


@contextlib.contextmanager
def _observed_os_read(chunk: int | None = None) -> Iterator[list[tuple[int, int]]]:
    """Observe ``os.read`` and optionally cap how many bytes each call returns.

    The wrapper delegates to the real ``os.read``. It records, for every
    call, how many bytes earlier calls had already returned and how many
    bytes this call requested. With ``chunk`` set, each call asks the real
    ``os.read`` for at most ``chunk`` bytes, which simulates the short reads
    that POSIX permits; the data returned is still real file content.

    :param chunk: Largest number of bytes one call returns, or ``None`` to
        pass the requested length through unchanged.
    :type chunk: int | None
    :yields: The list that receives ``(already_returned, requested)`` per
        call.
    :yieldtype: list[tuple[int, int]]
    :side effects: Replaces ``os.read`` (the function ``voi.config`` uses)
        until the block exits, then restores it.
    """
    requests: list[tuple[int, int]] = []
    returned = 0
    real_read = os.read

    def observed_read(descriptor: int, length: int) -> bytes:
        """Record the request, then read through the real ``os.read``.

        :param descriptor: Open file descriptor.
        :type descriptor: int
        :param length: Bytes requested by the caller.
        :type length: int
        :returns: Real file content, possibly shorter than ``length``.
        :rtype: bytes
        """
        nonlocal returned
        requests.append((returned, length))
        data = real_read(descriptor, length if chunk is None else min(length, chunk))
        returned += len(data)
        return data

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(os, "read", observed_read)
        yield requests


@contextlib.contextmanager
def _failing_os_call(
    name: str, fail_on: int, chunk: int | None = None
) -> Iterator[None]:
    """Make the ``fail_on``-th call of ``os.<name>`` raise :class:`OSError`.

    Every call first delegates to the real function, so the descriptor is
    genuinely used; the chosen call then raises ``OSError(errno.EIO, ...)``
    whose message is the canary secret, to prove that :class:`OSError` text
    never reaches a problem. Earlier calls return the real result.

    :param name: ``"fstat"`` or ``"read"``.
    :type name: str
    :param fail_on: 1-based number of the call that raises.
    :type fail_on: int
    :param chunk: For ``"read"``, the largest number of bytes one call
        returns, so that a later call can fail after a partial read.
    :type chunk: int | None
    :yields: Nothing; the patch is active inside the block.
    :yieldtype: None
    :side effects: Replaces ``os.<name>`` until the block exits.
    """
    real = getattr(os, name)
    calls = 0

    def failing(descriptor: int, *args: int) -> object:
        """Delegate to the real function, then fail on the chosen call.

        :param descriptor: Open file descriptor.
        :type descriptor: int
        :param args: Remaining positional arguments (the read length).
        :type args: int
        :returns: The real result for calls before ``fail_on``.
        :rtype: object
        :raises OSError: On call number ``fail_on``.
        """
        nonlocal calls
        calls += 1
        if chunk is not None and args:
            args = (min(args[0], chunk),)
        result = real(descriptor, *args)
        if calls == fail_on:
            raise OSError(errno.EIO, _CANARY)
        return result

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(os, name, failing)
        yield


def _toml_string(value: str) -> str:
    """Encode ``value`` as a TOML basic string.

    Backslashes and double quotes are escaped, and every control character
    (U+0000 to U+001F and U+007F) is written as a ``\\uXXXX`` escape, which
    is what the TOML 1.0 basic-string grammar requires.

    :param value: The string to encode.
    :type value: str
    :returns: The quoted TOML string.
    :rtype: str
    """
    parts: list[str] = []
    for char in value:
        code = ord(char)
        if char == '"':
            parts.append('\\"')
        elif char == "\\":
            parts.append("\\\\")
        elif code < 0x20 or code == 0x7F:
            parts.append(f"\\u{code:04X}")
        else:
            parts.append(char)
    return '"' + "".join(parts) + '"'


def _toml_value(value: object) -> str:
    """Encode one Python value as TOML.

    :param value: A ``bool``, ``int``, finite ``float``, ``str``, or a
        tuple or mapping of them.
    :type value: object
    :returns: The TOML literal.
    :rtype: str
    :raises ValueError: If ``value`` is a non-finite float.
    :raises TypeError: If ``value`` has an unsupported type.
    """
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("only finite floats are supported")
        return repr(value)
    if isinstance(value, str):
        return _toml_string(value)
    if isinstance(value, tuple):
        return f"[{', '.join(map(_toml_value, value))}]"
    if isinstance(value, Mapping):
        pairs = (
            f"{key} = {_toml_value(item)}"
            for key, item in value.items()
            if item is not None
        )
        return f"{{{', '.join(pairs)}}}"
    raise TypeError(f"unsupported TOML value type: {type(value).__name__}")


def _toml_key(key: str) -> str:
    """Validate and return a TOML bare key.

    :param key: The key to emit.
    :type key: str
    :returns: ``key`` unchanged.
    :rtype: str
    :raises ValueError: If ``key`` is not a valid bare key.
    """
    if not _BARE_KEY.fullmatch(key):
        raise ValueError(f"not a bare TOML key: {key!r}")
    return key


def _emit_table(
    table: Mapping[str, object], prefix: tuple[str, ...], lines: list[str]
) -> None:
    """Append the TOML lines for ``table`` and its sub-tables to ``lines``.

    Scalars are written under a ``[dotted.prefix]`` header before any
    sub-table. ``None`` values are omitted, because TOML has no null.

    :param table: The table to emit.
    :type table: collections.abc.Mapping[str, object]
    :param prefix: Keys of the enclosing tables; empty for the document root.
    :type prefix: tuple[str, ...]
    :param lines: Output buffer, modified in place.
    :type lines: list[str]
    :side effects: Appends to ``lines``.
    """
    if prefix:
        lines.append(f"[{'.'.join(prefix)}]")
    subtables: list[tuple[str, Mapping[str, object]]] = []
    for key, value in table.items():
        if isinstance(value, Mapping):
            subtables.append((key, value))
        elif value is not None:
            lines.append(f"{_toml_key(key)} = {_toml_value(value)}")
    for key, subtable in subtables:
        _emit_table(subtable, (*prefix, _toml_key(key)), lines)


def _to_toml(document: Mapping[str, object]) -> str:
    """Serialise a nested mapping of scalars to a TOML document.

    The standard library can read TOML but not write it, so this minimal
    writer exists only for the round-trip property tests.

    :param document: Nested mapping whose leaves are ``bool``, ``int``,
        finite ``float``, ``str`` or ``None`` (omitted).
    :type document: collections.abc.Mapping[str, object]
    :returns: The TOML document.
    :rtype: str
    """
    lines: list[str] = []
    _emit_table(document, (), lines)
    return "\n".join(lines) + "\n"


def _without_none(document: Mapping[str, Any]) -> dict[str, Any]:
    """Return a copy of ``document`` with every ``None`` leaf removed.

    :param document: Nested mapping.
    :type document: collections.abc.Mapping[str, Any]
    :returns: What ``tomllib`` should parse from ``_to_toml(document)``.
    :rtype: dict[str, Any]
    """
    result: dict[str, Any] = {}
    for key, value in document.items():
        if isinstance(value, Mapping):
            result[key] = _without_none(value)
        elif value is not None:
            result[key] = (
                [
                    _without_none(item) if isinstance(item, Mapping) else item
                    for item in value
                ]
                if isinstance(value, tuple)
                else value
            )
    return result


# ---------------------------------------------------------------------------
# Hypothesis strategies
# ---------------------------------------------------------------------------

_ANY_TEXT = st.text(
    alphabet=st.characters(exclude_categories=("Cs", "Cc")),
    max_size=10,
)
"""Printable text without surrogates or control characters; may be blank."""

_NON_BLANK_TEXT = st.tuples(
    _ANY_TEXT,
    st.characters(categories=("L", "N", "P", "S")),
    _ANY_TEXT,
).map("".join)
"""Text with at least one letter, digit, punctuation or symbol character.

Those categories are never whitespace, so every value satisfies
:data:`NonBlankStr`; the surrounding text may include whitespace.
"""

_BLANK_TEXT = st.text(alphabet=st.sampled_from(_WHITESPACE), min_size=1, max_size=10)
"""Non-empty text made only of whitespace."""

_SECRET_KEY = st.from_regex(r"[A-Z0-9]{12,20}", fullmatch=True)
"""An unknown TOML key that cannot be a substring of any fixed problem text."""


@st.composite
def _models_data(draw: st.DrawFn) -> dict[str, Any]:
    """Generate a ladder of any length with any prices, and any limit.

    It is in order, and each model has one price.
    """
    price = st.floats(min_value=0.0, max_value=1000.0)
    rung = st.fixed_dictionaries(
        {
            "label": _NON_BLANK_TEXT,
            "model": _NON_BLANK_TEXT,
            "effort": st.sampled_from(["low", "medium", "high", "xhigh", "max"]),
            "input": price,
            "output": price,
            "cache_write": price,
            "cache_write_long": price,
            "cache_read": price,
            "long_prompt": st.none() | st.integers(1, 10_000_000),
            "long_prompt_factor": st.floats(min_value=1.0, max_value=100.0),
        }
    )
    rungs = draw(
        st.lists(rung, min_size=1, max_size=3, unique_by=lambda one: one["model"])
    )
    changes = {
        "ladder": tuple(sorted(rungs, key=lambda one: float(str(one["output"])))),
        "limit_enabled": draw(st.booleans()),
        "monthly_limit_usd": draw(price),
    }
    return {**ModelSettings().model_dump(), **changes}


@st.composite
def valid_settings_data(draw: st.DrawFn) -> dict[str, Any]:
    """Generate a complete settings document that satisfies every constraint.

    Every field is present, including ``voice.model`` (which may be
    ``None``). Claude limits are drawn independently of the task limits,
    because the relation between them is a runtime rule, not a configuration
    constraint.

    :param draw: Hypothesis draw function.
    :type draw: hypothesis.strategies.DrawFn
    :returns: A document shaped like ``VoiSettings.model_dump()``.
    :rtype: dict[str, Any]
    """
    return {
        "orchestration": {
            "max_concurrent_tasks": draw(st.integers(min_value=1, max_value=3)),
            "max_queued_tasks": draw(st.integers(min_value=0, max_value=50)),
            "default_task_timeout_seconds": draw(
                st.integers(min_value=1, max_value=86_400)
            ),
        },
        "agents": {
            "claude": {
                "enabled": draw(st.booleans()),
                "max_concurrent_sessions": draw(st.integers(min_value=1, max_value=2)),
                "attempt_timeout_seconds": draw(
                    st.integers(min_value=1, max_value=86_400)
                ),
                "max_turns": draw(st.integers(min_value=1, max_value=500)),
                "max_budget_usd": draw(st.floats(min_value=0.01, max_value=100.0)),
                "folder": draw(st.none() | _NON_BLANK_TEXT),
                "model": draw(_NON_BLANK_TEXT),
                "auto_apply": tuple(draw(st.lists(_NON_BLANK_TEXT, max_size=3))),
            },
        },
        "voice": {
            "provider": "gemini",
            "model": draw(st.none() | _NON_BLANK_TEXT),
            "inactivity_timeout_seconds": draw(
                st.integers(min_value=1, max_value=3600)
            ),
        },
        "audio": {
            "wake_word": draw(_NON_BLANK_TEXT),
            "wake_enabled": draw(st.booleans()),
            "wake_language": "en_US",
            "wake_word_sensitivity": draw(
                st.floats(
                    min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False
                )
            ),
            "input_device": draw(_NON_BLANK_TEXT),
            "output_device": draw(_NON_BLANK_TEXT),
        },
        "files": {"places": None},
        "research": {"model": draw(_NON_BLANK_TEXT)},
        "browser": BrowserSettings().model_dump(),
        "testing": {"commands": ()},
        "models": draw(_models_data()),
        "notifications": {
            "mode": draw(st.sampled_from(["normal", "silent"])),
            "consolidation_window_seconds": draw(
                st.integers(min_value=0, max_value=60)
            ),
        },
        "logging": {
            "level": draw(st.sampled_from(["DEBUG", "INFO", "WARNING", "ERROR"])),
            "retention_days": draw(st.integers(min_value=1, max_value=3650)),
        },
    }


# ---------------------------------------------------------------------------
# 1. Defaults (R14.3, R05)
# ---------------------------------------------------------------------------


def test_max_config_bytes_is_64_kib() -> None:
    """The configuration size ceiling is exactly 64 KiB."""
    assert MAX_CONFIG_BYTES == 64 * 1024


@pytest.mark.parametrize("section", list(_SECTION_MODELS))
def test_section_defaults_match_specification(section: str) -> None:
    """Each section model built with no arguments equals the specified defaults.

    :param section: Top-level TOML table name.
    :type section: str
    """
    assert _SECTION_MODELS[section]().model_dump() == _DEFAULTS[section]


def test_claude_agent_defaults_match_specification() -> None:
    """``ClaudeAgentSettings()`` equals the ``[agents.claude]`` defaults."""
    assert ClaudeAgentSettings().model_dump() == _DEFAULTS["agents"]["claude"]


def test_claude_agent_is_disabled_by_default() -> None:
    """The unverified executable capability is off unless the user opts in (R13.2)."""
    assert ClaudeAgentSettings().enabled is False


def test_voice_model_is_unset_by_default() -> None:
    """No model ID is pinned before provider access is validated (ADR-06)."""
    assert VoiceSettings().model is None


def test_default_sensitivity_is_a_float() -> None:
    """The default wake-word sensitivity is stored as a ``float``."""
    assert type(AudioSettings().wake_word_sensitivity) is float


def test_root_defaults_match_specification() -> None:
    """``VoiSettings()`` equals the full specified default document."""
    result = VoiSettings()

    assert result.model_dump() == _DEFAULTS
    assert result.agents.claude.enabled is False
    assert result.voice.model is None


def test_root_defaults_use_section_models() -> None:
    """Each attribute of ``VoiSettings()`` is an instance of its section model."""
    result = VoiSettings()

    for section, model in _SECTION_MODELS.items():
        assert isinstance(getattr(result, section), model)
    assert isinstance(result.agents.claude, ClaudeAgentSettings)


# ---------------------------------------------------------------------------
# 2. Field bounds (R05, comp12 section 5)
# ---------------------------------------------------------------------------

_ACCEPTED_BOUNDS = [
    pytest.param(OrchestrationSettings, "max_concurrent_tasks", 1, id="tasks-min-1"),
    pytest.param(OrchestrationSettings, "max_concurrent_tasks", 3, id="tasks-max-3"),
    pytest.param(OrchestrationSettings, "max_queued_tasks", 0, id="queue-min-0"),
    pytest.param(OrchestrationSettings, "max_queued_tasks", 50, id="queue-max-50"),
    pytest.param(
        OrchestrationSettings, "default_task_timeout_seconds", 1, id="budget-min-1"
    ),
    pytest.param(
        ClaudeAgentSettings, "max_concurrent_sessions", 1, id="sessions-min-1"
    ),
    pytest.param(
        ClaudeAgentSettings, "max_concurrent_sessions", 2, id="sessions-max-2"
    ),
    pytest.param(ClaudeAgentSettings, "attempt_timeout_seconds", 1, id="attempt-min-1"),
    pytest.param(ClaudeAgentSettings, "max_turns", 1, id="turns-min-1"),
    pytest.param(ClaudeAgentSettings, "enabled", True, id="enabled-true"),
    pytest.param(VoiceSettings, "model", None, id="model-none"),
    pytest.param(VoiceSettings, "model", "x", id="model-one-char"),
    pytest.param(VoiceSettings, "inactivity_timeout_seconds", 1, id="inactivity-min-1"),
    pytest.param(AudioSettings, "wake_word_sensitivity", 0.0, id="sensitivity-0.0"),
    pytest.param(AudioSettings, "wake_word_sensitivity", 0.5, id="sensitivity-0.5"),
    pytest.param(AudioSettings, "wake_word_sensitivity", 1.0, id="sensitivity-1.0"),
    pytest.param(AudioSettings, "wake_word", "x", id="wake-word-one-char"),
    pytest.param(AudioSettings, "input_device", "x", id="input-one-char"),
    pytest.param(AudioSettings, "output_device", "x", id="output-one-char"),
    pytest.param(
        NotificationSettings, "consolidation_window_seconds", 0, id="window-min-0"
    ),
    pytest.param(LoggingSettings, "retention_days", 1, id="retention-min-1"),
]

_REJECTED_BOUNDS = [
    pytest.param(OrchestrationSettings, "max_concurrent_tasks", 0, id="tasks-0"),
    pytest.param(
        OrchestrationSettings, "max_concurrent_tasks", -1, id="tasks-negative"
    ),
    pytest.param(OrchestrationSettings, "max_concurrent_tasks", 4, id="tasks-4"),
    pytest.param(OrchestrationSettings, "max_queued_tasks", -1, id="queue-negative"),
    pytest.param(OrchestrationSettings, "max_queued_tasks", 51, id="queue-51"),
    pytest.param(
        OrchestrationSettings, "default_task_timeout_seconds", 0, id="budget-0"
    ),
    pytest.param(
        OrchestrationSettings, "default_task_timeout_seconds", -1, id="budget-negative"
    ),
    pytest.param(ClaudeAgentSettings, "max_concurrent_sessions", 0, id="sessions-0"),
    pytest.param(ClaudeAgentSettings, "max_concurrent_sessions", 3, id="sessions-3"),
    pytest.param(ClaudeAgentSettings, "attempt_timeout_seconds", 0, id="attempt-0"),
    pytest.param(ClaudeAgentSettings, "max_turns", 0, id="turns-0"),
    pytest.param(ClaudeAgentSettings, "max_budget_usd", 0.0, id="budget-0"),
    pytest.param(ClaudeAgentSettings, "max_budget_usd", 100.1, id="budget-high"),
    pytest.param(ClaudeAgentSettings, "max_budget_usd", float("nan"), id="budget-nan"),
    pytest.param(ClaudeAgentSettings, "folder", " ", id="folder-blank"),
    pytest.param(VoiceSettings, "model", "", id="model-empty"),
    pytest.param(VoiceSettings, "inactivity_timeout_seconds", 0, id="inactivity-0"),
    pytest.param(
        AudioSettings, "wake_word_sensitivity", -0.01, id="sensitivity-below-0"
    ),
    pytest.param(
        AudioSettings, "wake_word_sensitivity", 1.01, id="sensitivity-above-1"
    ),
    pytest.param(
        AudioSettings, "wake_word_sensitivity", math.nan, id="sensitivity-nan"
    ),
    pytest.param(
        AudioSettings, "wake_word_sensitivity", math.inf, id="sensitivity-inf"
    ),
    pytest.param(
        AudioSettings, "wake_word_sensitivity", -math.inf, id="sensitivity-neg-inf"
    ),
    pytest.param(AudioSettings, "wake_word", "", id="wake-word-empty"),
    pytest.param(AudioSettings, "input_device", "", id="input-empty"),
    pytest.param(AudioSettings, "output_device", "", id="output-empty"),
    pytest.param(
        NotificationSettings, "consolidation_window_seconds", -1, id="window-negative"
    ),
    pytest.param(LoggingSettings, "retention_days", 0, id="retention-0"),
]


@pytest.mark.parametrize(("model", "field", "value"), _ACCEPTED_BOUNDS)
def test_field_accepts_value_within_bounds(
    model: type[BaseModel], field: str, value: object
) -> None:
    """A value at or inside a field's limit is accepted and stored unchanged.

    :param model: The section model under test.
    :type model: type[pydantic.BaseModel]
    :param field: The field name.
    :type field: str
    :param value: A value that satisfies the field constraint.
    :type value: object
    """
    instance = model.model_validate({field: value})

    assert getattr(instance, field) == value


@pytest.mark.parametrize(("model", "field", "value"), _REJECTED_BOUNDS)
def test_field_rejects_value_outside_bounds(
    model: type[BaseModel], field: str, value: object
) -> None:
    """A value just outside a field's limit raises ``ValidationError`` for that field.

    :param model: The section model under test.
    :type model: type[pydantic.BaseModel]
    :param field: The field name.
    :type field: str
    :param value: A value that violates the field constraint.
    :type value: object
    """
    with pytest.raises(ValidationError) as excinfo:
        model.model_validate({field: value})

    assert _locations(excinfo.value) == [(field,)]


_CEILINGS = [
    pytest.param(OrchestrationSettings, "max_concurrent_tasks", 3, id="tasks-3"),
    pytest.param(OrchestrationSettings, "max_queued_tasks", 50, id="queue-50"),
    pytest.param(
        OrchestrationSettings,
        "default_task_timeout_seconds",
        86_400,
        id="budget-86400",
    ),
    pytest.param(ClaudeAgentSettings, "max_concurrent_sessions", 2, id="sessions-2"),
    pytest.param(
        ClaudeAgentSettings, "attempt_timeout_seconds", 86_400, id="attempt-86400"
    ),
    pytest.param(ClaudeAgentSettings, "max_turns", 500, id="turns-500"),
    pytest.param(
        VoiceSettings, "inactivity_timeout_seconds", 3600, id="inactivity-3600"
    ),
    pytest.param(
        NotificationSettings, "consolidation_window_seconds", 60, id="window-60"
    ),
    pytest.param(LoggingSettings, "retention_days", 3650, id="retention-3650"),
]
"""Every upper bound (ADR-21).

The concurrency, queue and session ceilings are MVP capacity limits (R05,
``docs/LLD.md`` section 2); the others only keep values finite and sane.
"""


@pytest.mark.parametrize(("model", "field", "ceiling"), _CEILINGS)
def test_value_at_ceiling_is_accepted(
    model: type[BaseModel], field: str, ceiling: int
) -> None:
    """A value exactly at a field's ceiling is accepted and stored unchanged.

    :param model: The section model under test.
    :type model: type[pydantic.BaseModel]
    :param field: The bounded field.
    :type field: str
    :param ceiling: The field's largest allowed value.
    :type ceiling: int
    """
    assert getattr(model.model_validate({field: ceiling}), field) == ceiling


@pytest.mark.parametrize(("model", "field", "ceiling"), _CEILINGS)
def test_value_one_above_ceiling_reports_the_ceiling(
    model: type[BaseModel], field: str, ceiling: int
) -> None:
    """One more than a ceiling is rejected with Pydantic's ``le`` message.

    The exact message is asserted because ``uv.lock`` pins pydantic 2.14.4.

    :param model: The section model under test.
    :type model: type[pydantic.BaseModel]
    :param field: The bounded field.
    :type field: str
    :param ceiling: The field's largest allowed value.
    :type ceiling: int
    """
    with pytest.raises(ValidationError) as excinfo:
        model.model_validate({field: ceiling + 1})

    errors = excinfo.value.errors()
    assert [(error["loc"], error["type"], error["msg"]) for error in errors] == [
        (
            (field,),
            "less_than_equal",
            f"Input should be less than or equal to {ceiling}",
        )
    ]


@pytest.mark.parametrize(("model", "field", "ceiling"), _CEILINGS)
@given(excess=st.integers(min_value=1, max_value=10**12))
def test_any_value_above_ceiling_is_rejected(
    model: type[BaseModel], field: str, ceiling: int, excess: int
) -> None:
    """Every value above a ceiling is rejected, however large (R05, ADR-21).

    :param model: The section model under test.
    :type model: type[pydantic.BaseModel]
    :param field: The bounded field.
    :type field: str
    :param ceiling: The field's largest allowed value.
    :type ceiling: int
    :param excess: How far above the ceiling the value is.
    :type excess: int
    """
    with pytest.raises(ValidationError) as excinfo:
        model.model_validate({field: ceiling + excess})

    assert _locations(excinfo.value) == [(field,)]


@pytest.mark.parametrize(
    ("model", "field"),
    [
        pytest.param(
            OrchestrationSettings, "default_task_timeout_seconds", id="budget"
        ),
        pytest.param(ClaudeAgentSettings, "attempt_timeout_seconds", id="attempt"),
        pytest.param(LoggingSettings, "retention_days", id="retention"),
    ],
)
def test_huge_integer_is_rejected(model: type[BaseModel], field: str) -> None:
    """A 4,000-digit integer, which TOML can carry, is rejected by its ceiling.

    Before ADR-21 such a timeout loaded and later overflowed float
    conversion, and ``retention_days = 999999999999`` overflowed
    :class:`datetime.timedelta` (review 2 evidence, D-025).

    :param model: The section model under test.
    :type model: type[pydantic.BaseModel]
    :param field: A field that previously had no ceiling.
    :type field: str
    """
    with pytest.raises(ValidationError) as excinfo:
        model.model_validate({field: int(_HUGE_INTEGER)})

    assert [error["type"] for error in excinfo.value.errors()] == ["less_than_equal"]


# ---------------------------------------------------------------------------
# 3. Non-blank strings (comp12 section 5, D-021 item 6)
# ---------------------------------------------------------------------------

_BLANK_VALUES = [
    pytest.param("", "string_too_short", id="empty"),
    pytest.param(" ", "string_pattern_mismatch", id="space"),
    pytest.param("   ", "string_pattern_mismatch", id="spaces"),
    pytest.param("\t", "string_pattern_mismatch", id="tab"),
    pytest.param("\n", "string_pattern_mismatch", id="newline"),
    pytest.param(" \t\r\n ", "string_pattern_mismatch", id="mixed"),
    pytest.param("\u00a0", "string_pattern_mismatch", id="no-break-space"),
    pytest.param("\u3000", "string_pattern_mismatch", id="ideographic-space"),
]

_PADDED_VALUES = [
    pytest.param(" Hey Voi", id="leading"),
    pytest.param("Hey Voi ", id="trailing"),
    pytest.param("\tx\n", id="tab-newline"),
    pytest.param("\u3000x\u3000", id="ideographic"),
]


@pytest.mark.parametrize(("value", "error_type"), _BLANK_VALUES)
def test_non_blank_str_rejects_blank_value(value: str, error_type: str) -> None:
    """:data:`NonBlankStr` rejects empty and whitespace-only strings.

    :param value: An empty or whitespace-only string.
    :type value: str
    :param error_type: The Pydantic error type expected for ``value``.
    :type error_type: str
    """
    with pytest.raises(ValidationError) as excinfo:
        TypeAdapter(NonBlankStr).validate_python(value)

    assert [error["type"] for error in excinfo.value.errors()] == [error_type]


@pytest.mark.parametrize("value", _PADDED_VALUES)
def test_non_blank_str_keeps_value_unchanged(value: str) -> None:
    """:data:`NonBlankStr` accepts content with surrounding whitespace, untrimmed.

    :param value: A string with content and surrounding whitespace.
    :type value: str
    """
    assert TypeAdapter(NonBlankStr).validate_python(value) == value


@pytest.mark.parametrize(("model", "field"), _STRING_FIELDS)
@pytest.mark.parametrize(("value", "error_type"), _BLANK_VALUES)
def test_string_field_rejects_blank_value(
    model: type[BaseModel], field: str, value: str, error_type: str
) -> None:
    """Every free-text field rejects empty and whitespace-only strings.

    :param model: The section model under test.
    :type model: type[pydantic.BaseModel]
    :param field: The string field.
    :type field: str
    :param value: An empty or whitespace-only string.
    :type value: str
    :param error_type: The Pydantic error type expected for ``value``.
    :type error_type: str
    """
    with pytest.raises(ValidationError) as excinfo:
        model.model_validate({field: value})

    errors = excinfo.value.errors()
    assert [error["loc"] for error in errors] == [(field,)]
    assert [error["type"] for error in errors] == [error_type]


@pytest.mark.parametrize(("model", "field"), _STRING_FIELDS)
@pytest.mark.parametrize("value", _PADDED_VALUES)
def test_string_field_keeps_surrounding_whitespace(
    model: type[BaseModel], field: str, value: str
) -> None:
    """Every free-text field stores a value with surrounding whitespace unchanged.

    :param model: The section model under test.
    :type model: type[pydantic.BaseModel]
    :param field: The string field.
    :type field: str
    :param value: A string with content and surrounding whitespace.
    :type value: str
    """
    assert getattr(model.model_validate({field: value}), field) == value


@pytest.mark.parametrize(("model", "field"), _STRING_FIELDS)
@given(value=_BLANK_TEXT)
def test_any_whitespace_only_string_is_rejected(
    model: type[BaseModel], field: str, value: str
) -> None:
    """Any non-empty whitespace-only string is rejected by every free-text field.

    :param model: The section model under test.
    :type model: type[pydantic.BaseModel]
    :param field: The string field.
    :type field: str
    :param value: Generated whitespace-only text.
    :type value: str
    """
    with pytest.raises(ValidationError) as excinfo:
        model.model_validate({field: value})

    assert [error["type"] for error in excinfo.value.errors()] == [
        "string_pattern_mismatch"
    ]


def test_blank_string_message_shows_pattern_not_input() -> None:
    """The Pydantic message for a blank string names the pattern, not the input."""
    with pytest.raises(ValidationError) as excinfo:
        AudioSettings.model_validate({"wake_word": "\u3000\u3000"})

    messages = [error["msg"] for error in excinfo.value.errors()]
    assert messages == [_PATTERN_MESSAGE]


# ---------------------------------------------------------------------------
# 4. Strict typing (comp12 section 5)
# ---------------------------------------------------------------------------

_WRONG_TYPES = [
    pytest.param(OrchestrationSettings, "max_concurrent_tasks", "3", id="int-from-str"),
    pytest.param(
        OrchestrationSettings, "max_concurrent_tasks", True, id="int-from-bool"
    ),
    pytest.param(
        OrchestrationSettings, "max_concurrent_tasks", 3.0, id="int-from-float"
    ),
    pytest.param(
        OrchestrationSettings,
        "default_task_timeout_seconds",
        1800.5,
        id="int-from-frac",
    ),
    pytest.param(OrchestrationSettings, "max_queued_tasks", None, id="int-from-none"),
    pytest.param(ClaudeAgentSettings, "max_turns", False, id="turns-from-bool"),
    pytest.param(ClaudeAgentSettings, "enabled", "true", id="bool-from-str"),
    pytest.param(ClaudeAgentSettings, "enabled", 1, id="bool-from-int"),
    pytest.param(AudioSettings, "wake_word_sensitivity", True, id="float-from-bool"),
    pytest.param(AudioSettings, "wake_word_sensitivity", "0.5", id="float-from-str"),
    pytest.param(AudioSettings, "wake_word", 5, id="str-from-int"),
    pytest.param(AudioSettings, "input_device", 1.5, id="str-from-float"),
    pytest.param(VoiceSettings, "model", 5, id="model-from-int"),
    pytest.param(
        NotificationSettings,
        "consolidation_window_seconds",
        5.0,
        id="window-from-float",
    ),
]


@pytest.mark.parametrize(("model", "field", "value"), _WRONG_TYPES)
def test_field_rejects_wrong_type_without_coercion(
    model: type[BaseModel], field: str, value: object
) -> None:
    """Strict mode rejects values of the wrong type instead of coercing them.

    :param model: The section model under test.
    :type model: type[pydantic.BaseModel]
    :param field: The field name.
    :type field: str
    :param value: A value of the wrong type, including ``bool`` for numbers.
    :type value: object
    """
    with pytest.raises(ValidationError) as excinfo:
        model.model_validate({field: value})

    assert _locations(excinfo.value) == [(field,)]


@pytest.mark.parametrize(("value", "expected"), [(0, 0.0), (1, 1.0)])
def test_sensitivity_accepts_int_and_stores_float(value: int, expected: float) -> None:
    """An integer sensitivity is accepted and stored as a ``float``.

    :param value: Integer input, as TOML would produce for ``0`` or ``1``.
    :type value: int
    :param expected: The stored float.
    :type expected: float
    """
    result = AudioSettings.model_validate({"wake_word_sensitivity": value})

    assert result.wake_word_sensitivity == expected
    assert type(result.wake_word_sensitivity) is float


@pytest.mark.parametrize("value", [3, "orchestration", [1, 2], True], ids=repr)
def test_section_rejects_non_table_value(value: object) -> None:
    """A top-level section given a scalar or array instead of a table is rejected.

    :param value: A non-mapping value for the ``orchestration`` section.
    :type value: object
    """
    with pytest.raises(ValidationError) as excinfo:
        VoiSettings.model_validate({"orchestration": value})

    assert _locations(excinfo.value) == [("orchestration",)]


def test_load_settings_accepts_integer_sensitivity_from_toml(tmp_path: Path) -> None:
    """A TOML integer sensitivity loads as a ``float`` through :func:`load_settings`.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    """
    path = _write(tmp_path / "config.toml", "[audio]\nwake_word_sensitivity = 1\n")

    result = load_settings(path)

    assert result.audio.wake_word_sensitivity == 1.0
    assert type(result.audio.wake_word_sensitivity) is float


# ---------------------------------------------------------------------------
# 5. Literal fields (comp12 section 5)
# ---------------------------------------------------------------------------

_REJECTED_LITERALS = [
    pytest.param(VoiceSettings, "provider", "openai", id="provider-openai"),
    pytest.param(VoiceSettings, "provider", "Gemini", id="provider-wrong-case"),
    pytest.param(VoiceSettings, "provider", "", id="provider-empty"),
    pytest.param(NotificationSettings, "mode", "loud", id="mode-loud"),
    pytest.param(NotificationSettings, "mode", "Silent", id="mode-wrong-case"),
    pytest.param(LoggingSettings, "level", "TRACE", id="level-trace"),
    pytest.param(LoggingSettings, "level", "info", id="level-lowercase"),
    pytest.param(LoggingSettings, "level", "CRITICAL", id="level-critical"),
]

_ACCEPTED_LITERALS = [
    pytest.param(VoiceSettings, "provider", "gemini", id="provider-gemini"),
    pytest.param(NotificationSettings, "mode", "normal", id="mode-normal"),
    pytest.param(NotificationSettings, "mode", "silent", id="mode-silent"),
    pytest.param(LoggingSettings, "level", "DEBUG", id="level-debug"),
    pytest.param(LoggingSettings, "level", "INFO", id="level-info"),
    pytest.param(LoggingSettings, "level", "WARNING", id="level-warning"),
    pytest.param(LoggingSettings, "level", "ERROR", id="level-error"),
]


@pytest.mark.parametrize(("model", "field", "value"), _REJECTED_LITERALS)
def test_literal_field_rejects_unlisted_value(
    model: type[BaseModel], field: str, value: str
) -> None:
    """A literal field rejects any value outside its exact, case-sensitive set.

    :param model: The section model under test.
    :type model: type[pydantic.BaseModel]
    :param field: The literal field name.
    :type field: str
    :param value: A value that is not one of the allowed literals.
    :type value: str
    """
    with pytest.raises(ValidationError) as excinfo:
        model.model_validate({field: value})

    assert _locations(excinfo.value) == [(field,)]


@pytest.mark.parametrize(("model", "field", "value"), _ACCEPTED_LITERALS)
def test_literal_field_accepts_listed_value(
    model: type[BaseModel], field: str, value: str
) -> None:
    """A literal field accepts each of its allowed values.

    :param model: The section model under test.
    :type model: type[pydantic.BaseModel]
    :param field: The literal field name.
    :type field: str
    :param value: One of the allowed literals.
    :type value: str
    """
    assert getattr(model.model_validate({field: value}), field) == value


# ---------------------------------------------------------------------------
# 6. Unknown keys (comp12 section 5, R13.3, R13.4)
# ---------------------------------------------------------------------------

_UNKNOWN_KEYS = [
    pytest.param({"api_key": "x"}, ("api_key",), id="root-api-key"),
    pytest.param(
        {"allow_arbitrary_shell": True}, ("allow_arbitrary_shell",), id="root-shell"
    ),
    pytest.param(
        {"allow_privileged_operations": True},
        ("allow_privileged_operations",),
        id="root-privileged",
    ),
    pytest.param(
        {"application": {"environment": "production"}}, ("application",), id="root-app"
    ),
    pytest.param({"orchestraton": {}}, ("orchestraton",), id="root-typo-section"),
    pytest.param(
        {"orchestration": {"max_concurent_tasks": 3}},
        ("orchestration", "max_concurent_tasks"),
        id="section-typo",
    ),
    pytest.param(
        {"voice": {"api_key": "x"}}, ("voice", "api_key"), id="section-api-key"
    ),
    pytest.param(
        {"orchestration": {"allow_arbitrary_shell": True}},
        ("orchestration", "allow_arbitrary_shell"),
        id="section-shell",
    ),
    pytest.param(
        {"agents": {"claude": {"allow_privileged_operations": True}}},
        ("agents", "claude", "allow_privileged_operations"),
        id="claude-privileged",
    ),
    pytest.param(
        {"agents": {"claude": {"api_key": "x"}}},
        ("agents", "claude", "api_key"),
        id="claude-api-key",
    ),
    pytest.param(
        {"agents": {"claude": {"max_turn": 5}}},
        ("agents", "claude", "max_turn"),
        id="claude-typo",
    ),
    pytest.param(
        {"agents": {"codex": {}}}, ("agents", "codex"), id="agents-unknown-agent"
    ),
]


@pytest.mark.parametrize(("data", "expected_location"), _UNKNOWN_KEYS)
def test_unknown_key_is_rejected(
    data: dict[str, Any], expected_location: tuple[str, ...]
) -> None:
    """Unknown keys, including credential and security-like keys, are rejected.

    :param data: Settings input containing one unknown key.
    :type data: dict[str, Any]
    :param expected_location: The Pydantic location of the unknown key.
    :type expected_location: tuple[str, ...]
    """
    with pytest.raises(ValidationError) as excinfo:
        VoiSettings.model_validate(data)

    errors = excinfo.value.errors()
    assert [error["loc"] for error in errors] == [expected_location]
    assert errors[0]["type"] == "extra_forbidden"


@pytest.mark.parametrize(
    ("content", "expected_problem"),
    [
        pytest.param('api_key = "x"\n', f"settings: {_UNKNOWN_KEY}", id="root-api-key"),
        pytest.param(
            "allow_privileged_operations = true\n",
            f"settings: {_UNKNOWN_KEY}",
            id="root-privileged",
        ),
        pytest.param(
            '[application]\nenvironment = "production"\n',
            f"settings: {_UNKNOWN_KEY}",
            id="root-app",
        ),
        pytest.param(
            "[orchestration]\nmax_concurent_tasks = 3\n",
            f"orchestration: {_UNKNOWN_KEY}",
            id="section-typo",
        ),
        pytest.param(
            "[agents.claude]\nallow_arbitrary_shell = true\n",
            f"agents.claude: {_UNKNOWN_KEY}",
            id="claude-shell",
        ),
        pytest.param("[agents.codex]\n", f"agents: {_UNKNOWN_KEY}", id="agents-codex"),
    ],
)
def test_load_settings_reports_unknown_key_by_parent_table(
    tmp_path: Path, content: str, expected_problem: str
) -> None:
    """:func:`load_settings` names only the parent table of an unknown key.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    :param content: TOML containing one unknown key.
    :type content: str
    :param expected_problem: The exact sanitized problem.
    :type expected_problem: str
    """
    path = _write(tmp_path / "config.toml", content)

    error = _load_error(path)

    assert error.problems == (expected_problem,)


# ---------------------------------------------------------------------------
# 7. Immutability (comp12 section 5)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("model", "field", "value"),
    [
        pytest.param(
            OrchestrationSettings, "max_concurrent_tasks", 2, id="orchestration"
        ),
        pytest.param(ClaudeAgentSettings, "enabled", True, id="claude"),
        pytest.param(VoiceSettings, "model", "x", id="voice"),
        pytest.param(AudioSettings, "wake_word", "Hey Other", id="audio"),
        pytest.param(NotificationSettings, "mode", "silent", id="notifications"),
        pytest.param(LoggingSettings, "level", "DEBUG", id="logging"),
    ],
)
def test_section_is_frozen(model: type[BaseModel], field: str, value: object) -> None:
    """Assigning to a section field raises ``ValidationError`` and keeps the old value.

    :param model: The section model under test.
    :type model: type[pydantic.BaseModel]
    :param field: The field to assign.
    :type field: str
    :param value: A valid replacement value.
    :type value: object
    """
    instance = model()
    original = getattr(instance, field)

    with pytest.raises(ValidationError) as excinfo:
        setattr(instance, field, value)

    assert excinfo.value.errors()[0]["type"] == "frozen_instance"
    assert getattr(instance, field) == original


@pytest.mark.parametrize(
    ("field", "replacement"),
    [
        pytest.param(
            "orchestration",
            OrchestrationSettings(max_concurrent_tasks=1),
            id="orchestration",
        ),
        pytest.param("logging", LoggingSettings(level="DEBUG"), id="logging"),
    ],
)
def test_root_is_frozen(field: str, replacement: BaseModel) -> None:
    """Assigning a section on ``VoiSettings`` raises ``ValidationError``.

    :param field: The root attribute to assign.
    :type field: str
    :param replacement: A valid replacement section.
    :type replacement: pydantic.BaseModel
    """
    result = VoiSettings()

    with pytest.raises(ValidationError) as excinfo:
        setattr(result, field, replacement)

    assert excinfo.value.errors()[0]["type"] == "frozen_instance"
    assert getattr(result, field) == _SECTION_MODELS[field]()


def test_nested_claude_settings_are_frozen_through_root() -> None:
    """``VoiSettings().agents.claude`` cannot be modified after loading."""
    claude = VoiSettings().agents.claude
    field = "enabled"

    with pytest.raises(ValidationError):
        setattr(claude, field, True)

    assert claude.enabled is False


@pytest.mark.parametrize("model", list(_SECTION_MODELS.values()))
def test_equal_sections_hash_equally(model: type[BaseModel]) -> None:
    """Frozen sections are hashable, and equal instances share a hash.

    :param model: The section model under test.
    :type model: type[pydantic.BaseModel]
    """
    assert hash(model()) == hash(model())


# ---------------------------------------------------------------------------
# 8. No cross-field validation (R05, D-013)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("content", "overrides"),
    [
        pytest.param(
            "[orchestration]\nmax_concurrent_tasks = 1\n",
            {"orchestration": {"max_concurrent_tasks": 1}},
            id="tasks-1-alone",
        ),
        pytest.param(
            "[orchestration]\ndefault_task_timeout_seconds = 600\n",
            {"orchestration": {"default_task_timeout_seconds": 600}},
            id="budget-600-alone",
        ),
    ],
)
def test_lowering_one_limit_alone_loads(
    tmp_path: Path, content: str, overrides: dict[str, dict[str, Any]]
) -> None:
    """Lowering a task limit below a related Claude default still loads.

    The default Claude session limit (2) exceeds one task slot, and the
    default attempt ceiling (900 s) exceeds a 600 s task budget; both
    relations are runtime rules, not configuration errors.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    :param content: TOML that lowers one limit.
    :type content: str
    :param overrides: The expected change from the defaults.
    :type overrides: dict[str, dict[str, Any]]
    """
    path = _write(tmp_path / "config.toml", content)

    assert load_settings(path).model_dump() == _with_overrides(overrides)


def test_sessions_above_task_slots_are_accepted() -> None:
    """More Claude sessions than task slots is accepted by configuration."""
    result = VoiSettings.model_validate(
        {
            "orchestration": {"max_concurrent_tasks": 1},
            "agents": {"claude": {"max_concurrent_sessions": 2}},
        }
    )

    assert result.orchestration.max_concurrent_tasks == 1
    assert result.agents.claude.max_concurrent_sessions == 2


def test_attempt_timeout_above_task_budget_is_accepted() -> None:
    """A Claude attempt ceiling longer than the task budget is accepted."""
    result = VoiSettings.model_validate(
        {
            "orchestration": {"default_task_timeout_seconds": 60},
            "agents": {"claude": {"attempt_timeout_seconds": 3600}},
        }
    )

    assert result.orchestration.default_task_timeout_seconds == 60
    assert result.agents.claude.attempt_timeout_seconds == 3600


@given(
    tasks=st.integers(min_value=1, max_value=3),
    sessions=st.integers(min_value=1, max_value=2),
    budget=st.integers(min_value=1, max_value=86_400),
    attempt=st.integers(min_value=1, max_value=86_400),
)
def test_any_in_bounds_limit_combination_is_accepted(
    tasks: int, sessions: int, budget: int, attempt: int
) -> None:
    """Any combination of individually valid limits validates.

    :param tasks: Task slots.
    :type tasks: int
    :param sessions: Claude session limit.
    :type sessions: int
    :param budget: Task time budget in seconds.
    :type budget: int
    :param attempt: Claude attempt ceiling in seconds.
    :type attempt: int
    """
    result = VoiSettings.model_validate(
        {
            "orchestration": {
                "max_concurrent_tasks": tasks,
                "default_task_timeout_seconds": budget,
            },
            "agents": {
                "claude": {
                    "max_concurrent_sessions": sessions,
                    "attempt_timeout_seconds": attempt,
                }
            },
        }
    )

    assert result.orchestration.max_concurrent_tasks == tasks
    assert result.agents.claude.max_concurrent_sessions == sessions
    assert result.orchestration.default_task_timeout_seconds == budget
    assert result.agents.claude.attempt_timeout_seconds == attempt


# ---------------------------------------------------------------------------
# 9. ConfigError (R14.3, R13.4)
# ---------------------------------------------------------------------------

_ERROR_PATH = Path("/nonexistent/voi/config.toml")
"""A path used only as a value; no test touches it on disk."""


def test_config_error_is_an_exception() -> None:
    """``ConfigError`` is an ordinary ``Exception`` subclass."""
    assert issubclass(ConfigError, Exception)


def test_config_error_stores_path_and_problems() -> None:
    """The constructor stores the path and a tuple of the given problems."""
    problems = ["orchestration.max_concurrent_tasks: bad", "logging.level: bad"]

    error = ConfigError(_ERROR_PATH, problems)

    assert error.path == _ERROR_PATH
    assert error.problems == tuple(problems)
    assert isinstance(error.problems, tuple)


def test_config_error_accepts_tuple_problems() -> None:
    """Any sequence of problems is accepted, including a tuple."""
    error = ConfigError(_ERROR_PATH, ("audio.wake_word: bad",))

    assert error.problems == ("audio.wake_word: bad",)


def test_config_error_problems_are_a_defensive_copy() -> None:
    """Changing the caller's list after construction does not change the error."""
    problems = ["voice.model: bad"]
    error = ConfigError(_ERROR_PATH, problems)

    problems.append("logging.level: bad")
    problems[0] = "changed"

    assert error.problems == ("voice.model: bad",)


@pytest.mark.parametrize("problems", [[], ()], ids=["empty-list", "empty-tuple"])
def test_config_error_rejects_empty_problems(
    problems: list[str] | tuple[str, ...],
) -> None:
    """An error with no stated problem cannot be diagnosed, so it is refused.

    :param problems: An empty sequence.
    :type problems: list[str] | tuple[str, ...]
    """
    with pytest.raises(ValueError, match=r"."):
        ConfigError(_ERROR_PATH, problems)


def test_config_error_str_names_path_and_every_problem() -> None:
    """``str(error)`` includes the path and each problem, in both problem forms."""
    problems = [
        "orchestration.max_concurrent_tasks: Input should be less than or equal to 3",
        f"voice: {_UNKNOWN_KEY}",
        _syntax_at(2, 9),
    ]

    rendered = str(ConfigError(_ERROR_PATH, problems))

    assert str(_ERROR_PATH) in rendered
    for problem in problems:
        assert problem in rendered


def test_config_error_can_be_raised_and_caught() -> None:
    """A constructed ``ConfigError`` behaves as a normal raisable exception."""
    with pytest.raises(ConfigError) as excinfo:
        raise ConfigError(_ERROR_PATH, ["voice: bad"])

    assert excinfo.value.path == _ERROR_PATH


def test_config_error_str_has_one_problem_per_line() -> None:
    """``str(error)`` is a header naming the path, then one problem per line."""
    rendered = str(ConfigError(Path("/x/config.toml"), ["voice: a", "logging: b"]))

    assert rendered == (
        "invalid configuration file /x/config.toml:\n  - voice: a\n  - logging: b"
    )


def test_config_error_args_are_path_and_problems() -> None:
    """``args`` is ``(path, problems)``, which pickling and copying rely on."""
    error = ConfigError(_ERROR_PATH, ["voice: a", "logging: b"])

    assert error.args == (_ERROR_PATH, ("voice: a", "logging: b"))


def _pickle_round_trip(error: ConfigError, protocol: int) -> ConfigError:
    """Pickle and unpickle ``error`` with ``protocol``.

    Unpickling data this test produced itself is safe; nothing untrusted is
    loaded.

    :param error: The error to round-trip.
    :type error: ConfigError
    :param protocol: The pickle protocol number.
    :type protocol: int
    :returns: The unpickled copy.
    :rtype: ConfigError
    """
    clone = pickle.loads(pickle.dumps(error, protocol=protocol))  # noqa: S301
    assert isinstance(clone, ConfigError)
    return clone


_DUPLICATORS: list[Any] = [
    pytest.param(copy.copy, id="copy"),
    pytest.param(copy.deepcopy, id="deepcopy"),
    *[
        pytest.param(
            lambda error, protocol=protocol: _pickle_round_trip(error, protocol),
            id=f"pickle-protocol-{protocol}",
        )
        for protocol in range(pickle.HIGHEST_PROTOCOL + 1)
    ],
]
"""Every way of duplicating an exception that the contract covers."""


@pytest.mark.parametrize("duplicate", _DUPLICATORS)
def test_config_error_survives_copy_and_pickle(
    duplicate: Callable[[ConfigError], ConfigError],
) -> None:
    """Copying or pickling preserves ``path``, ``problems``, ``args`` and ``str()``.

    :param duplicate: Produces an independent copy of the error.
    :type duplicate: collections.abc.Callable[[ConfigError], ConfigError]
    """
    error = ConfigError(_ERROR_PATH, ["voice: a", _syntax_at(2, 9)])

    clone = duplicate(error)

    assert type(clone) is ConfigError
    assert clone is not error
    assert clone.path == error.path
    assert clone.problems == error.problems
    assert isinstance(clone.problems, tuple)
    assert clone.args == error.args
    assert str(clone) == str(error)


def test_config_error_from_load_settings_survives_pickle(tmp_path: Path) -> None:
    """An error raised by :func:`load_settings` can cross a process boundary.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    """
    path = _write(tmp_path / "config.toml", "[logging]\nretention_days = 0\n")
    error = _load_error(path)

    clone = _pickle_round_trip(error, pickle.HIGHEST_PROTOCOL)

    assert clone.path == path
    assert clone.problems == error.problems
    assert str(clone) == str(error)


# ---------------------------------------------------------------------------
# 10. default_config_path (R14.3)
# ---------------------------------------------------------------------------


def test_default_config_path_is_under_application_support(tmp_path: Path) -> None:
    """The path is ``home/Library/Application Support/Voi/config.toml``.

    :param tmp_path: Stand-in home directory.
    :type tmp_path: pathlib.Path
    """
    assert default_config_path(tmp_path) == (
        tmp_path / "Library" / "Application Support" / "Voi" / "config.toml"
    )


def test_default_config_path_creates_nothing(tmp_path: Path) -> None:
    """Computing the path does not create any directory or file.

    :param tmp_path: Stand-in home directory.
    :type tmp_path: pathlib.Path
    """
    result = default_config_path(tmp_path)

    assert list(tmp_path.iterdir()) == []
    assert not result.exists()


def test_default_config_path_accepts_nonexistent_home(tmp_path: Path) -> None:
    """A home directory that does not exist still yields the path, and stays absent.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    """
    home = tmp_path / "absent-home"

    result = default_config_path(home)

    assert result == home / "Library" / "Application Support" / "Voi" / "config.toml"
    assert not home.exists()


def test_default_config_path_does_not_resolve_relative_home() -> None:
    """The function joins path segments only; a relative home stays relative."""
    home = Path("relative-home")

    assert default_config_path(home) == Path(
        "relative-home/Library/Application Support/Voi/config.toml"
    )


# ---------------------------------------------------------------------------
# 11. _read_config_bytes (comp12 section 5, D-021 items 2 and 3)
# ---------------------------------------------------------------------------

_READ_FAILURE_CASES: list[tuple[str, _Builder, str]] = [
    ("directory", _make_directory, _NOT_REGULAR),
    ("symlink-to-directory", _make_symlink_to_directory, _NOT_REGULAR),
    ("symlink-to-device", _make_symlink_to_device, _NOT_REGULAR),
    ("broken-symlink", _make_broken_symlink, _BROKEN_LINK),
    ("broken-parent-link", _make_broken_parent_link, _BROKEN_PARENT),
    ("broken-ancestor-link", _make_broken_ancestor_link, _BROKEN_PARENT),
    ("symlink-loop", _make_symlink_loop, _UNREADABLE),
    ("parent-is-file", _make_path_under_file, _PARENT_NOT_DIRECTORY),
    ("max+1", _content(_padded_config(MAX_CONFIG_BYTES + 1)), _TOO_LARGE),
    ("4x-max", _content(_padded_config(4 * MAX_CONFIG_BYTES)), _TOO_LARGE),
]
"""Entries that exist but are not a readable regular file within the limit."""

_READ_FAILURES = [
    pytest.param(builder, problem, id=case_id)
    for case_id, builder, problem in _READ_FAILURE_CASES
]


@pytest.mark.parametrize(
    "relative",
    [
        pytest.param(Path("config.toml"), id="missing-file"),
        pytest.param(
            Path("Library/Application Support/Voi/config.toml"), id="missing-parents"
        ),
    ],
)
def test_read_config_bytes_returns_none_without_directory_entry(
    tmp_path: Path, relative: Path
) -> None:
    """No directory entry at the path, including missing parents, gives ``None``.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    :param relative: Path below ``tmp_path`` that does not exist.
    :type relative: pathlib.Path
    """
    assert _read_config_bytes(tmp_path / relative) is None
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(b"", id="empty"),
        pytest.param(b'[logging]\nlevel = "DEBUG"\n', id="small"),
        pytest.param(b"\xff\xfe not utf-8", id="undecoded-bytes"),
        pytest.param(_padded_config(MAX_CONFIG_BYTES), id="exactly-max"),
    ],
)
def test_read_config_bytes_returns_exact_content(
    tmp_path: Path, content: bytes
) -> None:
    """A regular file up to the limit is returned byte for byte, undecoded.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    :param content: File content no larger than :data:`MAX_CONFIG_BYTES`.
    :type content: bytes
    """
    path = tmp_path / "config.toml"
    path.write_bytes(content)

    assert _read_config_bytes(path) == content


def test_read_config_bytes_follows_symlink_to_regular_file(tmp_path: Path) -> None:
    """A symbolic link to a regular file is read through (D-021 item 2).

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    """
    target = tmp_path / "real.toml"
    target.write_bytes(b"[logging]\nretention_days = 7\n")
    link = tmp_path / "config.toml"
    link.symlink_to(target)

    assert _read_config_bytes(link) == b"[logging]\nretention_days = 7\n"


@pytest.mark.parametrize(
    "relative",
    [
        pytest.param(Path("config.toml"), id="file-missing"),
        pytest.param(Path("Voi/config.toml"), id="directory-missing"),
    ],
)
def test_read_config_bytes_returns_none_under_valid_parent_link(
    tmp_path: Path, relative: Path
) -> None:
    """A parent link to a real directory does not count as a broken link.

    Only a dangling ancestor link fails closed; a missing file below a
    working link is an ordinary first run.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    :param relative: Missing path below the linked directory.
    :type relative: pathlib.Path
    """
    target = tmp_path / "real-support"
    target.mkdir()
    link = tmp_path / "Support"
    link.symlink_to(target)

    assert _read_config_bytes(link / relative) is None
    assert list(target.iterdir()) == []


@pytest.mark.parametrize(("builder", "problem"), _READ_FAILURES)
def test_read_config_bytes_rejects_unusable_entry(
    tmp_path: Path, builder: _Builder, problem: str
) -> None:
    """An entry that exists but is not a usable file raises one fixed problem.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    :param builder: Creates the case and returns its path.
    :type builder: collections.abc.Callable[[pathlib.Path], pathlib.Path]
    :param problem: The exact expected problem.
    :type problem: str
    """
    path = builder(tmp_path)

    with pytest.raises(ConfigError) as excinfo:
        _read_config_bytes(path)

    assert excinfo.value.path == path
    assert excinfo.value.problems == (problem,)
    _assert_not_chained(excinfo.value)


def test_read_config_bytes_rejects_fifo_without_blocking(tmp_path: Path) -> None:
    """A named pipe with no writer is rejected instead of blocking the open.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    """
    path = _make_fifo(tmp_path)

    error = _config_error_with_hang_guard(_read_config_bytes, path)

    assert error.path == path
    assert error.problems == (_NOT_REGULAR,)
    _assert_not_chained(error)


@pytest.mark.skipif(
    os.geteuid() == 0, reason="root can read files regardless of mode bits"
)
def test_read_config_bytes_rejects_unreadable_file(tmp_path: Path) -> None:
    """A file without read permission raises the fixed unreadable problem.

    The problem never includes the :class:`PermissionError` text, which
    would repeat the path and system detail.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    """
    path = _write(tmp_path / "config.toml", "[logging]\nlevel = 'DEBUG'\n")
    path.chmod(0o000)
    try:
        with pytest.raises(ConfigError) as excinfo:
            _read_config_bytes(path)
    finally:
        path.chmod(0o600)

    assert excinfo.value.problems == (_UNREADABLE,)
    _assert_not_chained(excinfo.value)


@pytest.mark.parametrize(
    "builder",
    [
        pytest.param(_content(b"[logging]\n"), id="regular"),
        pytest.param(_content(_padded_config(MAX_CONFIG_BYTES + 1)), id="oversized"),
        pytest.param(_make_directory, id="directory"),
        pytest.param(_make_symlink_to_device, id="device"),
    ],
)
def test_read_config_bytes_opens_non_blocking_and_always_closes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, builder: _Builder
) -> None:
    """The path is opened non-blocking and close-on-exec, and always closed.

    ``os.open`` is observed, not replaced: the real call still runs. The
    test checks that a descriptor was opened, that it carried
    ``O_NONBLOCK`` and ``O_CLOEXEC``, and that it is closed afterwards,
    whether the read succeeded or raised :class:`ConfigError`.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    :param monkeypatch: pytest's monkeypatch fixture.
    :type monkeypatch: pytest.MonkeyPatch
    :param builder: Creates the case and returns its path.
    :type builder: collections.abc.Callable[[pathlib.Path], pathlib.Path]
    """
    path = builder(tmp_path)

    with _recording_os_open(monkeypatch) as calls, contextlib.suppress(ConfigError):
        _read_config_bytes(path)

    assert calls, "expected the configuration path to be opened with os.open"
    for descriptor, flags in calls:
        assert flags & os.O_NONBLOCK
        assert flags & os.O_CLOEXEC
        _assert_descriptor_closed(descriptor)


@pytest.mark.parametrize(
    ("name", "fail_on", "chunk"),
    [
        pytest.param("fstat", 1, None, id="fstat"),
        pytest.param("read", 1, None, id="first-read"),
        pytest.param("read", 2, 3, id="read-after-partial-data"),
    ],
)
def test_read_config_bytes_closes_descriptor_when_io_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    fail_on: int,
    chunk: int | None,
) -> None:
    """An :class:`OSError` from ``os.fstat`` or ``os.read`` is reported and the
    descriptor is still closed.

    The injected error's message is the canary secret, so the test also
    proves that :class:`OSError` text never reaches the problem.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    :param monkeypatch: pytest's monkeypatch fixture (for ``os.open``).
    :type monkeypatch: pytest.MonkeyPatch
    :param name: The ``os`` function that fails.
    :type name: str
    :param fail_on: 1-based number of the failing call.
    :type fail_on: int
    :param chunk: Bytes returned per read before the failure, if capped.
    :type chunk: int | None
    """
    path = _write(tmp_path / "config.toml", '[logging]\nlevel = "DEBUG"\n')

    with (
        _recording_os_open(monkeypatch) as calls,
        _failing_os_call(name, fail_on, chunk),
        pytest.raises(ConfigError) as excinfo,
    ):
        _read_config_bytes(path)

    assert excinfo.value.problems == (_UNREADABLE,)
    assert _CANARY not in str(excinfo.value)
    _assert_not_chained(excinfo.value)
    assert len(calls) == 1
    _assert_descriptor_closed(calls[0][0])


_BUDGET_CASES = [
    pytest.param(b"", id="empty"),
    pytest.param(b'[logging]\nlevel = "DEBUG"\n', id="small"),
    pytest.param(_padded_config(MAX_CONFIG_BYTES), id="exactly-max"),
    pytest.param(_padded_config(MAX_CONFIG_BYTES + 1), id="max+1"),
    pytest.param(_padded_config(4 * MAX_CONFIG_BYTES), id="4x-max"),
]
"""File sizes on both sides of the limit, for the read-budget tests."""


@pytest.mark.parametrize("chunk", [None, 4096, 7], ids=["full", "4096", "7"])
@pytest.mark.parametrize("content", _BUDGET_CASES)
def test_read_config_bytes_never_requests_past_the_budget(
    tmp_path: Path, content: bytes, chunk: int | None
) -> None:
    """No ``os.read`` call asks for bytes beyond ``MAX_CONFIG_BYTES + 1``.

    For every call, the bytes already returned plus the bytes requested are
    at most ``MAX_CONFIG_BYTES + 1``, and so is the total returned. This
    holds with full reads and with short reads, so an implementation that
    reads the whole file, or requests ``MAX_CONFIG_BYTES + 1`` on every
    iteration, fails.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    :param content: File content.
    :type content: bytes
    :param chunk: Largest number of bytes one read returns, or ``None``.
    :type chunk: int | None
    """
    path = tmp_path / "config.toml"
    path.write_bytes(content)

    with _observed_os_read(chunk) as requests, contextlib.suppress(ConfigError):
        _read_config_bytes(path)

    assert requests, "expected the content to be read with os.read"
    for already_returned, requested in requests:
        assert already_returned + requested <= _READ_BUDGET


@pytest.mark.parametrize(
    ("content", "chunk"),
    [
        pytest.param(b'[logging]\nlevel = "DEBUG"\n', 1, id="small-1"),
        pytest.param(b'[logging]\nlevel = "DEBUG"\n', 7, id="small-7"),
        pytest.param(_padded_config(MAX_CONFIG_BYTES), 7, id="exactly-max-7"),
        pytest.param(_padded_config(MAX_CONFIG_BYTES), 4096, id="exactly-max-4096"),
    ],
)
def test_read_config_bytes_assembles_short_reads(
    tmp_path: Path, content: bytes, chunk: int
) -> None:
    """Short reads are reassembled into the complete file, byte for byte.

    POSIX lets ``os.read`` return fewer bytes than requested, so a single
    read would silently truncate the configuration.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    :param content: File content within the limit.
    :type content: bytes
    :param chunk: Largest number of bytes one read returns.
    :type chunk: int
    """
    path = tmp_path / "config.toml"
    path.write_bytes(content)

    with _observed_os_read(chunk) as requests:
        result = _read_config_bytes(path)

    assert result == content
    assert len(requests) > 1


@pytest.mark.parametrize("chunk", [7, 4096], ids=["7", "4096"])
def test_read_config_bytes_detects_oversize_through_short_reads(
    tmp_path: Path, chunk: int
) -> None:
    """A file over the limit is still rejected when every read is short.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    :param chunk: Largest number of bytes one read returns.
    :type chunk: int
    """
    path = tmp_path / "config.toml"
    path.write_bytes(_padded_config(MAX_CONFIG_BYTES + 1))

    with _observed_os_read(chunk), pytest.raises(ConfigError) as excinfo:
        _read_config_bytes(path)

    assert excinfo.value.problems == (_TOO_LARGE,)
    _assert_not_chained(excinfo.value)


# ---------------------------------------------------------------------------
# 12. _parse_toml (comp12 section 5, R13.4, D-015, D-021 item 5)
# ---------------------------------------------------------------------------

_PARSE_FAILURE_CASES: list[tuple[str, bytes, str]] = [
    ("bare-invalid-bytes", b"\xff\xfe", _NOT_UTF8),
    ("invalid-continuation", b'[audio]\nwake_word = "Hey \xc3\x28"\n', _NOT_UTF8),
    ("encoded-surrogate", b'[audio]\nwake_word = "\xed\xa0\x80"\n', _NOT_UTF8),
    (
        "unclosed-header",
        b"[orchestration\nmax_concurrent_tasks = 3\n",
        _syntax_at(1, 15),
    ),
    ("missing-value", b"[orchestration]\nmax_concurrent_tasks =\n", _syntax_at(2, 23)),
    ("unquoted-string", b"[logging]\nlevel = INFO\n", _syntax_at(2, 9)),
    (
        "duplicate-key",
        b"[logging]\nlevel = 'INFO'\nlevel = 'DEBUG'\n",
        _syntax_at(3, 16),
    ),
    ("duplicate-table", b"[logging]\n[logging]\n", _syntax_at(2, 9)),
    ("unterminated-string", b'[voice]\nmodel = "unterminated\n', _syntax_at(2, 22)),
    (
        "duplicate-secret-table",
        f"[{_CANARY}]\n[{_CANARY}]\n".encode(),
        _syntax_at(2, 27),
    ),
    ("malformed-secret-value", f'api_key = "{_CANARY}\n'.encode(), _syntax_at(1, 37)),
    (
        "position-like-table-name",
        b'["(at line 77, column 88)"]\n["(at line 77, column 88)"]\n',
        _syntax_at(2, 27),
    ),
    ("no-position", b"x = ", _SYNTAX),
    (
        "5000-digit-integer",
        f"[orchestration]\nmax_queued_tasks = {_BIG_INTEGER}\n".encode(),
        _BAD_VALUE,
    ),
    ("deep-nesting", _DEEP_OPEN, _TOO_DEEP),
]
"""Content under 64 KiB that is not valid UTF-8 or cannot be parsed as TOML.

The line and column numbers are those reported by ``tomllib`` on Python
3.12.14 (verified in .venv). In ``position-like-table-name`` the message is
``Cannot declare ('(at line 77, column 88)',) twice (at line 2, column 27)``,
so only a position anchored at the end of the message is correct.
"""

_PARSE_FAILURES = [
    pytest.param(data, problem, id=case_id)
    for case_id, data, problem in _PARSE_FAILURE_CASES
]


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        pytest.param(b"", {}, id="empty"),
        pytest.param(b"\n# only a comment\n", {}, id="comment"),
        pytest.param(
            '[audio]\nwake_word = "Hé 漢字"\n'.encode(),
            {"audio": {"wake_word": "Hé 漢字"}},
            id="non-ascii",
        ),
        pytest.param(
            b"[agents.claude]\nmax_turns = 5\nunknown = true\n",
            {"agents": {"claude": {"max_turns": 5, "unknown": True}}},
            id="schema-agnostic",
        ),
    ],
)
def test_parse_toml_returns_document(
    data: bytes, expected: dict[str, Any], tmp_path: Path
) -> None:
    """Valid UTF-8 TOML parses to its document; the schema is not checked here.

    :param data: Valid UTF-8 TOML.
    :type data: bytes
    :param expected: The parsed document.
    :type expected: dict[str, Any]
    :param tmp_path: Stand-in configuration path; nothing is written.
    :type tmp_path: pathlib.Path
    """
    assert _parse_toml(data, tmp_path / "config.toml") == expected


@pytest.mark.parametrize(("data", "problem"), _PARSE_FAILURES)
def test_parse_toml_reports_one_fixed_problem(data: bytes, problem: str) -> None:
    """Undecodable or unparsable content raises exactly one fixed problem.

    :param data: Invalid content.
    :type data: bytes
    :param problem: The exact expected problem.
    :type problem: str
    """
    with pytest.raises(ConfigError) as excinfo:
        _parse_toml(data, _ERROR_PATH)

    assert excinfo.value.path == _ERROR_PATH
    assert excinfo.value.problems == (problem,)
    _assert_not_chained(excinfo.value)


def test_parse_toml_reports_closed_deep_nesting() -> None:
    """Deep but well-formed nesting also becomes the fixed nesting problem."""
    with pytest.raises(ConfigError) as excinfo:
        _parse_toml(_DEEP_CLOSED, _ERROR_PATH)

    assert excinfo.value.problems == (_TOO_DEEP,)
    _assert_not_chained(excinfo.value)


def test_parse_toml_reports_only_first_syntax_error() -> None:
    """Two syntax errors produce one problem, for the first one."""
    data = b"[logging]\nlevel = INFO\n[voice]\nmodel = \n"

    with pytest.raises(ConfigError) as excinfo:
        _parse_toml(data, _ERROR_PATH)

    assert excinfo.value.problems == (_syntax_at(2, 9),)


# ---------------------------------------------------------------------------
# 13. _problems_from_validation_error (R13.4, D-021 item 4)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        pytest.param(
            {"api_key": "x"}, (f"settings: {_UNKNOWN_KEY}",), id="root-unknown"
        ),
        pytest.param(
            {"voice": {"api_key": "x"}}, (f"voice: {_UNKNOWN_KEY}",), id="section"
        ),
        pytest.param(
            {"agents": {"claude": {"api_key": "x"}}},
            (f"agents.claude: {_UNKNOWN_KEY}",),
            id="claude",
        ),
        pytest.param(
            {"agents": {"codex": {}}}, (f"agents: {_UNKNOWN_KEY}",), id="agents"
        ),
        pytest.param(
            {"orchestration": {"max_concurrent_tasks": 4}},
            (
                "orchestration.max_concurrent_tasks: "
                "Input should be less than or equal to 3",
            ),
            id="upper-bound",
        ),
        pytest.param(
            {"audio": {"wake_word": "   "}},
            (f"audio.wake_word: {_PATTERN_MESSAGE}",),
            id="blank-string",
        ),
        pytest.param(
            3,
            (
                "settings: "
                "Input should be a valid dictionary or instance of VoiSettings",
            ),
            id="empty-location",
        ),
    ],
)
def test_problems_from_validation_error_formats_each_error(
    data: object, expected: tuple[str, ...]
) -> None:
    """Each Pydantic error becomes one problem in the documented form.

    :param data: Invalid settings input.
    :type data: object
    :param expected: The exact problems.
    :type expected: tuple[str, ...]
    """
    error = _validation_error(data)

    assert _problems_from_validation_error(error) == expected


def test_problems_from_validation_error_keeps_pydantic_order_and_count() -> None:
    """One problem per Pydantic error, in Pydantic's order.

    pydantic 2.14.4 reports these five errors in the order listed in
    ``expected`` (verified in .venv): section fields first, then the root
    extra key.
    """
    error = _validation_error(
        {
            "orchestration": {"max_concurrent_tasks": 0, "typo": 1},
            "audio": {"wake_word": ""},
            "logging": {"level": "TRACE"},
            "extra": True,
        }
    )
    expected = [
        "orchestration.max_concurrent_tasks: ",
        f"orchestration: {_UNKNOWN_KEY}",
        "audio.wake_word: ",
        "logging.level: ",
        f"settings: {_UNKNOWN_KEY}",
    ]

    problems = _problems_from_validation_error(error)

    assert isinstance(problems, tuple)
    assert len(problems) == error.error_count() == len(expected)
    for problem, prefix in zip(problems, expected, strict=True):
        assert problem.startswith(prefix)


@pytest.mark.parametrize(
    "data",
    [
        pytest.param({_CANARY: 1}, id="root-key"),
        pytest.param({"voice": {_CANARY: 1}}, id="section-key"),
        pytest.param({"agents": {"claude": {_CANARY: 1}}}, id="claude-key"),
        pytest.param({"agents": {_CANARY: {}}}, id="agents-table"),
        pytest.param({"orchestration": {"max_concurrent_tasks": _CANARY}}, id="value"),
        pytest.param({"voice": {"provider": _CANARY}}, id="literal"),
        pytest.param({"logging": _CANARY}, id="section-value"),
    ],
)
def test_problems_from_validation_error_omits_secret(data: dict[str, Any]) -> None:
    """Neither an input value nor an unknown key name reaches any problem.

    :param data: Invalid input containing the canary as a key or value.
    :type data: dict[str, Any]
    """
    problems = _problems_from_validation_error(_validation_error(data))

    assert problems
    assert all(_CANARY not in problem for problem in problems)


@pytest.mark.parametrize(
    ("wrap", "parent"),
    [
        pytest.param(lambda key: {key: 1}, "settings", id="root"),
        pytest.param(lambda key: {"voice": {key: 1}}, "voice", id="voice"),
        pytest.param(
            lambda key: {"agents": {"claude": {key: 1}}}, "agents.claude", id="claude"
        ),
    ],
)
@given(key=_SECRET_KEY)
def test_any_unknown_key_is_reported_by_parent_only(
    wrap: Callable[[str], dict[str, Any]], parent: str, key: str
) -> None:
    """For any unknown key, the problem names its parent table and never the key.

    :param wrap: Places the key in a table.
    :type wrap: collections.abc.Callable[[str], dict[str, Any]]
    :param parent: The expected parent location.
    :type parent: str
    :param key: A generated unknown key.
    :type key: str
    """
    problems = _problems_from_validation_error(_validation_error(wrap(key)))

    assert problems == (f"{parent}: {_UNKNOWN_KEY}",)


# ---------------------------------------------------------------------------
# 14. load_settings (comp12 section 5, R14.3)
# ---------------------------------------------------------------------------

_SCHEMA_FAILURE_CASES: list[tuple[str, bytes, tuple[str, ...]]] = [
    (
        "schema-bound",
        b"[logging]\nretention_days = 0\n",
        ("logging.retention_days: Input should be greater than or equal to 1",),
    ),
    (
        "schema-upper-bound",
        b"[agents.claude]\nmax_concurrent_sessions = 3\n",
        (
            "agents.claude.max_concurrent_sessions: "
            "Input should be less than or equal to 2",
        ),
    ),
    (
        "schema-4000-digit-timeout",
        f"[orchestration]\ndefault_task_timeout_seconds = {_HUGE_INTEGER}\n".encode(),
        (
            "orchestration.default_task_timeout_seconds: "
            "Input should be less than or equal to 86400",
        ),
    ),
    (
        "schema-huge-retention",
        b"[logging]\nretention_days = 999999999999\n",
        ("logging.retention_days: Input should be less than or equal to 3650",),
    ),
    (
        "schema-blank-wake-word",
        b'[audio]\nwake_word = " \\t "\n',
        (f"audio.wake_word: {_PATTERN_MESSAGE}",),
    ),
    (
        "schema-secret-key",
        f"[voice]\n{_CANARY} = 1\n".encode(),
        (f"voice: {_UNKNOWN_KEY}",),
    ),
]
"""Well-formed TOML that fails schema validation."""

_LOAD_FAILURES = (
    [
        pytest.param(builder, (problem,), id=case_id)
        for case_id, builder, problem in _READ_FAILURE_CASES
    ]
    + [
        pytest.param(_content(data), (problem,), id=case_id)
        for case_id, data, problem in _PARSE_FAILURE_CASES
    ]
    + [
        pytest.param(_content(data), problems, id=case_id)
        for case_id, data, problems in _SCHEMA_FAILURE_CASES
    ]
)
"""Every :func:`load_settings` failure that can be built without special setup."""


def test_load_settings_missing_file_returns_defaults(tmp_path: Path) -> None:
    """A missing file is a first run: defaults are returned and nothing is created.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    """
    path = tmp_path / "config.toml"

    result = load_settings(path)

    assert result.model_dump() == _DEFAULTS
    assert list(tmp_path.iterdir()) == []


def test_load_settings_missing_parent_directory_returns_defaults(
    tmp_path: Path,
) -> None:
    """A missing parent directory also means first run, and it is not created.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    """
    path = tmp_path / "Library" / "Application Support" / "Voi" / "config.toml"

    result = load_settings(path)

    assert result.model_dump() == _DEFAULTS
    assert list(tmp_path.iterdir()) == []


def test_load_settings_missing_file_under_valid_parent_link_returns_defaults(
    tmp_path: Path,
) -> None:
    """A working symbolic link to the ``Voi`` directory with no file is a first run.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    """
    target = tmp_path / "dotfiles-voi"
    target.mkdir()
    link = tmp_path / "Voi"
    link.symlink_to(target)

    assert load_settings(link / "config.toml").model_dump() == _DEFAULTS


@pytest.mark.parametrize(
    "content", ["", "\n", "# only a comment\n"], ids=["empty", "newline", "comment"]
)
def test_load_settings_empty_document_returns_defaults(
    tmp_path: Path, content: str
) -> None:
    """A file with no keys yields the defaults.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    :param content: A TOML document without keys.
    :type content: str
    """
    path = _write(tmp_path / "config.toml", content)

    assert load_settings(path).model_dump() == _DEFAULTS


def test_load_settings_partial_file_keeps_other_defaults(tmp_path: Path) -> None:
    """Keys present in the file override defaults; every other key keeps its default.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    """
    path = _write(
        tmp_path / "config.toml",
        '[orchestration]\nmax_concurrent_tasks = 2\n\n[logging]\nlevel = "DEBUG"\n',
    )

    result = load_settings(path)

    assert result.model_dump() == _with_overrides(
        {"orchestration": {"max_concurrent_tasks": 2}, "logging": {"level": "DEBUG"}}
    )


_FULL_CONFIG = """\
[orchestration]
max_concurrent_tasks = 1
max_queued_tasks = 0
default_task_timeout_seconds = 600

[agents.claude]
enabled = true
max_concurrent_sessions = 2
attempt_timeout_seconds = 3600
max_turns = 10
max_budget_usd = 2.5
folder = "/project"
model = "opus"
auto_apply = ["/project"]

[voice]
provider = "gemini"
model = "example-realtime-model"
inactivity_timeout_seconds = 45

[audio]
wake_word = " Hey Computer "
wake_word_sensitivity = 0.75
wake_enabled = true
input_device = "MacBook Pro Microphone"
output_device = "External Headphones"

[files]
places = ["~/Projects", "/Volumes/Work"]

[research]
model = "gemini-x"

[models]
limit_enabled = false

[[models.ladder]]
label = "Haiku"
model = "claude-haiku-5-5"
input = 0.1
output = 0.5
cache_write = 0.125
cache_write_long = 0.2
cache_read = 0.01
long_prompt = 100_000
long_prompt_factor = 5.0

[notifications]
mode = "silent"
consolidation_window_seconds = 0

[logging]
level = "WARNING"
retention_days = 7
"""
"""A complete configuration.

Claude sessions exceed task slots and the attempt ceiling exceeds the task
budget, which configuration accepts (D-013); the wake word keeps its
surrounding spaces.
"""


def test_load_settings_full_file(tmp_path: Path) -> None:
    """A file that sets every key in every section loads exactly.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    """
    path = _write(tmp_path / "config.toml", _FULL_CONFIG)

    result = load_settings(path)

    assert result.model_dump() == {
        "orchestration": {
            "max_concurrent_tasks": 1,
            "max_queued_tasks": 0,
            "default_task_timeout_seconds": 600,
        },
        "agents": {
            "claude": {
                "enabled": True,
                "max_concurrent_sessions": 2,
                "attempt_timeout_seconds": 3600,
                "max_turns": 10,
                "max_budget_usd": 2.5,
                "folder": "/project",
                "model": "opus",
                "auto_apply": ("/project",),
            },
        },
        "voice": {
            "provider": "gemini",
            "model": "example-realtime-model",
            "inactivity_timeout_seconds": 45,
        },
        "audio": {
            "wake_word": " Hey Computer ",
            "wake_word_sensitivity": 0.75,
            "wake_enabled": True,
            "wake_language": "en_US",
            "input_device": "MacBook Pro Microphone",
            "output_device": "External Headphones",
        },
        "files": {"places": ("~/Projects", "/Volumes/Work")},
        "research": {"model": "gemini-x"},
        "browser": BrowserSettings().model_dump(),
        "testing": {"commands": ()},
        "models": ModelSettings(
            ladder=ModelSettings().ladder[:1], limit_enabled=False
        ).model_dump(),
        "notifications": {"mode": "silent", "consolidation_window_seconds": 0},
        "logging": {"level": "WARNING", "retention_days": 7},
    }


def test_load_settings_follows_symlink_to_valid_file(tmp_path: Path) -> None:
    """A symbolic link to a valid configuration file loads normally.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    """
    target = _write(tmp_path / "dotfiles-config.toml", '[logging]\nlevel = "DEBUG"\n')
    link = tmp_path / "config.toml"
    link.symlink_to(target)

    assert load_settings(link).logging.level == "DEBUG"


def test_load_settings_accepts_file_of_exactly_max_size(tmp_path: Path) -> None:
    """A valid file of exactly :data:`MAX_CONFIG_BYTES` bytes loads.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    """
    path = tmp_path / "config.toml"
    path.write_bytes(_padded_config(MAX_CONFIG_BYTES))

    assert load_settings(path).logging.level == "DEBUG"


@pytest.mark.parametrize(("builder", "problems"), _LOAD_FAILURES)
def test_load_settings_reports_fixed_problems_without_chaining(
    tmp_path: Path, builder: _Builder, problems: tuple[str, ...]
) -> None:
    """Every failure raises an unchained ``ConfigError`` with the exact problems.

    The cases cover a directory, a symbolic link to a directory or a device,
    a broken symbolic link at the path or at an ancestor, a symbolic link
    loop, a path under a regular file, oversized files, invalid UTF-8, TOML
    syntax errors (with the trailing line and column), a 5,000-digit
    integer, deep nesting and schema violations, including integers far
    above a ceiling.

    ``__cause__`` and ``__context__`` must both be ``None``, so a traceback
    cannot print the parser or Pydantic exception, which may contain file
    content.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    :param builder: Creates the case and returns its path.
    :type builder: collections.abc.Callable[[pathlib.Path], pathlib.Path]
    :param problems: The exact expected problems.
    :type problems: tuple[str, ...]
    """
    path = builder(tmp_path)

    error = _load_error(path)

    assert error.path == path
    assert error.problems == problems
    _assert_not_chained(error)


def test_load_settings_rejects_fifo_without_hanging(tmp_path: Path) -> None:
    """A named pipe at the path raises ``ConfigError`` instead of blocking startup.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    """
    path = _make_fifo(tmp_path)

    error = _config_error_with_hang_guard(load_settings, path)

    assert error.path == path
    assert error.problems == (_NOT_REGULAR,)
    _assert_not_chained(error)


@pytest.mark.skipif(
    os.geteuid() == 0, reason="root can read files regardless of mode bits"
)
def test_load_settings_rejects_unreadable_file(tmp_path: Path) -> None:
    """A file without read permission fails closed with ``ConfigError``.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    """
    path = _write(tmp_path / "config.toml", "[logging]\nlevel = 'DEBUG'\n")
    path.chmod(0o000)
    try:
        error = _load_error(path)
    finally:
        path.chmod(0o600)

    assert error.path == path
    assert error.problems == (_UNREADABLE,)
    _assert_not_chained(error)


@pytest.mark.parametrize(
    ("content", "expected_prefix"),
    [
        pytest.param(
            "[orchestration]\nmax_concurrent_tasks = 0\n",
            "orchestration.max_concurrent_tasks:",
            id="below-minimum",
        ),
        pytest.param(
            "[orchestration]\nmax_queued_tasks = 51\n",
            "orchestration.max_queued_tasks:",
            id="above-maximum",
        ),
        pytest.param(
            "[agents.claude]\nmax_turns = 0\n", "agents.claude.max_turns:", id="nested"
        ),
        pytest.param('[logging]\nlevel = "TRACE"\n', "logging.level:", id="literal"),
        pytest.param(
            "[audio]\nwake_word_sensitivity = true\n",
            "audio.wake_word_sensitivity:",
            id="wrong-type",
        ),
        pytest.param('[voice]\nmodel = ""\n', "voice.model:", id="empty-string"),
        pytest.param('[voice]\nmodel = "  "\n', "voice.model:", id="blank-string"),
        pytest.param("orchestration = 3\n", "orchestration:", id="section-not-table"),
    ],
)
def test_load_settings_reports_schema_violation_location(
    tmp_path: Path, content: str, expected_prefix: str
) -> None:
    """A schema violation becomes one problem prefixed with its dotted location.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    :param content: TOML that parses but violates the schema.
    :type content: str
    :param expected_prefix: The ``"location:"`` prefix of the problem.
    :type expected_prefix: str
    """
    path = _write(tmp_path / "config.toml", content)

    error = _load_error(path)

    assert error.path == path
    assert len(error.problems) == 1
    assert error.problems[0].startswith(expected_prefix)


def test_load_settings_reports_every_schema_violation(tmp_path: Path) -> None:
    """All schema violations in one file are reported, in schema order.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    """
    path = _write(
        tmp_path / "config.toml",
        "[orchestration]\nmax_concurrent_tasks = 0\n\n"
        '[audio]\nwake_word = ""\n\n'
        '[logging]\nlevel = "TRACE"\n',
    )

    error = _load_error(path)

    prefixes = (
        "orchestration.max_concurrent_tasks:",
        "audio.wake_word:",
        "logging.level:",
    )
    assert len(error.problems) == len(prefixes)
    for problem, prefix in zip(error.problems, prefixes, strict=True):
        assert problem.startswith(prefix)


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(b"[orchestration\n", id="invalid-toml"),
        pytest.param(b"\xff", id="invalid-utf8"),
        pytest.param(b"[logging]\nretention_days = 0\n", id="schema"),
    ],
)
def test_load_settings_error_path_is_input_path(tmp_path: Path, content: bytes) -> None:
    """``ConfigError.path`` is exactly the path passed to :func:`load_settings`.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    :param content: File content that fails to load.
    :type content: bytes
    """
    path = tmp_path / "custom-name.toml"
    path.write_bytes(content)

    assert _load_error(path).path == path


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(_FULL_CONFIG.encode(), id="valid"),
        pytest.param(b"[orchestration\n", id="invalid-toml"),
        pytest.param(b"[logging]\nretention_days = 0\n", id="schema"),
    ],
)
def test_load_settings_never_modifies_files(tmp_path: Path, content: bytes) -> None:
    """Loading leaves the file's bytes and mtime unchanged and creates no files.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    :param content: File content, valid or not.
    :type content: bytes
    """
    path = tmp_path / "config.toml"
    path.write_bytes(content)
    mtime_before = path.stat().st_mtime_ns

    with contextlib.suppress(ConfigError):
        load_settings(path)

    assert path.read_bytes() == content
    assert path.stat().st_mtime_ns == mtime_before
    assert list(tmp_path.iterdir()) == [path]


def test_load_settings_opens_file_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A valid file is opened exactly once, and the descriptor is closed.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    :param monkeypatch: pytest's monkeypatch fixture.
    :type monkeypatch: pytest.MonkeyPatch
    """
    path = _write(tmp_path / "config.toml", '[logging]\nlevel = "DEBUG"\n')

    with _recording_os_open(monkeypatch) as calls:
        result = load_settings(path)

    assert result.logging.level == "DEBUG"
    assert len(calls) == 1
    _assert_descriptor_closed(calls[0][0])


# ---------------------------------------------------------------------------
# 15. Secret redaction (R13.4)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(f'api_key = "{_CANARY}"\n', id="root-unknown-key"),
        pytest.param(f'[voice]\napi_key = "{_CANARY}"\n', id="section-unknown-key"),
        pytest.param(
            f'[agents.claude]\napi_key = "{_CANARY}"\n', id="claude-unknown-key"
        ),
        pytest.param(
            f'[orchestration]\nmax_concurrent_tasks = "{_CANARY}"\n', id="wrong-type"
        ),
        pytest.param(f'[voice]\nprovider = "{_CANARY}"\n', id="literal-mismatch"),
        pytest.param(f'[logging]\nlevel = "{_CANARY}"\n', id="level-mismatch"),
        pytest.param(f'api_key = "{_CANARY}\n', id="malformed-toml"),
    ],
)
def test_load_settings_never_echoes_secret_values(tmp_path: Path, content: str) -> None:
    """A secret pasted into the file as a value never appears in the error output.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    :param content: TOML containing the canary secret as a value.
    :type content: str
    """
    path = _write(tmp_path / "config.toml", content)

    error = _load_error(path)

    assert all(_CANARY not in problem for problem in error.problems)
    assert _CANARY not in str(error)


@pytest.mark.parametrize(
    ("content", "expected_problem"),
    [
        pytest.param(f"{_CANARY} = 1\n", f"settings: {_UNKNOWN_KEY}", id="root-key"),
        pytest.param(
            f"[voice]\n{_CANARY} = 1\n", f"voice: {_UNKNOWN_KEY}", id="section-key"
        ),
        pytest.param(
            f"[agents.claude]\n{_CANARY} = 1\n",
            f"agents.claude: {_UNKNOWN_KEY}",
            id="claude-key",
        ),
        pytest.param(
            f"[{_CANARY}]\nx = 1\n", f"settings: {_UNKNOWN_KEY}", id="root-table"
        ),
        pytest.param(
            f"[agents.{_CANARY}]\n", f"agents: {_UNKNOWN_KEY}", id="agents-table"
        ),
        pytest.param(
            f"[{_CANARY}]\n[{_CANARY}]\n", _syntax_at(2, 27), id="duplicate-table"
        ),
    ],
)
def test_load_settings_never_echoes_secret_key_names(
    tmp_path: Path, content: str, expected_problem: str
) -> None:
    """A secret pasted as a key or table name never appears in the error output.

    Unknown keys are reported by their parent table only, and a duplicated
    secret table name is reported as fixed TOML syntax text with its line
    and column.

    :param tmp_path: Per-test temporary directory.
    :type tmp_path: pathlib.Path
    :param content: TOML using the canary secret as a key or table name.
    :type content: str
    :param expected_problem: The exact sanitized problem.
    :type expected_problem: str
    """
    path = _write(tmp_path / "config.toml", content)

    error = _load_error(path)

    assert error.problems == (expected_problem,)
    assert _CANARY not in _text_without_path(error, path)
    assert _CANARY not in str(error)


# ---------------------------------------------------------------------------
# 16. Property-based round trip (R14.3, R05)
# ---------------------------------------------------------------------------


def test_to_toml_helper_writes_nested_tables_and_omits_none() -> None:
    """The test-only TOML writer emits dotted sub-tables and drops ``None``."""
    document = {"a": {"b": {"c": 1}, "d": None, "e": "x"}}

    assert tomllib.loads(_to_toml(document)) == {"a": {"b": {"c": 1}, "e": "x"}}


@pytest.mark.parametrize(
    "value",
    ['quote " inside', "back\\slash", "tab\tand\nnewline", "\x00\x1f\x7f", "é 漢字 🎙"],
    ids=["quote", "backslash", "tab-newline", "control-chars", "non-ascii"],
)
def test_toml_string_helper_escapes_special_characters(value: str) -> None:
    """The test-only string encoder round-trips quotes, backslashes and controls.

    :param value: A string containing characters that need escaping.
    :type value: str
    """
    assert tomllib.loads(f"s = {_toml_string(value)}")["s"] == value


@given(value=st.text(alphabet=st.characters(exclude_categories=["Cs"])))
def test_toml_string_helper_round_trips_any_text(value: str) -> None:
    """The test-only string encoder round-trips any text without surrogates.

    :param value: Arbitrary text, including control characters.
    :type value: str
    """
    assert tomllib.loads(f"s = {_toml_string(value)}")["s"] == value


@given(data=valid_settings_data())
def test_to_toml_helper_output_parses(data: dict[str, Any]) -> None:
    """The writer's output for any valid settings document parses back exactly.

    :param data: A generated valid settings document.
    :type data: dict[str, Any]
    """
    assert tomllib.loads(_to_toml(data)) == _without_none(data)


@given(data=valid_settings_data())
def test_valid_settings_round_trip_through_model(data: dict[str, Any]) -> None:
    """Any valid document, written as TOML and parsed, validates to itself.

    :param data: A generated valid settings document.
    :type data: dict[str, Any]
    """
    result = VoiSettings.model_validate(tomllib.loads(_to_toml(data)))

    assert result.model_dump() == data


@settings(max_examples=50, deadline=None)
@given(data=valid_settings_data())
def test_valid_settings_round_trip_through_file(data: dict[str, Any]) -> None:
    """Any valid document written to disk loads back equal to the original.

    A :class:`tempfile.TemporaryDirectory` is used instead of ``tmp_path``
    because Hypothesis runs many examples per function-scoped fixture.
    ``deadline=None`` avoids flaky failures from filesystem latency.

    :param data: A generated valid settings document.
    :type data: dict[str, Any]
    """
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "config.toml"
        path.write_text(_to_toml(data), encoding="utf-8")

        result = load_settings(path)

    assert result.model_dump() == data


def test_the_ladder_must_make_sense() -> None:
    """Upwards only, and one price per model. Both mistakes would cost money quietly."""
    haiku, low, medium, opus = ModelSettings().ladder
    ModelSettings(ladder=(low, medium, opus))
    with pytest.raises(ValidationError, match="cheapest to the dearest"):
        ModelSettings(ladder=(opus, haiku))
    cheaper = medium.model_copy(update={"input": 0.5})
    with pytest.raises(ValidationError, match="two different prices"):
        ModelSettings(ladder=(low, cheaper))
