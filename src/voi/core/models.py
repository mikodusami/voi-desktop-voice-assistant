"""Domain records shared by every Voi component.

A :class:`Task` is what the user wants. An :class:`ExecutionAttempt` is one try
at doing it. A :class:`Command` asks for a change and may be rejected. An
:class:`Event` records something that has already been committed.

Every record is immutable and fully validated. To change one, build a new
validated copy with :meth:`Record.evolve`; Pydantic's ``model_copy`` skips
validation and must not be used for this.

.. important::

   Identity, revision, state and permissions are assigned by the application.
   Command payloads, which a model may propose, have no fields for them and
   reject unknown keys.

:requirements: R05, R06, R11, R16; properties P02, P03, P04 and P11.

.. seealso::

   ``docs/LLD.md`` sections 1 and 2.
"""

import hashlib
import json
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Any, Final, Literal, Self
from uuid import UUID

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

__all__ = [
    "TERMINAL_STATUSES",
    "Artifact",
    "AttemptStatus",
    "CancelAllTasks",
    "CancelTask",
    "Command",
    "CommandSource",
    "CreateTask",
    "Difficulty",
    "Event",
    "EventType",
    "ExecutionAttempt",
    "ExecutionBudget",
    "ExecutionResult",
    "ModifyTask",
    "Needs",
    "RetryTask",
    "Task",
    "TaskContext",
    "TaskPriority",
    "TaskStatus",
    "Wish",
]


def _to_utc(value: datetime) -> datetime:
    """Return ``value`` converted to UTC.

    :param value: A timezone-aware datetime.
    :returns: The same instant in UTC.
    """
    return value.astimezone(UTC)


UtcDatetime = Annotated[AwareDatetime, AfterValidator(_to_utc)]
"""A timezone-aware datetime, stored in UTC. Naive datetimes are rejected."""

Title = Annotated[str, StringConstraints(min_length=1, max_length=200, pattern=r"\S")]
"""Short non-blank text."""

Text = Annotated[str, StringConstraints(min_length=1, max_length=20_000, pattern=r"\S")]
"""Long non-blank text, bounded so that one record cannot grow without limit."""

Folder = Annotated[
    str, StringConstraints(min_length=2, max_length=4096, pattern=r"^/[^\x00]*$")
]
"""An absolute path, chosen by Voi and never by a model."""

Constraints = Annotated[tuple[Text, ...], Field(max_length=50)]
"""Restrictions the user attached to an objective."""

Positive = Annotated[int, Field(ge=1)]
"""An integer of at least 1."""


