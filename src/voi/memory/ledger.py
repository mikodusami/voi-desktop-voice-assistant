"""The household book: what Voi's work costs, and whether there is money for more.

Before a job starts, its whole budget is set aside. Three jobs that start in the same
second therefore cannot all spend the last dollar. Afterwards the real cost replaces the
amount set aside. If nobody knows the real cost, the full amount stays counted. Voi
would rather stop too early than surprise you.

These are estimates from token counts and list prices. The bill is made by the provider.

Requirements: R19.3, R19.4, R19.5; property P17.
"""

import asyncio
import json
import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Final, Literal
from uuid import UUID, uuid4

from voi.memory import state_store

__all__ = ["Entry", "Kind", "Ledger", "LimitReachedError", "Month"]

_log = logging.getLogger(__name__)

Kind = Literal["job", "research", "conversation"]
"""What money can be spent on."""

_DOLLAR: Final[int] = 1_000_000


class LimitReachedError(Exception):
    """There is no money left for this. The message is safe to show."""


@dataclass(frozen=True)
class Entry:
    """What one job cost so far. ``cost`` is ``None`` while nobody knows."""

    models: tuple[str, ...]
    tokens: int
    cost: float | None


@dataclass(frozen=True)
class Month:
    """The state of a month, in dollars.

    - ``known``: costs worked out from reported token counts.
    - ``held``: set aside for running jobs, or for ones whose cost is unknown.
    - ``unknown``: how many entries have no known cost.
    - ``limit``: the monthly limit, or ``None`` if it is off.
    """

    known: float
    held: float
    unknown: int
    limit: float | None

    @property
    def left(self) -> float | None:
        """What may still be spent, or ``None`` without a limit."""
        if self.limit is None:
            return None
        return max(0.0, self.limit - self.known - self.held)


