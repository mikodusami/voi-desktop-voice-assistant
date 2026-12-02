"""Load and validate Voi's non-sensitive local settings.

Voi reads one optional TOML file, normally
``~/Library/Application Support/Voi/config.toml``, and turns it into an
immutable, fully validated :class:`VoiSettings` object. Every key in the file
has a safe default, so a missing file means "first run" and yields the
defaults. A file that exists but cannot be read, parsed or validated rejects
startup with a :class:`ConfigError` that lists every problem found.

.. important::

   **Credentials never live here.** Provider API keys and other secrets are
   stored in the macOS Keychain. The settings schema forbids unknown keys, so
   a pasted ``api_key`` is rejected rather than silently stored, and
   :class:`ConfigError` never repeats the offending input value.

.. note::

   This module is synchronous. Call :func:`load_settings` once during startup,
   before the asyncio event loop starts, never from inside a running loop.

.. note::

   The module depends only on Pydantic and the standard library. It does not
   read environment variables and does not use ``pydantic-settings`` or
   ``keyring``.

:requirements: R14.3 (controlled startup and diagnostics), R12.4 (fail closed
    on invalid configuration), R13.4 (no secret values in audit or error
    output), R05 (bounded concurrency and queue limits).

.. seealso::

   ``docs/product-and-systemdesign-docs/LLD/comp12-processsupervisorapplicatonlifecycle.md``
      Sections 5 (startup rejects invalid configuration) and 17 (module
      location and sample configuration).
   ``docs/product-and-systemdesign-docs/LLD/comp9-state-store-memory.md``
      Section 13 (application data directory layout).
   ``docs/SECURITY.md``
      Why unverified executable capabilities default to disabled.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Final, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

__all__ = [
    "MAX_CONFIG_BYTES",
    "AgentsSettings",
    "AudioSettings",
    "ClaudeAgentSettings",
    "ConfigError",
    "LoggingSettings",
    "NotificationSettings",
    "OrchestrationSettings",
    "VoiSettings",
    "VoiceSettings",
    "default_config_path",
    "load_settings",
]

MAX_CONFIG_BYTES: Final[int] = 64 * 1024
"""Largest configuration file, in bytes, that :func:`load_settings` will read.

A real Voi configuration is a few hundred bytes. The bound keeps reading the
file a bounded operation and rejects accidental or hostile oversized input
before it reaches the TOML parser.
"""


class ConfigError(Exception):
    """The configuration file could not be loaded as valid Voi settings.

    Raised by :func:`load_settings` when the configuration path is a
    directory, the file is unreadable, the file is larger than
    :data:`MAX_CONFIG_BYTES`, the content is not valid TOML, or the content
    fails schema validation. Startup must stop when this error is raised.

    :ivar path: The configuration path that failed to load.
    :vartype path: pathlib.Path
    :ivar problems: One entry per problem found, each formatted as
        ``"field.location: message"``, for example
        ``"orchestration.max_concurrent_tasks: Input should be a valid integer"``.
    :vartype problems: tuple[str, ...]

    :invariant: ``problems`` is a non-empty tuple of strings.
    :invariant: Neither ``problems`` nor ``str(error)`` contains any input
        value taken from the configuration file.

    .. warning::

       Pydantic's default error text echoes the rejected input. A user may
       paste a secret into the file by mistake, and this error is printed to
       the terminal and may be logged, so offending values must be stripped
       before they reach this exception (R13.4).
    """

    path: Path
    problems: tuple[str, ...]

    def __init__(self, path: Path, problems: Sequence[str]) -> None:
        """Create the error for ``path`` with a sanitized list of problems.

        :param path: The configuration path that failed to load.
        :type path: pathlib.Path
        :param problems: Sanitized problem descriptions in
            ``"field.location: message"`` form. The caller is responsible for
            removing input values before passing them here.
        :type problems: collections.abc.Sequence[str]
        :raises ValueError: If ``problems`` is empty, because an error with
            no stated problem cannot be diagnosed.

        :precondition: Each entry in ``problems`` is free of configuration
            input values.
        :postcondition: ``self.path == path`` and ``self.problems`` is an
            immutable tuple copy of ``problems``, so later changes to the
            caller's sequence do not affect the error.
        :postcondition: ``str(self)`` names the path and lists every problem.
        """
        raise NotImplementedError


class _SettingsSection(BaseModel):
    """Shared Pydantic configuration for every settings model.

    Each option enforces a property the rest of Voi relies on:

    ``frozen=True``
        Settings are immutable after loading. Components can share one
        instance without defensive copies, and nothing can change a limit at
        runtime behind the supervisor's back. Frozen models are also
        hashable.
    ``extra="forbid"``
        Unknown keys are validation errors. A typo such as
        ``max_concurent_tasks`` is reported instead of being ignored while
        the default silently applies, and a credential key such as
        ``api_key`` is rejected instead of being stored.
    ``strict=True``
        TOML values are already typed, so no type coercion is needed. The
        string ``"3"`` for an integer field and the boolean ``true`` for a
        numeric field are errors rather than being converted.

    .. note::

       Strict mode still accepts a TOML table (a ``dict``) for a nested
       section model, and an integer for a ``float`` field (``1`` becomes
       ``1.0``). It rejects booleans for numeric fields and numbers for
       string fields.

    :invariant: Every subclass rejects unknown keys and never coerces types.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)