class Record(BaseModel):
    """Base for every domain record: immutable, strict and closed to extra keys."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    def evolve(self, **changes: Any) -> Self:
        """Return a validated copy with ``changes`` applied.

        :param changes: Field values to replace.
        :returns: A new record of the same type.
        :raises pydantic.ValidationError: If the result is invalid or a name in
            ``changes`` is not a field.
        """
        return type(self).model_validate({**dict(self), **changes})


class TaskStatus(StrEnum):
    """Lifecycle state of a task. Legal moves are in ``voi.core.transitions``."""

    QUEUED = "queued"
    RUNNING = "running"
    BLOCKED = "blocked"
    CANCELLING = "cancelling"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    FAILED = "failed"
    INTERRUPTED = "interrupted"


TERMINAL_STATUSES: Final[frozenset[TaskStatus]] = frozenset(
    {TaskStatus.CANCELLED, TaskStatus.COMPLETED}
)
"""Statuses a task never leaves. ``FAILED`` can still be retried."""


class TaskPriority(StrEnum):
    """Scheduling priority. It never grants permissions or pre-empts other work."""

    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class AttemptStatus(StrEnum):
    """State of one execution attempt, separate from the task's state.

    ``RUNNING`` means the execution may still be alive, including when nobody
    has been able to verify that it stopped. Every other value means it has
    verifiably ended.
    """

    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    INTERRUPTED = "interrupted"


class ExecutionBudget(Record):
    """Limits that apply to a task across all of its attempts.

    :ivar max_duration_seconds: Wall-clock limit; default 30 minutes.
    :ivar max_tool_calls: Tool call limit.
    :ivar max_model_calls: Model call limit.
    :ivar max_turns: Agent turn limit.
    :ivar max_cost_usd: Optional spending limit. Best effort only, because
        providers may report cost late (ADR-16).
    :ivar max_retries: Automatic retries of known-safe transient failures.
    """

    max_duration_seconds: int = Field(default=1800, ge=1, le=86_400)
    max_tool_calls: int = Field(default=50, ge=0, le=10_000)
    max_model_calls: int = Field(default=25, ge=0, le=10_000)
    max_turns: int = Field(default=25, ge=1, le=500)
    max_cost_usd: Decimal | None = Field(default=None, ge=0, allow_inf_nan=False)
    max_retries: int = Field(default=1, ge=0, le=1)


class Difficulty(StrEnum):
    """How much thinking a job needs."""

    SIMPLE = "simple"
    NORMAL = "normal"
    HARD = "hard"


class Wish(StrEnum):
    """What the user explicitly asked for, if anything."""

    CHEAPEST = "cheapest"
    STRONGEST = "strongest"


class Needs(Record):
    """What a job demands, whatever kind of work it is.

    The voice model fills this in. It names no model, no price and no limit, and Voi
    decides what follows from it (R19.5).

    - ``is_long``: many steps or a lot to read, rather than one quick answer.
    - ``hidden_mistakes``: a wrong result would be costly and nobody would notice.
    """

    difficulty: Difficulty = Difficulty.NORMAL
    is_long: bool = False
    hidden_mistakes: bool = False
    wish: Wish | None = None


class TaskContext(Record):
    """What was open when a job was given. Written once and never changed (R10.3).

    ``document`` is set only for a file inside the allowed places, and ``content_hash``
    is its fingerprint at that moment, so that later changes can be noticed.
    """

    app: Title
    title: Annotated[str, StringConstraints(max_length=300)] | None = None
    document: Folder | None = None
    content_hash: (
        Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")] | None
    ) = None
    captured_at: UtcDatetime


Sites = Annotated[
    tuple[
        Annotated[
            str, StringConstraints(pattern=r"^([a-z0-9-]{1,63}\.)+[a-z0-9-]{2,63}$")
        ],
        ...,
    ],
    Field(max_length=10),
]
"""Plain names of public websites, such as ``example.com``."""

InputTasks = Annotated[tuple[UUID, ...], Field(max_length=5)]
"""Earlier completed tasks whose saved reports are staged as read-only inputs."""


class Task(Record):
    """An objective delegated by the user.

    :ivar revision: Version of the *objective*. It rises only when the user
        changes what is wanted.
    :ivar state_version: Version of the *record*. It rises on every stored
        change and detects concurrent updates.
    :ivar active_attempt_id: The attempt that may still be executing, or
        ``None`` when no execution can be alive. Capacity is held while it is
        set.
    :ivar redirect_pending: The old attempt is being stopped so that a revised
        objective can be queued. The task must not end as cancelled meanwhile.
    :ivar permission_grant_id: Grant assigned by the application. The grants
        table arrives with T05.
    :ivar context_id: Originating context. The context tables arrive with T10.
    :ivar folder: The one folder this task is about. It never changes, so the task
        cannot wander off to another one (R10.3).
    :ivar context: What was open when the task was given. It never changes either.
    :ivar continues: The change set that an editing job starts from, if any.
    :ivar needs: How hard and long the job is. It decides the model.
    :ivar sites: The public websites a browser job may open. They never change.

    :invariant: ``RUNNING`` and ``CANCELLING`` have an active attempt.
    :invariant: ``QUEUED``, ``CANCELLED``, ``COMPLETED`` and ``FAILED`` have
        none, so none of them can be reported while execution may be alive.
    :invariant: ``completed_at`` is set exactly when the status is
        ``COMPLETED``.
    """

    id: UUID
    title: Title
    objective: Text
    constraints: Constraints = ()
    status: TaskStatus = TaskStatus.QUEUED
    priority: TaskPriority = TaskPriority.NORMAL
    executor_id: Title | None = None
    context_id: UUID | None = None
    permission_grant_id: UUID | None = None
    budget: ExecutionBudget = Field(default_factory=ExecutionBudget)
    revision: Positive = 1
    state_version: Positive = 1
    active_attempt_id: UUID | None = None
    redirect_pending: bool = False
    folder: Folder | None = None
    context: TaskContext | None = None
    continues: UUID | None = None
    needs: Needs | None = None
    sites: Sites = ()
    input_tasks: InputTasks = ()
    created_at: UtcDatetime
    updated_at: UtcDatetime
    completed_at: UtcDatetime | None = None

    @model_validator(mode="after")
    def _check_consistency(self) -> Self:
        """Enforce the invariants in the class docstring.

        :returns: ``self``.
        :raises ValueError: If the fields contradict each other.
        """
        active = self.active_attempt_id is not None
        if self.status in {TaskStatus.RUNNING, TaskStatus.CANCELLING} and not active:
            raise ValueError("status requires an active attempt")
        if active and self.status in {
            TaskStatus.QUEUED,
            TaskStatus.CANCELLED,
            TaskStatus.COMPLETED,
            TaskStatus.FAILED,
        }:
            raise ValueError("status forbids an active attempt")
        if (self.status is TaskStatus.COMPLETED) != (self.completed_at is not None):
            raise ValueError("completed_at must be set exactly when completed")
        if self.redirect_pending and self.status in TERMINAL_STATUSES:
            raise ValueError("a terminal task cannot have a pending redirect")
        if self.updated_at < self.created_at:
            raise ValueError("updated_at precedes created_at")
        return self


class Artifact(Record):
    """Metadata for a tangible output. The content itself stays on disk.

    :ivar content_hash: Lowercase hexadecimal SHA-256 of the content, if known.
    """

    id: UUID
    task_id: UUID
    attempt_id: UUID
    name: Title
    path: Annotated[str, StringConstraints(min_length=1, max_length=4096)]
    media_type: Title
    content_hash: (
        Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")] | None
    ) = None
    created_at: UtcDatetime


class ExecutionResult(Record):
    """What an executor reported when an attempt ended.

    A reported success is evidence. The store accepts it as the task's outcome
    only if the attempt and revision are still current (P03).

    :invariant: Every artifact belongs to this task and attempt.
    :invariant: ``error`` is set exactly when ``success`` is ``False``.
    """

    task_id: UUID
    attempt_id: UUID
    revision: Positive
    success: bool
    summary: Text
    artifacts: Annotated[tuple[Artifact, ...], Field(max_length=1000)] = ()
    error: Text | None = None
    side_effects: Annotated[tuple[Text, ...], Field(max_length=1000)] = ()
    verification: Text | None = None
    finished_at: UtcDatetime

    @model_validator(mode="after")
    def _check_consistency(self) -> Self:
        """Enforce the invariants in the class docstring.

        :returns: ``self``.
        :raises ValueError: If the fields contradict each other.
        """
        if self.success == (self.error is not None):
            raise ValueError("error must be set exactly when the result is a failure")
        for artifact in self.artifacts:
            if (artifact.task_id, artifact.attempt_id) != (
                self.task_id,
                self.attempt_id,
            ):
                raise ValueError("artifact belongs to another task or attempt")
        return self


class ExecutionAttempt(Record):
    """One execution of one task revision.

    :invariant: ``finished_at`` is set exactly when the status is not
        ``RUNNING``.
    :invariant: A result belongs to this attempt and is only present once it
        has finished.
    """

    id: UUID
    task_id: UUID
    task_revision: Positive
    attempt_number: Positive
    executor_id: Title
    external_session_id: Title | None = None
    status: AttemptStatus = AttemptStatus.RUNNING
    started_at: UtcDatetime
    finished_at: UtcDatetime | None = None
    result: ExecutionResult | None = None

    @model_validator(mode="after")
    def _check_consistency(self) -> Self:
        """Enforce the invariants in the class docstring.

        :returns: ``self``.
        :raises ValueError: If the fields contradict each other.
        """
        running = self.status is AttemptStatus.RUNNING
        if running != (self.finished_at is None):
            raise ValueError("finished_at must be set exactly when finished")
        if self.result is not None:
            if running:
                raise ValueError("a running attempt cannot have a result")
            if (self.result.task_id, self.result.attempt_id) != (self.task_id, self.id):
                raise ValueError("result belongs to another attempt")
        return self


class CommandSource(StrEnum):
    """Trusted origin of a command, assigned by the receiving component."""

    VOICE = "voice"
    CLI = "cli"
    SYSTEM = "system"


class CreateTask(Record):
    """Ask for a new task."""

    type: Literal["create_task"] = "create_task"
    title: Title
    objective: Text
    constraints: Constraints = ()
    priority: TaskPriority = TaskPriority.NORMAL
    preferred_executor: Title | None = None
    folder: Folder | None = None
    context: TaskContext | None = None
    continues: UUID | None = None
    needs: Needs | None = None
    sites: Sites = ()
    input_tasks: InputTasks = ()


class ModifyTask(Record):
    """Ask to change a task's objective, which creates a new revision."""

    type: Literal["modify_task"] = "modify_task"
    task_id: UUID
    instruction: Text


