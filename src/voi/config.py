"""Load and validate Voi's non-sensitive local settings.

Voi reads one optional TOML file, normally ``~/Library/Application
Support/Voi/config.toml``, and turns it into an immutable, fully validated
:class:`VoiSettings` object. Every key in the file has a safe default, so a missing file
means "first run" and yields the defaults. A file that exists but cannot be read, parsed
or validated rejects startup with a :class:`ConfigError` (comp12 section 5: "Invalid
configuration: reject startup").

Loading is split into three private steps, each testable on its own, which
:func:`load_settings` composes:

1. :func:`_read_config_bytes` opens the path without blocking, checks that it is a
regular file and reads a bounded number of bytes in a loop. 2. :func:`_parse_toml`
decodes UTF-8 and parses TOML. 3. Pydantic validates the document against
:class:`VoiSettings`, and :func:`_problems_from_validation_error` turns any failure into
sanitized problems.

.. important::

   **Credentials never live here, and errors never repeat file content.** Provider API
   keys and other secrets are stored in the macOS Keychain. The settings schema forbids
   unknown keys, so a pasted ``api_key`` is rejected rather than silently stored.
   :class:`ConfigError` never contains an input value or a key name taken from the file,
   because a user may paste a secret as either (R13.4).

.. note::

   This module is synchronous. Call :func:`load_settings` once during startup, before
   the asyncio event loop starts, never from inside a running loop.

.. note::

   The module depends only on Pydantic and the standard library. It does not read
   environment variables and does not use ``pydantic-settings`` or ``keyring``.

.. note::

   The schema follows the comp12 section 12 sample configuration with deliberate
   departures, each documented on the affected model: ``agents.claude.enabled`` defaults
   to ``False``; there are no ``allow_arbitrary_shell``, ``allow_privileged_operations``
   or ``[application] environment`` settings; ``voice.model`` has no default; and
   comp12's ``default_timeout_seconds`` is renamed ``default_task_timeout_seconds``.

:requirements: comp12 section 5 (invalid configuration rejects startup; the primary
source for failing on any invalid file), R14.3 (controlled startup and diagnostics),
R13.4 (no secret values in audit or error output), R05 (bounded concurrency and queue
limits). R12.4 (fail closed) supports the same behaviour but concerns unavailable
security enforcement, so it is not the primary source.

.. seealso::

   ``docs/product-and-systemdesign-docs/LLD/comp12-processsupervisorapplicatonlifecycle.md``
   Section 5 (startup rejects invalid configuration), section 12 (configuration
   management and the sample configuration) and section 17 (repository structure, which
   places this module at ``src/voi/config.py``).
   ``docs/product-and-systemdesign-docs/LLD/comp9-state-store-memory.md`` Section 13
   (application data directory layout). ``docs/LLD.md`` Section 2 (3 active tasks, 2
   Claude sessions, at most 50 queued) and section 11 (notification deferral of about 60
   seconds at most). ``docs/DECISIONS.md`` ADR-17, ADR-18, ADR-20 and ADR-21
   (configuration ceilings; ADR-21 supersedes ADR-19). ``docs/SECURITY.md`` Why
   unverified executable capabilities default to disabled. ``docs/DECISIONS-LOG.md``
   Entries D-009, D-013, D-014, D-015, D-016, D-017, D-019, D-021 and D-025.
"""

import os
import re
import stat
import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Any, Final, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)

__all__ = [
    "MAX_CONFIG_BYTES",
    "AgentsSettings",
    "AudioSettings",
    "BrowserSettings",
    "ClaudeAgentSettings",
    "ConfigError",
    "FilesSettings",
    "LoggingSettings",
    "ModelSettings",
    "NonBlankStr",
    "NotificationSettings",
    "OrchestrationSettings",
    "ResearchSettings",
    "Rung",
    "TestingSettings",
    "VoiSettings",
    "VoiceSettings",
    "default_config_path",
    "load_settings",
]

MAX_CONFIG_BYTES: Final[int] = 64 * 1024
"""Largest configuration file, in bytes, that :func:`load_settings` accepts.

A real Voi configuration is a few hundred bytes. The bound keeps reading the
file a bounded operation and rejects accidental or hostile oversized input
before it reaches the TOML parser. A file of exactly this size is accepted;
one byte more is rejected.
"""

NonBlankStr = Annotated[str, StringConstraints(min_length=1, pattern=r"\S")]
"""A string that contains at least one non-whitespace character.

Every free-text setting uses this one type, so the rule is the same
everywhere. The value is stored exactly as written; surrounding whitespace is
neither trimmed nor rejected.

Observed behaviour of pydantic 2.14.4 (verified in the project ``.venv``):

* ``pattern`` uses search semantics, not a full match, so ``r"\\S"`` accepts
  any string containing one non-whitespace character, such as
  ``" Hey Voi "``, and rejects ``" "``, ``"\\t\\n"``, U+00A0 and U+3000.
* An empty string fails ``min_length`` first, with error type
  ``string_too_short`` and message
  ``"String should have at least 1 character"``.
* A whitespace-only string fails with error type ``string_pattern_mismatch``
  and message ``"String should match pattern '\\S'"``. The message contains
  the pattern, never the input.
"""


