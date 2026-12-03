"""One job's wallet. Filled before the job starts, emptied request by request.

The gatekeeper pays from it after each answer and refuses the next request when it is
empty, or when an answer's price is unknown. A request that is already on its
way can still go a little over, because nobody knows the length of an answer before it
has been written.

Requirements: R19.2, R19.3; property P17.
"""

import re
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from uuid import UUID

from voi import config
from voi.execution import ladder
from voi.memory import ledger

__all__ = ["Purse", "open_purse"]


class Purse:
    """A budget in dollars, and what is known to have been spent."""

    def __init__(self, budget: float, prices: Mapping[str, config.Rung]) -> None:
        """Fill it. ``prices`` has a line for every model with a known price."""
        self._prices = prices
        self._used: dict[str, None] = {}
        self.budget = budget
        self.spent = 0.0
        self.tokens = 0
        self.is_complete = True
        """Whether every answer came with usable numbers and a known price."""

    @property
    def left(self) -> float:
        """What may still be spent."""
        return max(0.0, self.budget - self.spent)

    @property
    def models(self) -> tuple[str, ...]:
        """The models that answered, in order."""
        return tuple(self._used)

    @property
    def cost(self) -> float | None:
        """The total, or ``None`` if a part of it is unknown."""
        return self.spent if self.is_complete else None

    def knows(self, model: object) -> bool:
        """Whether a model has a known price. Anything else could not be counted."""
        return isinstance(model, str) and self._price(model) is not None

    def pay(self, model: str | None, usage: ladder.Usage, *, whole: bool) -> None:
        """Note one answer. ``whole`` says that its numbers are final."""
        price = self._price(model or "")
        if model is not None:
            self._used[model] = None
        self.tokens += usage.total
        if price is not None:
            self.spent += ladder.cost_of(price, usage)
        if price is None or not whole:
            self.is_complete = False

    def _price(self, model: str) -> config.Rung | None:
        """Find the price line. Anthropic may answer with a date after the name."""
        for name, price in self._prices.items():
            if model == name or re.fullmatch(re.escape(name) + r"-\d{8}", model):
                return price
        return None


@asynccontextmanager
async def open_purse(
    book: ledger.Ledger,
    kind: ledger.Kind,
    task_id: UUID,
    budget: float,
    prices: Mapping[str, config.Rung],
) -> AsyncIterator[Purse]:
    """Set a budget aside, hand over the purse and write down the cost at the end.

    Raises ``LimitReachedError`` if the month has no room for it. However the job ends,
    what is known gets written down.
    """
    entry = await book.reserve(kind, task_id, budget)
    purse = Purse(budget, prices)
    try:
        yield purse
    finally:
        await book.settle(entry, purse.models, purse.tokens, purse.cost)
