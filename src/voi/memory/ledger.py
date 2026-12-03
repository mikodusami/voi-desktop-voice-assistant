"""The household book: what Voi's work costs, and whether there is money for more.

Before a job starts, its whole budget is set aside. Three jobs that start in the same
second therefore cannot all spend the last dollar. Afterwards the real cost replaces the
amount set aside. If nobody knows the real cost, the full amount stays counted. Voi
would rather stop too early than surprise you.

These are estimates from token counts and list prices. The bill is made by the provider.

Requirements: R19.3, R19.4, R19.5; property P17.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Final, Literal
from uuid import UUID, uuid4

from voi.memory import state_store

__all__ = ["Entry", "Kind", "Ledger", "LimitReachedError", "Month"]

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
        """
        entry = uuid4()
        month = self._month_now()
        amount = round(budget * _DOLLAR)
        try:
            limit = self._limit()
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
                    self._clock().isoformat(),
                    amount,
                ),
            )
        return entry

    async def record(
        self, kind: Kind, models: tuple[str, ...], tokens: int, cost: float
    ) -> None:
        """Write down something that already happened. No limit applies."""
        async with self._store.transaction("ledger", uuid4()) as tx:
            await tx.connection.execute(
                "INSERT INTO spending VALUES (?, ?, ?, NULL, ?, ?, ?, 0, ?)",
                (
                    str(uuid4()),
                    self._month_now(),
                    kind,
                    self._clock().isoformat(),
                    ", ".join(models),
                    tokens,
                    round(cost * _DOLLAR),
                ),
            )

    async def settle(
        self, entry: UUID, models: tuple[str, ...], tokens: int, cost: float | None
    ) -> None:
        """Write down what it really cost. ``None`` keeps the whole budget counted."""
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
        return Month(known / _DOLLAR, held / _DOLLAR, unknown, self._limit())

    async def of_task(self, task_id: UUID) -> Entry | None:
        """Return what one task cost in all its attempts, if anything was recorded."""
        async with self._store.connection.execute(
            "SELECT models, tokens, cost FROM spending WHERE task_id = ?"
            " ORDER BY started_at",
            (str(task_id),),
        ) as rows:
            found = list(await rows.fetchall())
        if not found:
            return None
        names = [name for row in found for name in row[0].split(", ") if name]
        costs = [row[2] for row in found]
        return Entry(
            models=tuple(dict.fromkeys(names)),
            tokens=sum(row[1] for row in found),
            cost=None if None in costs else sum(costs) / _DOLLAR,
        )