class OrchestrationSettings(_SettingsSection):
    """Task concurrency, queueing and time-budget limits (TOML ``[orchestration]``).

    :ivar max_concurrent_tasks: Maximum number of tasks running at once. The
        MVP target is three independent assignments (R05.1).
    :vartype max_concurrent_tasks: int
    :ivar max_queued_tasks: Maximum number of eligible tasks waiting for a
        free slot. ``0`` disables queueing, so new work is rejected explicitly
        whenever every slot is busy (R05.2).
    :vartype max_queued_tasks: int
    :ivar default_task_timeout_seconds: Wall-clock budget for one task when
        the assignment does not specify its own.
    :vartype default_task_timeout_seconds: int

    :invariant: ``max_concurrent_tasks >= 1``, ``max_queued_tasks >= 0`` and
        ``default_task_timeout_seconds > 0``.
    """

    max_concurrent_tasks: int = Field(default=3, ge=1)
    max_queued_tasks: int = Field(default=50, ge=0)
    default_task_timeout_seconds: int = Field(default=1800, gt=0)


class ClaudeAgentSettings(_SettingsSection):
    """Limits for the external Claude coding agent (TOML ``[agents.claude]``).

    :ivar enabled: Whether Voi may start Claude coding sessions at all.
    :vartype enabled: bool
    :ivar max_concurrent_sessions: Maximum number of Claude sessions running
        at once.
    :vartype max_concurrent_sessions: int
    :ivar attempt_timeout_seconds: Wall-clock ceiling for one Claude
        execution attempt.
    :vartype attempt_timeout_seconds: int
    :ivar max_turns: Maximum number of agent turns in one attempt.
    :vartype max_turns: int

    :invariant: ``max_concurrent_sessions``, ``attempt_timeout_seconds`` and
        ``max_turns`` are all at least ``1``.

    .. important::

       ``enabled`` defaults to ``False``, unlike the comp12 sample
       configuration, which shows ``true``. ``docs/SECURITY.md`` keeps an
       unverified executable capability disabled until its containment gate
       passes (R13.2), so the user must opt in explicitly.
    """

    enabled: bool = False
    max_concurrent_sessions: int = Field(default=2, ge=1)
    attempt_timeout_seconds: int = Field(default=900, ge=1)
    max_turns: int = Field(default=25, ge=1)


class AgentsSettings(_SettingsSection):
    """Settings for external agents (TOML ``[agents]``).

    :ivar claude: Claude coding agent limits, read from the TOML table
        ``[agents.claude]``.
    :vartype claude: ClaudeAgentSettings
    """

    claude: ClaudeAgentSettings = Field(default_factory=ClaudeAgentSettings)