class CancelTask(Record):
    """Ask to cancel one task."""

    type: Literal["cancel_task"] = "cancel_task"
    task_id: UUID


class RetryTask(Record):
    """Ask to queue a failed or interrupted task again."""

    type: Literal["retry_task"] = "retry_task"
    task_id: UUID


class CancelAllTasks(Record):
    """Ask to cancel every unfinished task."""

    type: Literal["cancel_all"] = "cancel_all"


CommandPayload = Annotated[
    CreateTask | ModifyTask | CancelTask | RetryTask | CancelAllTasks,
    Field(discriminator="type"),
]
"""Every state-changing request. The ``type`` field selects the schema."""


class Command(Record):
    """A request to change state, with identity assigned by the application.

    :ivar id: Stays the same when the same request is delivered again.
    """

    id: UUID
    correlation_id: UUID
    source: CommandSource
    payload: CommandPayload
    created_at: UtcDatetime

    def request_hash(self) -> str:
        """Return a SHA-256 over the source and payload.

        Delivery details (``correlation_id``, ``created_at`` and what was open at that
        moment) are excluded,
        so a redelivered request hashes the same and a different request that
        reuses the ID does not (P04).

        :returns: 64 lowercase hexadecimal characters.
        """
        content = {
            "source": self.source.value,
            "payload": self.payload.model_dump(mode="json", exclude={"context"}),
        }
        encoded = json.dumps(content, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode()).hexdigest()