class Ledger:
    """Keeps the book in Voi's database."""

    def __init__(
        self,
        store: state_store.StateStore,
        limit: Callable[[], float | None],
        clock: Callable[[], datetime] = lambda: datetime.now().astimezone(),
    ) -> None:
        """Remember the database and how to find the limit.

        ``limit`` is read fresh each time, so a change in the terminal works at once.
        If it raises, nothing is started: no settings, no spending.
        """
        self._store = store
        self._limit = limit
        self._clock = clock

    def _month_now(self) -> str:
        """Return this month in the user's own time zone, such as ``2026-12``."""
        return self._clock().strftime("%Y-%m")

    async def reserve(self, kind: Kind, task_id: UUID | None, budget: float) -> UUID:
        """Set a whole budget aside and return the entry's ID.

        Raises ``LimitReachedError`` if it does not fit into this month. Checking and
        writing happen in one transaction, so nobody can slip in between.

        If the caller is cancelled meanwhile, nothing stays set aside.
        """
        entry = uuid4()
        setting_aside = asyncio.ensure_future(
            self._reserve(entry, kind, task_id, budget)
        )
        try:
            await asyncio.shield(setting_aside)
        except asyncio.CancelledError:

            async def give_back() -> None:
                """Wait for the entry, and free its budget if it was written."""
                await asyncio.gather(setting_aside, return_exceptions=True)
                if not setting_aside.cancelled() and setting_aside.exception() is None:
                    await self._settle(entry, (), 0, 0.0)

            try:
                await _see_through(asyncio.ensure_future(give_back()))
            except Exception as error:  # The cancellation matters more.
                _log.error("a budget was not given back: %s", type(error).__name__)
            raise
        return entry

    async def _reserve(
        self, entry: UUID, kind: Kind, task_id: UUID | None, budget: float
    ) -> None:
        """Check the limit and write the entry. See ``reserve``."""
        now = self._clock()
        month = now.strftime("%Y-%m")
        amount = round(budget * _DOLLAR)
        try:
            limit = await asyncio.to_thread(self._limit)
        except Exception:
            raise LimitReachedError("the spending limit cannot be read") from None
        async with self._store.transaction("ledger", uuid4()) as tx:
            async with tx.connection.execute(
                "SELECT coalesce(sum(coalesce(cost, reserved)), 0) FROM spending"
                " WHERE month = ?",
                (month,),
            ) as rows:
                row = await rows.fetchone()
            used = int(row[0]) if row is not None else 0
            if limit is not None and used + amount > round(limit * _DOLLAR):
                raise LimitReachedError(
                    f"the monthly limit of ${limit:.2f} leaves no room for it"
                )
            await tx.connection.execute(
                "INSERT INTO spending VALUES (?, ?, ?, ?, ?, '', 0, ?, NULL)",
                (
                    str(entry),
                    month,
                    kind,
                    str(task_id) if task_id else None,
                    now.isoformat(),
                    amount,
                ),
            )

    async def record(
        self, kind: Kind, models: tuple[str, ...], tokens: int, cost: float
    ) -> None:
        """Write down something that already happened. No limit applies."""
        now = self._clock()
        async with self._store.transaction("ledger", uuid4()) as tx:
            await tx.connection.execute(
                "INSERT INTO spending VALUES (?, ?, ?, NULL, ?, ?, ?, 0, ?)",
                (
                    str(uuid4()),
                    now.strftime("%Y-%m"),
                    kind,
                    now.isoformat(),
                    ", ".join(models),
                    tokens,
                    round(cost * _DOLLAR),
                ),
            )

    async def settle(
        self, entry: UUID, models: tuple[str, ...], tokens: int, cost: float | None
    ) -> None:
        """Write down what it really cost. ``None`` keeps the whole budget counted.

        This finishes even if the caller is cancelled meanwhile. Otherwise the whole
        budget would stay counted for the rest of the month.
        """
        await _see_through(
            asyncio.ensure_future(self._settle(entry, models, tokens, cost))
        )

    async def _settle(
        self, entry: UUID, models: tuple[str, ...], tokens: int, cost: float | None
    ) -> None:
        """Write the cost into the entry. See ``settle``."""
        async with self._store.transaction("ledger", uuid4()) as tx:
            await tx.connection.execute(
                "UPDATE spending SET models = ?, tokens = ?, cost = ? WHERE id = ?",
                (
                    ", ".join(models),
                    tokens,
                    None if cost is None else round(cost * _DOLLAR),
                    str(entry),
                ),
            )

    async def month(self) -> Month:
        """Return this month's totals. Raises if the limit cannot be read."""
        async with self._store.connection.execute(
            "SELECT coalesce(sum(cost), 0),"
            " coalesce(sum(CASE WHEN cost IS NULL THEN reserved END), 0),"
            " count(*) - count(cost) FROM spending WHERE month = ?",
            (self._month_now(),),
        ) as rows:
            row = await rows.fetchone()
        known, held, unknown = row if row is not None else (0, 0, 0)
        limit = await asyncio.to_thread(self._limit)
        return Month(known / _DOLLAR, held / _DOLLAR, unknown, limit)

    async def of_task(self, task_id: UUID) -> Entry | None:
        """Return what one task cost in all its attempts, if anything was recorded."""
        return (await self.of_tasks((task_id,))).get(task_id)

    async def of_tasks(self, task_ids: Sequence[UUID]) -> dict[UUID, Entry]:
        """Return what each task in ``task_ids`` cost, in one database query."""
        if not task_ids:
            return {}
        async with self._store.connection.execute(
            "SELECT task_id, models, tokens, cost FROM spending"
            " WHERE task_id IN (SELECT value FROM json_each(?))"
            " ORDER BY started_at",
            (json.dumps([str(task_id) for task_id in task_ids]),),
        ) as rows:
            grouped: dict[UUID, list[tuple[str, int, int | None]]] = {}
            async for row in rows:
                grouped.setdefault(UUID(str(row[0])), []).append(
                    (str(row[1]), int(row[2]), row[3])
                )
        result: dict[UUID, Entry] = {}
        for task_id, found in grouped.items():
            names = [name for row in found for name in row[0].split(", ") if name]
            costs = [row[2] for row in found]
            result[task_id] = Entry(
                models=tuple(dict.fromkeys(names)),
                tokens=sum(row[1] for row in found),
                cost=None
                if None in costs
                else sum(c for c in costs if c is not None) / _DOLLAR,
            )
        return result


async def _see_through[T](job: asyncio.Future[T]) -> T:
    """Wait for a write that must finish, however often the wait is cancelled.

    Waiting with ``gather`` is not enough: cancelling the wait a second time would
    cancel the write too, and a budget would stay set aside for the rest of the month.
    A cancellation is passed on once the write is done. Raises the write's own error
    otherwise.
    """
    cancelled = False
    while not job.done():
        try:
            await asyncio.shield(job)
        except asyncio.CancelledError:
            cancelled = True
    if cancelled:
        if not job.cancelled() and job.exception() is not None:
            _log.error("a write failed: %s", type(job.exception()).__name__)
        raise asyncio.CancelledError
    return job.result()
