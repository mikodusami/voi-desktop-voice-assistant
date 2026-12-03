"""Which model does a job, and what it costs. Pure arithmetic, no phone calls.

The models stand on a ladder, cheapest first. A job says three things about itself: how
hard it is, how long it is and how easily a mistake would be noticed. Voi turns that
into a rung. It does not matter whether the job is code, a letter or a pile of receipts.

The ladder is in the settings, so a new model is a new line there and not a new design.

Requirements: R19.1, R19.2, R19.5; property P17.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from voi import config
from voi.core import models

__all__ = ["Usage", "cost_of", "first_rung", "prices_of", "reachable"]

_MILLION: Final[int] = 1_000_000


@dataclass(frozen=True)
class Usage:
    """Token counts as the provider reported them.

    - ``fresh``: input that was not in a cache.
    - ``written`` and ``written_long``: put into a cache for minutes, or for an hour.
    - ``cached``: read from a cache.
    - ``output``: what the model wrote, its thinking included.
    """

    fresh: int = 0
    written: int = 0
    written_long: int = 0
    cached: int = 0
    output: int = 0

    @property
    def prompt(self) -> int:
        """Everything the model read."""
        return self.fresh + self.written + self.written_long + self.cached

    @property
    def total(self) -> int:
        """Every token."""
        return self.prompt + self.output


def first_rung(
    needs: models.Needs | None, rungs: int, *, always_long: bool = False
) -> int:
    """Return the place on the ladder where a job starts, 0 being the cheapest.

    ``always_long`` is for work that takes many steps whatever anybody says about it.
    Nothing known about the job? Then the place for ordinary work.
    """
    top = rungs - 1
    needs = needs or models.Needs()
    if needs.wish is models.Wish.STRONGEST:
        return top
    if needs.wish is models.Wish.CHEAPEST:
        return 0
    is_long = needs.is_long or always_long
    place = {
        models.Difficulty.SIMPLE: 1 / 3 if is_long else 0.0,
        models.Difficulty.NORMAL: 2 / 3,
        models.Difficulty.HARD: 1.0,
    }[needs.difficulty]
    step = 1 if needs.hidden_mistakes else 0
    return min(round(place * top) + step, top)


def cost_of(price: config.Rung, usage: Usage) -> float:
    """Return the dollars for one request at list prices."""
    total = (
        usage.fresh * price.input
        + usage.written * price.cache_write
        + usage.written_long * price.cache_write_long
        + usage.cached * price.cache_read
        + usage.output * price.output
    ) / _MILLION
    is_big = price.long_prompt is not None and usage.prompt > price.long_prompt
    return total * (price.long_prompt_factor if is_big else 1.0)


def prices_of(ladder: Sequence[config.Rung]) -> Mapping[str, config.Rung]:
    """Return the price line for each model on the ladder."""
    return {rung.model: rung for rung in ladder}


def reachable(ladder: Sequence[config.Rung], rung: config.Rung) -> frozenset[str]:
    """Return the models a job on this rung may use: its own, and cheaper ones.

    Claude Code sometimes asks a small model for a small favour. It must never ask a
    bigger one.
    """
    return frozenset(other.model for other in ladder if other.output <= rung.output) | {
        rung.model
    }