class EventType(StrEnum):
    """Committed facts about tasks. Later tasks add their own types."""

    TASK_CREATED = "task.created"
    TASK_MODIFIED = "task.modified"
    TASK_QUEUED = "task.queued"
    TASK_RUNNING = "task.running"
    TASK_BLOCKED = "task.blocked"
    TASK_CANCELLING = "task.cancelling"
    TASK_CANCELLED = "task.cancelled"
    TASK_COMPLETED = "task.completed"
    TASK_FAILED = "task.failed"
    TASK_INTERRUPTED = "task.interrupted"
    ATTEMPT_FINISHED = "attempt.finished"
    RESULT_DISCARDED = "attempt.result_discarded"


class EventPayload(Record):
    """Details of a task event.

    It holds states only, never the objective or any output, so the event
    history can be shown or logged without exposing user content.
    """

    previous_status: TaskStatus | None = None
    status: TaskStatus
    attempt_status: AttemptStatus | None = None


class Event(Record):
    """A committed fact.

    :ivar sequence: Position in the event history, assigned by the store.
    """

    id: UUID
    sequence: Positive
    type: EventType
    correlation_id: UUID
    task_id: UUID
    revision: Positive
    attempt_id: UUID | None = None
    source: Title
    payload: EventPayload
    occurred_at: UtcDatetime
