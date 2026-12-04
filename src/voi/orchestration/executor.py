"""The contract between the orchestrator and whatever performs a task.

Real executors (Claude, research, terminal) arrive with T07 and T09. Tests use
a fake that follows the same contract.

:requirements: R05, R06, R16.
"""

import asyncio
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from voi.core import models
from voi.security import models as security_models

__all__ = ["CancellationToken", "ExecutorPolicy", "TaskExecutor"]


class CancellationToken:
    """Tells one execution that it should stop at the next safe point."""

    def __init__(self) -> None:
        """Create a token that has not been cancelled."""
        self._event = asyncio.Event()

    @property
    def is_cancelled(self) -> bool:
        """Whether a stop has been requested."""
        return self._event.is_set()

    def cancel(self) -> None:
        """Request a stop. Repeated calls are harmless."""
        self._event.set()

    async def wait(self) -> None:
        """Wait until a stop is requested."""
        await self._event.wait()


class TaskExecutor(Protocol):
    """Performs task attempts."""

    async def execute(
        self,
        task: models.Task,
        attempt: models.ExecutionAttempt,
        cancellation: CancellationToken,
    ) -> models.ExecutionResult:
        """Perform one attempt.

        :param task: The task as it was when the attempt started.
        :param attempt: The attempt to perform.
        :param cancellation: Set when the attempt should stop.
        :returns: The outcome. Returning means that nothing the attempt started
            is still running.
        :raises Exception: Any error. Raising does *not* imply that the
            execution has ended; the orchestrator then calls :meth:`interrupt`.
        """
        ...

    async def interrupt(self, attempt_id: UUID) -> bool:
        """Force an attempt to stop and verify that it did.

        It must be safe to call repeatedly, for attempts that already ended and
        for attempts started by an earlier Voi process.

        :param attempt_id: The attempt to stop.
        :returns: ``True`` only if nothing the attempt started is running.
        """
        ...


@dataclass(frozen=True)
class ExecutorPolicy:
    """An executor and the limits that apply to it.

    :ivar executor: The implementation.
    :ivar max_concurrent: Most live attempts of this executor at once, or
        ``None`` for the overall task limit only.
    :ivar attempt_timeout_seconds: Ceiling for one attempt, or ``None`` for the
        task budget only. The smaller of the two applies (ADR-18).
    :ivar counts_as: Another executor's ID, if both share its ``max_concurrent``.
    :ivar max_tool_calls: How many checked steps a task may take, or ``None`` for the
        usual number.
    :ivar allowance: Cuts every grant for this executor down to what it needs.
    """

    executor: TaskExecutor
    max_concurrent: int | None = None
    attempt_timeout_seconds: float | None = None
    allowance: security_models.Allowance | None = None
    counts_as: str | None = None
    max_tool_calls: int | None = None