class VoiceSettings(_SettingsSection):
    """Realtime voice session settings (TOML ``[voice]``).

    :ivar provider: The realtime voice provider. Gemini is the only provider
        in the MVP.
    :vartype provider: Literal["gemini"]
    :ivar model: Provider model identifier, or ``None`` when not configured.
        When set, it must be a non-empty string.
    :vartype model: str | None
    :ivar inactivity_timeout_seconds: Idle time after which an active voice
        session closes without cancelling independent tasks (R02.3).
    :vartype inactivity_timeout_seconds: int

    .. note::

       ``model`` deliberately has no hardcoded default. ADR-06 forbids
       pinning a model ID before real provider access has been validated.
       ``None`` means "not configured", and ``voi doctor`` reports it.
    """

    provider: Literal["gemini"] = "gemini"
    model: str | None = Field(default=None, min_length=1)
    inactivity_timeout_seconds: int = Field(default=30, gt=0)


class AudioSettings(_SettingsSection):
    """Wake word and audio device settings (TOML ``[audio]``).

    :ivar wake_word: The phrase that activates a conversation (R01.2).
    :vartype wake_word: str
    :ivar wake_word_sensitivity: Detector sensitivity from ``0.0`` (fewest
        false activations) to ``1.0`` (fewest missed activations).
    :vartype wake_word_sensitivity: float
    :ivar input_device: Name of the microphone device, or ``"default"`` for
        the system default input.
    :vartype input_device: str
    :ivar output_device: Name of the speaker device, or ``"default"`` for
        the system default output.
    :vartype output_device: str

    :invariant: ``0.0 <= wake_word_sensitivity <= 1.0`` and every string
        field is non-empty.

    .. note::

       Under strict mode the TOML integers ``0`` and ``1`` are accepted for
       ``wake_word_sensitivity`` and stored as ``0.0`` and ``1.0``. A TOML
       boolean is rejected.
    """

    wake_word: str = Field(default="Hey Voi", min_length=1)
    wake_word_sensitivity: float = Field(default=0.5, ge=0.0, le=1.0)
    input_device: str = Field(default="default", min_length=1)
    output_device: str = Field(default="default", min_length=1)


class NotificationSettings(_SettingsSection):
    """Spoken notification preferences (TOML ``[notifications]``).

    :ivar mode: ``"normal"`` speaks notifications when appropriate;
        ``"silent"`` holds them for later retrieval (R15.2, R15.3).
    :vartype mode: Literal["normal", "silent"]
    :ivar consolidation_window_seconds: How long to wait so that related
        notifications can be combined into one utterance. ``0`` disables
        consolidation.
    :vartype consolidation_window_seconds: int
    """

    mode: Literal["normal", "silent"] = "normal"
    consolidation_window_seconds: int = Field(default=5, ge=0)


class LoggingSettings(_SettingsSection):
    """Local log verbosity and retention (TOML ``[logging]``).

    :ivar level: Minimum severity written to the log.
    :vartype level: Literal["DEBUG", "INFO", "WARNING", "ERROR"]
    :ivar retention_days: Number of days log files are kept before deletion.
    :vartype retention_days: int
    """

    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    retention_days: int = Field(default=30, ge=1)


