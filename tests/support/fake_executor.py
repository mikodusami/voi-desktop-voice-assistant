"""A scripted executor for orchestrator tests.

It follows the :class:`voi.orchestration.executor.TaskExecutor` contract. The
task's title selects the behaviour.
"""

import asyncio
from typing import Any
from uuid import UUID

from store_builders import NOW, make_result

from voi.core.models import ExecutionAttempt, ExecutionResult, Task
from voi.orchestration.executor import CancellationToken


class FakeExecutor:
    """Runs attempts that wait until a test releases or stops them.

    Behaviours by first word of the task title:

    - ``work``: waits for release, and stops when asked.
    - ``late``: when asked to stop, reports success anyway.
    - ``stubborn``: ignores the request; a forced stop works.
    - ``zombie``: ignores the request and cannot be stopped until
      :attr:`killable` is set.
    - ``hang``: like ``zombie``, and the forced stop itself never returns.
    - ``crash``: raises at once; nothing is left running.
    - ``lost``: raises at once; its process cannot be verified until
      :attr:`killable` is set.
    - ``liar``: claims that the forced stop worked but carries on until its
      coroutine is cancelled.
    - ``immortal``: like ``liar``, and ignores that cancellation too.
    - ``wrong``: returns a result that belongs to another attempt.

    :ivar started: Tasks in the order their attempts began.
    :ivar running: Titles of the attempts that are running now.
    :ivar peak: The most attempts that ever ran at once.
    :ivar killable: Whether ``zombie`` and ``lost`` attempts can be stopped.
    """

    def __init__(self) -> None:
        """Create an executor with nothing running."""
        self.started: list[Task] = []
        self.running: list[str] = []
        self.peak = 0
        self.killable = False
        self.interrupted: list[UUID] = []
        self._released: dict[str, asyncio.Event] = {}
        self._forced: dict[UUID, asyncio.Event] = {}
        self._kinds: dict[UUID, str] = {}

    def release(self, title: str) -> None:
        """Let the attempts of the task called ``title`` succeed."""
        self._released.setdefault(title, asyncio.Event()).set()

    async def execute(
        self, task: Task, attempt: ExecutionAttempt, cancellation: CancellationToken
    ) -> ExecutionResult:
        """Perform an attempt as its task's title says."""
        kind = task.title.split()[0]
        self._kinds[attempt.id] = kind
        self.started.append(task)
        self.running.append(task.title)
        self.peak = max(self.peak, len(self.running))
        try:
            return await self._perform(kind, task, attempt, cancellation)
        finally:
            self.running.remove(task.title)

    async def _perform(
        self,
        kind: str,
        task: Task,
        attempt: ExecutionAttempt,
        cancellation: CancellationToken,
    ) -> ExecutionResult:
        """Wait for whatever ends this kind of attempt."""
        if kind in {"crash", "lost"}:
            raise RuntimeError("secret-in-message")
        if kind == "wrong":
            return make_result(attempt, attempt_id=UUID(int=7))
        released = self._released.setdefault(task.title, asyncio.Event())
        if kind in {"liar", "immortal"}:
            while not released.is_set():
                try:
                    await released.wait()
                except asyncio.CancelledError:
                    if kind == "liar":
                        raise
            return make_result(attempt)
        forced = self._forced.setdefault(attempt.id, asyncio.Event())
        waits: list[asyncio.Future[Any]] = [
            asyncio.ensure_future(released.wait()),
            asyncio.ensure_future(forced.wait()),
        ]
        if kind in {"work", "late"}:
            waits.append(asyncio.ensure_future(cancellation.wait()))
        try:
            await asyncio.wait(waits, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for wait in waits:
                wait.cancel()
        success = released.is_set() or kind == "late"
        return make_result(attempt, success=success, finished_at=NOW)

    async def interrupt(self, attempt_id: UUID) -> bool:
        """Force an attempt to stop, if its kind allows it."""
        self.interrupted.append(attempt_id)
        kind = self._kinds.get(attempt_id, "gone")
        if kind == "hang":
            await asyncio.sleep(3600)
        if kind in {"zombie", "lost"} and not self.killable:
            return False
        self._forced.setdefault(attempt_id, asyncio.Event()).set()
        return True
