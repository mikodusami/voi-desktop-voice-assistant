"""Choosing a model and doing sums (R19.1, R19.2, R19.5; P17)."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from voi import config
from voi.core import models
from voi.execution import ladder, purse

LADDER = config.ModelSettings().ladder
HAIKU, SONNET_LOW, SONNET, OPUS = LADDER
NEEDS = st.builds(
    models.Needs,
    difficulty=st.sampled_from(models.Difficulty),
    is_long=st.booleans(),
    hidden_mistakes=st.booleans(),
    wish=st.none() | st.sampled_from(models.Wish),
)


@pytest.mark.parametrize(
    ("needs", "always_long", "rung"),
    [
        (None, False, SONNET),
        (models.Needs(difficulty=models.Difficulty.SIMPLE), False, HAIKU),
        (models.Needs(difficulty=models.Difficulty.SIMPLE), True, SONNET_LOW),
        (
            models.Needs(difficulty=models.Difficulty.SIMPLE, is_long=True),
            False,
            SONNET_LOW,
        ),
        (models.Needs(hidden_mistakes=True), False, OPUS),
        (models.Needs(difficulty=models.Difficulty.HARD), False, OPUS),
        (models.Needs(wish=models.Wish.STRONGEST), False, OPUS),
        (
            models.Needs(difficulty=models.Difficulty.HARD, wish=models.Wish.CHEAPEST),
            True,
            HAIKU,
        ),
    ],
)
def test_where_a_job_starts(
    needs: models.Needs | None, always_long: bool, rung: config.Rung
) -> None:
    """Three questions about any job, and the user's own wish before all of them."""
    place = ladder.first_rung(needs, len(LADDER), always_long=always_long)
    assert LADDER[place] == rung


@given(needs=NEEDS, rungs=st.integers(1, 12), always_long=st.booleans())
def test_every_answer_is_on_the_ladder(
    needs: models.Needs, rungs: int, always_long: bool
) -> None:
    """However long the ladder is. Harder never starts lower."""
    place = ladder.first_rung(needs, rungs, always_long=always_long)
    assert 0 <= place < rungs
    if needs.wish is None:
        harder = needs.model_copy(update={"difficulty": models.Difficulty.HARD})
        assert ladder.first_rung(harder, rungs, always_long=always_long) >= place


def test_prices() -> None:
    """Each kind of token has its price. Haiku's big prompts cost five times more."""
    million = 1_000_000
    usage = ladder.Usage(million, million, million, million, million)
    assert ladder.cost_of(SONNET, usage) == pytest.approx(2 + 2.5 + 4 + 0.1 + 10)
    small = ladder.Usage(fresh=100_000, output=1000)
    assert ladder.cost_of(HAIKU, small) == pytest.approx(0.0105)
    big = ladder.Usage(fresh=50_000, cached=50_001)
    cheap = (50_000 * 0.1 + 50_001 * 0.01) / million
    assert ladder.cost_of(HAIKU, big) == pytest.approx(5 * cheap)


def test_small_favours_only() -> None:
    """A job may use its own model and cheaper ones, never a dearer one."""
    assert ladder.reachable(LADDER, HAIKU) == {HAIKU.model}
    assert ladder.reachable(LADDER, SONNET) == {HAIKU.model, SONNET.model}
    assert OPUS.model in ladder.reachable(LADDER, OPUS)


def test_purse() -> None:
    """It counts, knows dated names and admits what it does not know."""
    made = purse.Purse(1.0, ladder.prices_of(LADDER))
    assert (made.cost, made.left) == (0.0, 1.0)
    usage = ladder.Usage(output=50_000)
    made.pay(f"{SONNET.model}-20261001", usage, whole=True)
    assert made.cost == pytest.approx(0.5)
    made.pay(f"{SONNET.model}-fast", usage, whole=True)
    assert made.cost is None
    assert made.tokens == 100_000
    made.pay(OPUS.model, ladder.Usage(output=50_000), whole=False)
    assert made.left == 0.0
    assert len(made.models) == 3