class VoiSettings(_SettingsSection):
    """The complete, validated Voi configuration (the whole TOML document).

    Each attribute corresponds to one top-level TOML table. A missing table,
    or a missing key inside a table, takes its default.

    :ivar orchestration: Task concurrency, queueing and time budgets.
    :vartype orchestration: OrchestrationSettings
    :ivar agents: External agent settings.
    :vartype agents: AgentsSettings
    :ivar voice: Realtime voice session settings.
    :vartype voice: VoiceSettings
    :ivar audio: Wake word and audio device settings.
    :vartype audio: AudioSettings
    :ivar notifications: Spoken notification preferences.
    :vartype notifications: NotificationSettings
    :ivar logging: Log verbosity and retention.
    :vartype logging: LoggingSettings

    :invariant: ``agents.claude.max_concurrent_sessions <=
        orchestration.max_concurrent_tasks``, because every Claude session
        occupies one task slot.
    :invariant: ``agents.claude.attempt_timeout_seconds <=
        orchestration.default_task_timeout_seconds``, because one attempt
        cannot outlive the task budget it belongs to (docs/DECISIONS.md).
    :thread safety: Instances are immutable and safe to share between
        threads and asyncio tasks.

    .. note::

       Some settings are deliberately absent. There is no
       ``allow_arbitrary_shell`` or ``allow_privileged_operations`` setting,
       because the MVP never exposes arbitrary shell or privilege escalation
       (R13.3); these are fixed security invariants, not preferences, so
       ``extra="forbid"`` rejects them. There is no ``[application]
       environment`` setting either.
    """

    orchestration: OrchestrationSettings = Field(default_factory=OrchestrationSettings)
    agents: AgentsSettings = Field(default_factory=AgentsSettings)
    voice: VoiceSettings = Field(default_factory=VoiceSettings)
    audio: AudioSettings = Field(default_factory=AudioSettings)
    notifications: NotificationSettings = Field(default_factory=NotificationSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)

    @model_validator(mode="after")
    def check_claude_sessions_within_task_capacity(self) -> Self:
        """Reject more Claude sessions than there are task slots.

        Runs after every field has been validated individually, so both
        values are known to be positive integers.

        :returns: ``self``, unchanged.
        :rtype: VoiSettings
        :raises ValueError: If ``agents.claude.max_concurrent_sessions`` is
            greater than ``orchestration.max_concurrent_tasks``. Pydantic
            wraps this in a :class:`pydantic.ValidationError`. The message
            names both fields but does not include their values.

        :postcondition: ``agents.claude.max_concurrent_sessions <=
            orchestration.max_concurrent_tasks``.
        """
        raise NotImplementedError

    @model_validator(mode="after")
    def check_claude_timeout_within_task_budget(self) -> Self:
        """Reject a Claude attempt ceiling longer than the task budget.

        Runs after every field has been validated individually, so both
        values are known to be positive integers.

        :returns: ``self``, unchanged.
        :rtype: VoiSettings
        :raises ValueError: If ``agents.claude.attempt_timeout_seconds`` is
            greater than ``orchestration.default_task_timeout_seconds``.
            Pydantic wraps this in a :class:`pydantic.ValidationError`. The
            message names both fields but does not include their values.

        :postcondition: ``agents.claude.attempt_timeout_seconds <=
            orchestration.default_task_timeout_seconds``.
        """
        raise NotImplementedError


def default_config_path(home: Path) -> Path:
    """Return the standard configuration file location under ``home``.

    The result is ``home / "Library" / "Application Support" / "Voi" /
    "config.toml"``. The caller supplies the home directory (normally
    :meth:`pathlib.Path.home`) so that tests never touch the real
    ``~/Library``.

    :param home: The user's home directory.
    :type home: pathlib.Path
    :returns: The configuration file path. The file may not exist.
    :rtype: pathlib.Path

    :side effects: None. The function performs no I/O and does not check
        whether the path exists.
    """
    raise NotImplementedError


def load_settings(path: Path) -> VoiSettings:
    """Read, parse and validate the configuration file at ``path``.

    A missing file is a normal first run and returns the defaults. Any other
    failure raises :class:`ConfigError` so that startup fails closed instead
    of continuing with partly applied settings (R12.4).

    :param path: Location of the TOML configuration file, normally the
        result of :func:`default_config_path`.
    :type path: pathlib.Path
    :returns: The validated settings, or ``VoiSettings()`` when no file
        exists at ``path``.
    :rtype: VoiSettings
    :raises ConfigError: If ``path`` is a directory; if the file cannot be
        read (any :class:`OSError` other than the file not existing); if the
        file is larger than :data:`MAX_CONFIG_BYTES`; if the content is not
        valid UTF-8 (:class:`UnicodeDecodeError`) or not valid TOML
        (:class:`tomllib.TOMLDecodeError`); or if the
        content fails schema validation (:class:`pydantic.ValidationError`,
        converted into sanitized problems that contain no input values).

    :precondition: Called synchronously, outside a running asyncio event
        loop.
    :postcondition: The returned object satisfies every field constraint and
        every :class:`VoiSettings` invariant.
    :postcondition: No exception other than :class:`ConfigError` escapes for
        a file that exists but cannot be loaded.
    :side effects: Reads at most :data:`MAX_CONFIG_BYTES` of one file. Never
        creates, modifies or deletes files.
    :thread safety: Safe to call from any thread; it shares no mutable state.
    """
    raise NotImplementedError