class ConfigError(Exception):
    """The configuration file could not be loaded as valid Voi settings.

    Raised by :func:`load_settings` (through its helpers) when the path
    exists but is not a usable regular file, a parent of the path is a broken
    symbolic link, the file cannot be read, is larger than
    :data:`MAX_CONFIG_BYTES`, is not valid UTF-8 or TOML, or fails schema
    validation. Startup must stop when this error is raised.

    Each problem takes one of two forms:

    * A schema problem, ``"<location>: <message>"``, where ``<location>`` is a
      dotted path of Voi schema field names or ``settings`` for the document
      root, for example
      ``"orchestration.max_concurrent_tasks: Input should be less than or equal to 3"``
      or ``"voice: unknown key not allowed"``.
    * A file-level problem, a fixed sentence such as
      ``"configuration path is not a regular file"`` or
      ``"invalid TOML syntax at line 2, column 8"``.

    The error is picklable and copyable. ``args`` is ``(path, problems)``,
    so the default :class:`BaseException` reduction rebuilds it through
    :meth:`__init__`, and :meth:`__str__` formats the message from the
    stored attributes rather than from ``args``.

    :ivar path: The configuration path that failed to load.
    :vartype path: pathlib.Path
    :ivar problems: One entry per problem found, in the forms above.
    :vartype problems: tuple[str, ...]

    :invariant: ``problems`` is a non-empty tuple of strings.
    :invariant: ``args == (path, problems)``.
    :invariant: ``pickle.loads(pickle.dumps(error))`` and
        ``copy.copy(error)`` produce an error with equal ``path``,
        ``problems`` and ``str()``.
    :invariant: Neither ``problems`` nor ``str(error)`` contains any input
        value or any key name taken from the configuration file. Only Voi's
        own schema field names, fixed text and line and column numbers
        appear (the path comes from the caller, not from the file).
    :invariant: When raised by :func:`load_settings`, ``__cause__`` and
        ``__context__`` are both ``None``, so a traceback cannot print the
        original parser or Pydantic exception.

    .. warning::

       Pydantic's default error text, ``tomllib`` error messages and
       :class:`OSError` strings can all echo file content or key names. A
       user may paste a secret into the file by mistake, and this error is
       printed to the terminal and may be logged, so that text must never
       reach this exception (R13.4).
    """

    path: Path
    problems: tuple[str, ...]

    def __init__(self, path: Path, problems: Sequence[str]) -> None:
        """Create the error for ``path`` with a sanitized list of problems.

        :param path: The configuration path that failed to load.
        :type path: pathlib.Path
        :param problems: Sanitized problem descriptions in the forms
            described on the class. The caller is responsible for removing
            input values and file key names before passing them here.
        :type problems: collections.abc.Sequence[str]
        :raises ValueError: If ``problems`` is empty, because an error with
            no stated problem cannot be diagnosed.

        :precondition: Each entry in ``problems`` is free of configuration
            input values and file key names.
        :postcondition: ``self.path == path`` and ``self.problems`` is an
            immutable tuple copy of ``problems``, so later changes to the
            caller's sequence do not affect the error.
        :postcondition: ``self.args == (path, self.problems)``, set by
            calling ``super().__init__(path, self.problems)``. This is what
            makes the error picklable and copyable: unpickling calls
            ``ConfigError(*args)``.
        """
        problems_tuple = tuple(problems)
        if not problems_tuple:
            raise ValueError("ConfigError requires at least one problem")
        super().__init__(path, problems_tuple)
        self.path = path
        self.problems = problems_tuple

    def __str__(self) -> str:
        """Return a readable message naming the path and every problem.

        The first line is ``"invalid configuration file <path>:"``. Each
        problem follows on its own line, as ``"  - <problem>"``, in the
        order stored in :attr:`problems`.

        .. code-block:: text

           invalid configuration file /path/to/config.toml:
             - voice: unknown key not allowed
             - logging.retention_days: Input should be less than or equal to 3650

        :returns: The formatted message.
        :rtype: str

        :postcondition: The result is built only from :attr:`path` and
            :attr:`problems`, so it carries the same no-secret guarantee as
            the problems themselves.
        """
        lines = [f"invalid configuration file {self.path}:"]
        lines.extend(f"  - {problem}" for problem in self.problems)
        return "\n".join(lines)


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
        the assignment does not specify its own. comp12 section 12 calls this
        key ``default_timeout_seconds``; it is renamed here so that it cannot
        be confused with the Claude attempt timeout.
    :vartype default_task_timeout_seconds: int

    :invariant: ``1 <= max_concurrent_tasks <= 3``,
        ``0 <= max_queued_tasks <= 50`` and
        ``1 <= default_task_timeout_seconds <= 86400``.

    .. important::

       The concurrency and queue ceilings are MVP limits taken from R05 and
       ``docs/LLD.md`` section 2 (3 active tasks, at most 50 queued). Users
       may lower them. Raising one requires a superseding ADR in
       ``docs/DECISIONS.md`` plus F4 concurrency-probe evidence
       (``docs/FEASIBILITY.md``; ADR-21).

    .. note::

       The 86,400-second (one day) ceiling on
       ``default_task_timeout_seconds`` does not tune behaviour. It keeps
       the value finite and sane: without it, a 4,000-digit integer loads
       and later overflows float conversion (ADR-21, D-025).
    """

    max_concurrent_tasks: int = Field(default=3, ge=1, le=3)
    max_queued_tasks: int = Field(default=50, ge=0, le=50)
    default_task_timeout_seconds: int = Field(default=1800, gt=0, le=86_400)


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
    :ivar max_budget_usd: Roughly how much one attempt may cost. Claude Code
        stops itself at this amount; it is not a guarantee (ADR-16).
    :vartype max_budget_usd: float
    :ivar folder: The one folder Claude may get a copy of, or ``None``.
    :vartype folder: str | None
    :ivar model: ``auto`` for the ladder in ``[models]``, or one fixed model.
    :vartype model: str
    :ivar auto_apply: Project folders in which tested and unsuspicious changes are
        applied without asking. Empty unless the user adds one (D-067).
    :vartype auto_apply: tuple[str, ...]

    :invariant: ``1 <= max_concurrent_sessions <= 2``,
        ``1 <= attempt_timeout_seconds <= 86400`` and
        ``1 <= max_turns <= 500``.

    .. important::

       ``enabled`` defaults to ``False``, unlike the comp12 section 12 sample
       configuration, which shows ``true``. ``docs/SECURITY.md`` keeps an
       unverified executable capability disabled until its containment gate
       passes (R13.2), so the user must opt in explicitly.

    .. important::

       The ``max_concurrent_sessions`` ceiling is 2, following
       ``docs/LLD.md`` section 2 ("2 Claude sessions") and the roadmap,
       which allows more only after capacity validation. Users may lower
       it. Raising it requires a superseding ADR in ``docs/DECISIONS.md``
       plus a passing F4 concurrency probe (``docs/FEASIBILITY.md``;
       ADR-21, which supersedes ADR-19's ceiling of 3).

    .. note::

       The ceilings on ``attempt_timeout_seconds`` (86,400 seconds, one
       day) and ``max_turns`` (500) do not tune behaviour. They keep the
       values finite and sane so that no later arithmetic overflows
       (ADR-21, D-025).
    """

    enabled: bool = False
    max_concurrent_sessions: int = Field(default=2, ge=1, le=2)
    attempt_timeout_seconds: int = Field(default=900, ge=1, le=86_400)
    max_turns: int = Field(default=25, ge=1, le=500)
    max_budget_usd: float = Field(default=1.0, gt=0.0, le=100.0)
    folder: NonBlankStr | None = None
    model: NonBlankStr = "auto"
    auto_apply: Annotated[
        tuple[NonBlankStr, ...], Field(strict=False, max_length=100)
    ] = ()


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
        When set, it must contain a non-whitespace character
        (:data:`NonBlankStr`).
    :vartype model: str | None
    :ivar inactivity_timeout_seconds: Idle time after which an active voice
        session closes without cancelling independent tasks (R02.3).
    :vartype inactivity_timeout_seconds: int

    :invariant: ``1 <= inactivity_timeout_seconds <= 3600``. The one-hour
        ceiling only keeps the value finite and sane (ADR-21).

    .. note::

       ``model`` deliberately has no hardcoded default. ADR-06 forbids
       pinning a model ID before real provider access has been validated.
       ``None`` means "not configured", and ``voi doctor`` reports it.
    """

    provider: Literal["gemini"] = "gemini"
    model: NonBlankStr | None = None
    inactivity_timeout_seconds: int = Field(default=30, gt=0, le=3600)


class AudioSettings(_SettingsSection):
    """Wake word and audio device settings (TOML ``[audio]``).

    :ivar wake_word: The phrase that activates a conversation (R01.2).
    :vartype wake_word: str
    :ivar wake_enabled: Whether to wait for the wake phrase while no conversation
        is open. Off by default, because the microphone then stays open.
    :vartype wake_enabled: bool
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
        field contains a non-whitespace character (:data:`NonBlankStr`).
        String values are stored exactly as written.

    .. note::

       Under strict mode the TOML integers ``0`` and ``1`` are accepted for
       ``wake_word_sensitivity`` and stored as ``0.0`` and ``1.0``. A TOML
       boolean is rejected.
    """

    wake_word: NonBlankStr = "Hey Voi"
    wake_word_sensitivity: float = Field(default=0.5, ge=0.0, le=1.0)
    wake_enabled: bool = False
    wake_language: Annotated[
        str, StringConstraints(pattern=r"^[a-z]{2,3}_[A-Z]{2}$")
    ] = "en_US"
    input_device: NonBlankStr = "default"
    output_device: NonBlankStr = "default"


class Rung(_SettingsSection):
    """One model on the ladder (TOML ``[[models.ladder]]``), with its list prices.

    Prices are dollars for a million tokens. ``long_prompt`` is for models that charge
    ``long_prompt_factor`` times as much once a prompt has more tokens than that.
    """

    label: NonBlankStr
    model: NonBlankStr
    effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"
    input: float = Field(ge=0.0, le=1000.0)
    output: float = Field(ge=0.0, le=1000.0)
    cache_write: float = Field(ge=0.0, le=1000.0)
    cache_write_long: float = Field(ge=0.0, le=1000.0)
    cache_read: float = Field(ge=0.0, le=1000.0)
    long_prompt: int | None = Field(default=None, ge=1, le=10_000_000)
    long_prompt_factor: float = Field(default=1.0, ge=1.0, le=100.0)


def _sonnet(effort: Literal["low", "medium"]) -> Rung:
    """Return Sonnet's line. It stands on the ladder twice."""
    return Rung(
        label="Sonnet",
        model="claude-sonnet-5-5",
        effort=effort,
        input=2.0,
        output=10.0,
        cache_write=2.5,
        cache_write_long=4.0,
        cache_read=0.1,
    )


