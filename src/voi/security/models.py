"""Records used to authorise protected operations.

Only trusted application code builds these. No command payload or model output
contains any of them (SEC-INV-02).

:requirements: R07, R12, R13; properties P05 and P06.
"""

import hashlib
import json
from enum import IntEnum, StrEnum
from pathlib import PurePosixPath
from typing import Annotated, Self
from uuid import UUID

from pydantic import AfterValidator, Field, model_validator

from voi.core import models

__all__ = [
    "Allowance",
    "Approval",
    "Authorization",
    "Channel",
    "Confirmation",
    "Decision",
    "ExecutionContext",
    "Grant",
    "GrantTemplate",
    "Operation",
    "RiskLevel",
]


def _absolute(value: str) -> str:
    """Return ``value`` if it is a plain absolute path.

    :param value: A path.
    :returns: ``value`` unchanged.
    :raises ValueError: If it is relative, not in normal form, contains ``..``
        or contains a NUL.
    """
    path = PurePosixPath(value)
    if (
        not value.startswith("/")
        or value.startswith("//")
        or "\0" in value
        or ".." in path.parts
        or str(path) != value
    ):
        raise ValueError("path must be absolute and in normal form")
    return value


AbsolutePath = Annotated[str, Field(max_length=4096), AfterValidator(_absolute)]
"""An absolute path without ``..``, doubled slashes or a trailing slash."""

Paths = Annotated[tuple[AbsolutePath, ...], Field(max_length=100)]
"""A bounded list of absolute paths."""

Names = Annotated[tuple[models.Title, ...], Field(max_length=100)]
"""A bounded list of short names."""


class RiskLevel(IntEnum):
    """Actual consequence of an operation, in increasing order."""

    READ_ONLY = 1
    REVERSIBLE = 2
    CONSEQUENTIAL = 3
    PRIVILEGED = 4


class GrantTemplate(models.Record):
    """What a new task may do. Built from local configuration by Voi.

    The default allows nothing.

    :ivar maximum_risk: Never ``PRIVILEGED``, which the MVP always denies.
    """

    allowed_tools: Names = ()
    readable_paths: Paths = ()
    writable_paths: Paths = ()
    allowed_domains: Names = ()
    maximum_risk: RiskLevel = RiskLevel.READ_ONLY
    any_site: bool = False
    """Whether a browser job may name its own public sites.

    The grant then lists them.
    """
    lifetime_seconds: int = Field(default=86_400, ge=1, le=604_800)

    @model_validator(mode="after")
    def _check_risk(self) -> Self:
        """Refuse a grant of privileged authority.

        :returns: ``self``.
        :raises ValueError: If ``maximum_risk`` is ``PRIVILEGED``.
        """
        if self.maximum_risk is RiskLevel.PRIVILEGED:
            raise ValueError("privileged operations cannot be granted")
        return self


class Allowance(models.Record):
    """The most one kind of job ever needs, whatever the template would allow.

    A test run needs no server, and research needs no folder. So they do not get one.
    """

    tools: Names
    domains: Names = ()
    risk: RiskLevel = RiskLevel.READ_ONLY
    any_site: bool = False


class Grant(GrantTemplate):
    """Authority held by one task until it expires or is revoked."""

    id: UUID
    task_id: UUID
    created_at: models.UtcDatetime
    expires_at: models.UtcDatetime
    revoked_at: models.UtcDatetime | None = None
    policy_version: int = 1


class ExecutionContext(models.Record):
    """Identity of the execution asking for an operation, set by Voi."""

    task_id: UUID
    attempt_id: UUID
    revision: int


class Operation(models.Record):
    """One exact action, described by the trusted tool that will perform it.

    :ivar risk: Classified from the actual arguments, not only the tool.
    :ivar sensitive: Whether confirmation must come from the local terminal.
    :ivar arguments: Everything else that changes the effect, such as ``argv``
        or a content hash. It is part of the hash and is never stored.
    :ivar summary: A short description for the user, without secrets.
    """

    tool: models.Title
    risk: RiskLevel
    summary: models.Title
    reads: Paths = ()
    writes: Paths = ()
    domains: Names = ()
    arguments: Annotated[tuple[str, ...], Field(max_length=1000)] = ()
    sensitive: bool = False

    def digest(self, context: ExecutionContext) -> str:
        """Return a hash that identifies this action by this execution.

        :param context: The execution asking for it.
        :returns: 64 lowercase hexadecimal characters.
        """
        content = [context.model_dump(mode="json"), self.model_dump(mode="json")]
        encoded = json.dumps(content, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("utf-8", "surrogatepass")).hexdigest()


class Channel(StrEnum):
    """How the user answered a confirmation."""

    VOICE = "voice"
    TERMINAL = "terminal"


class Approval(StrEnum):
    """Where a yes to changed files came from. The voice model is not among them.

    ``VOICE`` is speech that this Mac understood by itself. ``STANDING`` is an
    arrangement the user made earlier for one project.
    """

    BUTTON = "button"
    TERMINAL = "terminal"
    VOICE = "voice"
    STANDING = "standing"


class Confirmation(models.Record):
    """A request for the user to approve one exact operation, once.

    :ivar required_channel: ``TERMINAL`` refuses a spoken answer.
    :ivar answered_at: When the user approved or declined.
    :ivar consumed_at: When the approval was used. It cannot be used again.
    """

    id: UUID
    task_id: UUID
    operation_hash: str
    summary: models.Title
    risk: RiskLevel
    required_channel: Channel
    created_at: models.UtcDatetime
    expires_at: models.UtcDatetime
    approved: bool | None = None
    answered_at: models.UtcDatetime | None = None
    consumed_at: models.UtcDatetime | None = None


class Decision(StrEnum):
    """Outcome of an authorisation check."""

    ALLOW = "allow"
    DENY = "deny"
    CONFIRM = "confirm"


class Authorization(models.Record):
    """The answer for one operation. It is not a reusable permission."""

    decision: Decision
    reason: str
    confirmation_id: UUID | None = None