_LADDER: Final[tuple[Rung, ...]] = (
    Rung(
        label="Haiku",
        model="claude-haiku-5-5",
        input=0.1,
        output=0.5,
        cache_write=0.125,
        cache_write_long=0.2,
        cache_read=0.01,
        long_prompt=100_000,
        long_prompt_factor=5.0,
    ),
    _sonnet("low"),
    _sonnet("medium"),
    Rung(
        label="Opus",
        model="claude-opus-5-5",
        effort="high",
        input=4.0,
        output=20.0,
        cache_write=5.0,
        cache_write_long=8.0,
        cache_read=0.2,
    ),
)
"""Anthropic's list prices on 2026-12-03."""


class ModelSettings(_SettingsSection):
    """Models and money (TOML ``[models]``; R19, ADR-43).

    ``ladder`` goes from the cheapest model to the strongest. The monthly limit blocks
    new background jobs, not conversations, and is off if ``limit_enabled`` is false.

    The Gemini numbers are for estimates only. They are Google's list prices for the
    default models, per million tokens. The research ones are those from 2027-01-01,
    twice the ones before. ``search`` is for one Google search, ignoring the free ones.
    So the estimate is rather too high than too low.
    """

    ladder: Annotated[
        tuple[Rung, ...], Field(strict=False, min_length=1, max_length=12)
    ] = _LADDER
    limit_enabled: bool = True
    monthly_limit_usd: float = Field(default=20.0, ge=0.0, le=100_000.0)
    research_budget_usd: float = Field(default=0.25, gt=0.0, le=100.0)
    research_input: float = Field(default=1.5, ge=0.0, le=1000.0)
    research_output: float = Field(default=7.5, ge=0.0, le=1000.0)
    search: float = Field(default=0.014, ge=0.0, le=100.0)
    voice_text_input: float = Field(default=0.75, ge=0.0, le=1000.0)
    voice_audio_input: float = Field(default=3.0, ge=0.0, le=1000.0)
    voice_image_input: float = Field(default=1.0, ge=0.0, le=1000.0)
    voice_text_output: float = Field(default=4.5, ge=0.0, le=1000.0)
    voice_audio_output: float = Field(default=12.0, ge=0.0, le=1000.0)

    @model_validator(mode="after")
    def _ladder_is_in_order(self) -> Self:
        """Refuse a ladder that goes down, or one model with two prices.

        Voi starts at the bottom and may use everything that is not dearer. Both would
        go wrong quietly otherwise.
        """
        prices: dict[str, tuple[float | int | None, ...]] = {}
        dearest = 0.0
        for rung in self.ladder:
            if rung.output < dearest:
                raise ValueError("the ladder must go from the cheapest to the dearest")
            dearest = rung.output
            price = (
                rung.input,
                rung.output,
                rung.cache_write,
                rung.cache_write_long,
                rung.cache_read,
                rung.long_prompt,
                rung.long_prompt_factor,
            )
            if prices.setdefault(rung.model, price) != price:
                raise ValueError("a model on the ladder has two different prices")
        return self

    @property
    def limit(self) -> float | None:
        """The monthly limit in dollars, or ``None`` if it is off."""
        return self.monthly_limit_usd if self.limit_enabled else None


class ResearchSettings(_SettingsSection):
    """Web research (TOML ``[research]``).

    ``model`` must support Google Search. The default was listed as stable by Google on
    2026-12-02 (ADR-38).
    """

    model: NonBlankStr = "gemini-3.8-flash"


class TestingSettings(_SettingsSection):
    """How projects are tested that Voi does not know (TOML ``[testing]``; ADR-49).

    Each line of ``commands`` is a folder, two colons and a command, such as
    ``/Users/me/shop :: make test``. Voi adds a line when you allow a proposed command.
    It runs only in the locked room.
    """

    commands: Annotated[
        tuple[NonBlankStr, ...], Field(strict=False, max_length=200)
    ] = ()

    __test__ = False  # Its name starts with "Test", but it is no test.

    @property
    def by_folder(self) -> dict[str, str]:
        """Return the commands by folder."""
        parts = (line.partition(" :: ") for line in self.commands)
        return {folder.strip(): command for folder, mark, command in parts if mark}


class BrowserSettings(_SettingsSection):
    """The background browser (TOML ``[browser]``; R18, ADR-48).

    It also needs Claude to be on and Google Chrome to be installed. Each line of
    ``helpers`` is a site and then the hosts it cannot work without, such as the ones
    for its pictures. ``warned`` lists sites whose terms are known to forbid automated
    visits. You are asked before each job there. The list is short and surely not
    complete.
    """

    enabled: bool = True
    helpers: Annotated[tuple[NonBlankStr, ...], Field(strict=False)] = (
        "github.com githubassets.com githubusercontent.com",
        "wikipedia.org wikimedia.org",
        "youtube.com ytimg.com googlevideo.com gstatic.com",
        "reddit.com redditstatic.com redditmedia.com",
    )
    warned: Annotated[tuple[NonBlankStr, ...], Field(strict=False)] = (
        *("linkedin.com", "facebook.com", "instagram.com", "x.com", "amazon.com"),
        *("ticketmaster.com", "indeed.com", "tiktok.com"),
    )


class FilesSettings(_SettingsSection):
    """Where Voi may look for files (TOML ``[files]``).

    ``places`` is ``None`` until the user has been asked. An empty list is an answer
    too: nowhere.
    """

    places: (
        Annotated[tuple[NonBlankStr, ...], Field(strict=False, max_length=20)] | None
    ) = None


class NotificationSettings(_SettingsSection):
    """Spoken notification preferences (TOML ``[notifications]``).

    :ivar mode: ``"normal"`` speaks notifications when appropriate;
        ``"silent"`` holds them for later retrieval (R15.2, R15.3).
    :vartype mode: Literal["normal", "silent"]
    :ivar consolidation_window_seconds: How long to wait so that related
        notifications can be combined into one utterance. ``0`` disables
        consolidation.
    :vartype consolidation_window_seconds: int

    :invariant: ``0 <= consolidation_window_seconds <= 60``. The ceiling
        follows ``docs/LLD.md`` section 11, where notification deferral is
        about 60 seconds at most, and keeps the value finite (ADR-21).
    """

    mode: Literal["normal", "silent"] = "normal"
    consolidation_window_seconds: int = Field(default=5, ge=0, le=60)


class LoggingSettings(_SettingsSection):
    """Local log verbosity and retention (TOML ``[logging]``).

    :ivar level: Minimum severity written to the log.
    :vartype level: Literal["DEBUG", "INFO", "WARNING", "ERROR"]
    :ivar retention_days: Number of days log files are kept before deletion.
    :vartype retention_days: int

    :invariant: ``1 <= retention_days <= 3650``. The ten-year ceiling only
        keeps the value finite: ``retention_days = 999999999999`` would
        overflow :class:`datetime.timedelta` (ADR-21, D-025).
    """

    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    retention_days: int = Field(default=30, ge=1, le=3650)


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
    :ivar files: Where Voi may look for files.
    :vartype files: FilesSettings
    :ivar research: Web research.
    :vartype research: ResearchSettings
    :ivar models: The model ladder, prices and the monthly limit.
    :vartype models: ModelSettings
    :ivar notifications: Spoken notification preferences.
    :vartype notifications: NotificationSettings
    :ivar logging: Log verbosity and retention.
    :vartype logging: LoggingSettings

    :invariant: Every section satisfies its own field constraints. There are
        no cross-field constraints between sections.
    :thread safety: Instances are immutable and safe to share between
        threads and asyncio tasks.

    .. note::

       Limits that relate two settings are runtime rules applied by the
       orchestrator, not configuration validation (D-013):

       * A Claude attempt is bounded by
         ``min(agents.claude.attempt_timeout_seconds, remaining task budget)``
         (``docs/DECISIONS.md``: the attempt ceiling is "bounded by remaining
         task budget").
       * Every Claude session occupies a task slot, so at most
         ``min(agents.claude.max_concurrent_sessions, free task slots)``
         sessions run at once.

       Because of this, lowering one limit alone (for example
       ``max_concurrent_tasks = 1``) never makes the file invalid, and
       ``max_concurrent_sessions`` greater than ``max_concurrent_tasks`` is
       accepted.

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
    files: FilesSettings = Field(default_factory=FilesSettings)
    research: ResearchSettings = Field(default_factory=ResearchSettings)
    browser: BrowserSettings = Field(default_factory=BrowserSettings)
    testing: TestingSettings = Field(default_factory=TestingSettings)
    models: ModelSettings = Field(default_factory=ModelSettings)
    notifications: NotificationSettings = Field(default_factory=NotificationSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)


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
    return home / "Library" / "Application Support" / "Voi" / "config.toml"


_UNREADABLE: Final[str] = "configuration file could not be read"
"""The fixed problem for any :class:`OSError` that has no more specific text.

:func:`_read_config_bytes` uses it both for opening and for ``fstat``,
reading or closing the open descriptor.
"""


def _read_config_bytes(path: Path) -> bytes | None:
    """Read the raw configuration bytes, or report that no file exists.

    The path is opened with
    ``os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)``, so opening
    a named pipe returns at once instead of waiting for a writer. ``os.fstat``
    on the open descriptor must then report a regular file
    (``stat.S_ISREG``), which rejects a directory, FIFO or device by its
    type.

    The content is then read with ``os.read`` in a loop, because one
    ``os.read`` call may return fewer bytes than requested. The loop stops at
    end of file (an empty read) or as soon as more than
    :data:`MAX_CONFIG_BYTES` bytes have been read. Each call requests only
    the bytes still missing from a budget of ``MAX_CONFIG_BYTES + 1``: the
    bytes already read plus the bytes requested never exceed
    ``MAX_CONFIG_BYTES + 1``. A file one byte over the limit is therefore
    detected without reading the rest of it.

    "Missing" means there is no directory entry at ``path`` and no ancestor
    of ``path`` is a broken symbolic link. When ``os.open`` raises
    :class:`FileNotFoundError`, the cases are distinguished in this order:

    1. ``os.path.lexists(path)`` is ``True``: the entry itself is a broken
       symbolic link.
    2. Some element of ``path.parents`` is a symbolic link whose target
       does not exist (``os.path.islink`` is ``True`` and
       ``os.path.exists`` is ``False``), for example a ``Voi`` directory
       linked to an unmounted drive: a parent is a broken symbolic link.
    3. Otherwise the file is missing, including when ordinary parent
       directories are missing, and ``None`` is returned.

    Symbolic links are followed: a link to a regular file is read normally.

    :param path: The configuration path.
    :type path: pathlib.Path
    :returns: ``None`` when the file is missing as defined above; otherwise
        the file content, at most :data:`MAX_CONFIG_BYTES` bytes.
    :rtype: bytes | None
    :raises ConfigError: With exactly one fixed problem:

        * ``"configuration path is a broken symbolic link"`` for a dangling
          symbolic link at ``path``;
        * ``"a parent of the configuration path is a broken symbolic link"``
          when an ancestor of ``path`` is a dangling symbolic link;
        * ``"a parent of the configuration path is not a directory"`` for
          :class:`NotADirectoryError`;
        * ``"configuration file could not be read"`` for any other
          :class:`OSError` from opening, ``fstat``, reading or closing, for
          example :class:`PermissionError` or a symbolic link loop
          (``ELOOP``);
        * ``"configuration path is not a regular file"`` when ``fstat``
          reports a directory, FIFO, device or other non-regular file;
        * ``"configuration file is larger than 65536 bytes"`` when more than
          :data:`MAX_CONFIG_BYTES` bytes are available.

    :precondition: ``path`` contains no NUL character. (``os.open`` raises
        :class:`ValueError` for such a path; no file can exist there.)
    :postcondition: The file descriptor is closed on every return and every
        raise, including when ``os.fstat`` or ``os.read`` raises.
    :postcondition: The bytes already read plus the bytes requested from
        ``os.read`` never exceed ``MAX_CONFIG_BYTES + 1``.
    :postcondition: The problem texts are fixed. They never include an
        :class:`OSError` message, which could contain the path or other
        system detail; the path is carried in :attr:`ConfigError.path`.
    :postcondition: :class:`ConfigError` is raised outside any ``except``
        block, so its ``__cause__`` and ``__context__`` are ``None``.
    :side effects: Opens, reads and closes at most one file, and inspects
        the ancestors of ``path`` only after a :class:`FileNotFoundError`.
        Never creates, modifies or deletes anything.
    :complexity: ``O(len(path.parents))`` metadata lookups on the missing
        path; ``O(MAX_CONFIG_BYTES)`` bytes copied on the read path.

    .. note::

       ``os.path.lexists`` is consulted only after ``os.open`` raises
       :class:`FileNotFoundError`. ``lexists`` swallows every
       :class:`OSError`, so for a path whose parent is a regular file it
       returns ``False`` (observed on Python 3.12.14). Checking it first
       would turn that :class:`NotADirectoryError` case into "missing" and
       silently fall back to defaults.

    .. note::

       A dangling parent link must not fall back to defaults. A ``Voi``
       directory linked to an unmounted drive is a misconfiguration, and
       starting with defaults would silently ignore the user's settings
       (D-025).

    .. warning::

       Never open the path in blocking mode. Opening a FIFO for reading
       without ``O_NONBLOCK`` waits until a writer appears, which would hang
       startup.
    """
    problem: str | None = None
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
    except FileNotFoundError:
        if os.path.lexists(path):
            problem = "configuration path is a broken symbolic link"
        elif any(
            os.path.islink(parent) and not os.path.exists(parent)
            for parent in path.parents
        ):
            problem = "a parent of the configuration path is a broken symbolic link"
        else:
            return None
    except NotADirectoryError:
        problem = "a parent of the configuration path is not a directory"
    except OSError:
        problem = _UNREADABLE
    if problem is not None:
        raise ConfigError(path, (problem,))

    chunks: list[bytes] = []
    total = 0
    try:
        try:
            if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                problem = "configuration path is not a regular file"
            else:
                while total <= MAX_CONFIG_BYTES:
                    chunk = os.read(descriptor, MAX_CONFIG_BYTES + 1 - total)
                    if not chunk:
                        break
                    chunks.append(chunk)
                    total += len(chunk)
                if total > MAX_CONFIG_BYTES:
                    problem = (
                        f"configuration file is larger than {MAX_CONFIG_BYTES} bytes"
                    )
        finally:
            os.close(descriptor)
    except OSError:
        problem = _UNREADABLE
    if problem is not None:
        raise ConfigError(path, (problem,))
    return b"".join(chunks)


_TOML_POSITION: Final[re.Pattern[str]] = re.compile(
    r"\(at line (\d+), column (\d+)\)\Z"
)
"""The position suffix that ends a :class:`tomllib.TOMLDecodeError` message.

``\\Z`` anchors the match at the very end of the message, so a quoted key or
table name earlier in the message that looks like a position, such as
``"(at line 77, column 88)"``, can never be taken as the error position.
"""


def _parse_toml(data: bytes, path: Path) -> dict[str, Any]:
    """Decode configuration bytes as UTF-8 and parse them as TOML.

    :param data: The raw file content returned by :func:`_read_config_bytes`.
    :type data: bytes
    :param path: The configuration path, used only for
        :attr:`ConfigError.path`.
    :type path: pathlib.Path
    :returns: The parsed TOML document. An empty or comment-only document
        gives ``{}``.
    :rtype: dict[str, Any]
    :raises ConfigError: With exactly one fixed problem:

        * ``"configuration is not valid UTF-8"`` for
          :class:`UnicodeDecodeError`;
        * ``"invalid TOML syntax at line L, column C"`` for
          :class:`tomllib.TOMLDecodeError`, where ``L`` and ``C`` are the
          numbers from the ``"(at line L, column C)"`` suffix at the very
          end of the parser message, matched with the anchored pattern
          ``\\(at line (\\d+), column (\\d+)\\)\\Z``; or
          ``"invalid TOML syntax"`` when the message does not end with such
          a suffix;
        * ``"invalid TOML value"`` for any other :class:`ValueError`, such
          as an integer longer than Python's 4,300-digit conversion limit;
        * ``"TOML nesting too deep"`` for :class:`RecursionError`, such as
          tens of thousands of nested arrays.

    :postcondition: Only the first TOML syntax error is reported, because
        ``tomllib`` stops at the first one. (Schema validation, by contrast,
        reports every problem.)
    :postcondition: No part of the parser message other than the line and
        column numbers reaches the problem. ``tomllib`` messages quote key
        names, for example ``"Cannot declare ('SECRET',) twice"``.
    :postcondition: The position comes only from the end of the message. A
        quoted table name such as ``"(at line 77, column 88)"`` earlier in
        the message cannot supply a false position.
    :postcondition: :class:`ConfigError` is raised outside any ``except``
        block, so its ``__cause__`` and ``__context__`` are ``None``.
    :side effects: None.

    .. note::

       :class:`tomllib.TOMLDecodeError` is a subclass of :class:`ValueError`,
       so it must be handled before the general :class:`ValueError` case.
       On Python 3.12 it has no ``lineno`` or ``colno`` attribute, which is
       why the position is taken from the message suffix.
    """
    problem: str
    try:
        return tomllib.loads(data.decode("utf-8"))
    except UnicodeDecodeError:
        problem = "configuration is not valid UTF-8"
    except tomllib.TOMLDecodeError as error:
        position = _TOML_POSITION.search(str(error))
        problem = "invalid TOML syntax"
        if position is not None:
            problem += f" at line {position[1]}, column {position[2]}"
    except ValueError:
        problem = "invalid TOML value"
    except RecursionError:
        problem = "TOML nesting too deep"
    raise ConfigError(path, (problem,))


def _problems_from_validation_error(error: ValidationError) -> tuple[str, ...]:
    """Convert a Pydantic validation failure into sanitized problems.

    The function reads ``error.errors(include_input=False,
    include_context=False, include_url=False)`` and produces one problem per
    Pydantic error, in Pydantic's order:

    * An ``extra_forbidden`` error (an unknown key) becomes
      ``"<parent>: unknown key not allowed"``, where ``<parent>`` is the
      dotted location without its last element (the unknown key itself), or
      ``settings`` when the unknown key is at the document root.
    * Every other error becomes ``"<location>: <msg>"``, where
      ``<location>`` is the dotted location, or ``settings`` when the
      location is empty.

    :param error: The error raised by ``VoiSettings.model_validate``.
    :type error: pydantic.ValidationError
    :returns: The problems, one per Pydantic error.
    :rtype: tuple[str, ...]

    :precondition: ``error`` was raised while validating a
        :class:`VoiSettings` document, so every location element except the
        last element of an ``extra_forbidden`` location is a Voi schema
        field name.
    :postcondition: ``len(result) == error.error_count()``.
    :postcondition: No problem contains an ``input`` value, a ``ctx`` value
        taken from the input, or the name of an unknown key. Pydantic
        ``msg`` texts for this schema name only schema constants, such as a
        bound or the allowed literals.
    :side effects: None.
    """
    problems: list[str] = []
    for detail in error.errors(
        include_url=False, include_context=False, include_input=False
    ):
        location = detail["loc"]
        if detail["type"] == "extra_forbidden":
            # Drop the unknown key itself; it may be a pasted secret.
            location, message = location[:-1], "unknown key not allowed"
        else:
            message = detail["msg"]
        dotted = ".".join(str(part) for part in location) or "settings"
        problems.append(f"{dotted}: {message}")
    return tuple(problems)


def load_settings(path: Path) -> VoiSettings:
    """Read, parse and validate the configuration file at ``path``.

    The function composes the private helpers: :func:`_read_config_bytes`,
    then :func:`_parse_toml`, then ``VoiSettings.model_validate``. When
    :func:`_read_config_bytes` returns ``None`` there is no file, which is a
    normal first run, and ``VoiSettings()`` is returned. A
    :class:`pydantic.ValidationError` becomes
    ``ConfigError(path, _problems_from_validation_error(error))``. Any
    failure stops startup instead of continuing with partly applied settings
    (comp12 section 5).

    :param path: Location of the TOML configuration file, normally the
        result of :func:`default_config_path`.
    :type path: pathlib.Path
    :returns: The validated settings, or ``VoiSettings()`` when the file is
        missing (no directory entry at ``path`` and no broken symbolic link
        among its ancestors).
    :rtype: VoiSettings
    :raises ConfigError: If the entry at ``path`` or one of its ancestors is
        a broken symbolic link, the entry sits under a parent that is not a
        directory, cannot be opened or read, is not a regular file, or is
        larger than :data:`MAX_CONFIG_BYTES` (see :func:`_read_config_bytes`);
        if the content is not valid UTF-8 or TOML, holds an out-of-range TOML
        value or nests too deeply (see :func:`_parse_toml`); or if the
        document fails schema validation, in which case every schema problem
        is reported (see :func:`_problems_from_validation_error`).

    :precondition: Called synchronously, outside a running asyncio event
        loop. ``path`` contains no NUL character.
    :postcondition: The returned object satisfies every field constraint of
        every settings model.
    :postcondition: For a path with a directory entry, no exception other
        than :class:`ConfigError` escapes.
    :postcondition: A raised :class:`ConfigError` has ``__cause__`` and
        ``__context__`` set to ``None``; it is raised outside any ``except``
        block.
    :side effects: Opens and reads the file once; the bytes read never
        exceed ``MAX_CONFIG_BYTES + 1``. Never creates, modifies or deletes
        files.
    :thread safety: Safe to call from any thread; it shares no mutable state.
    """
    data = _read_config_bytes(path)
    if data is None:
        return VoiSettings()
    document = _parse_toml(data, path)
    problems: tuple[str, ...]
    try:
        return VoiSettings.model_validate(document)
    except ValidationError as error:
        problems = _problems_from_validation_error(error)
    raise ConfigError(path, problems)
