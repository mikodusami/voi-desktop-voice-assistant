"""The household book (R19.3, R19.4; P17)."""

import asyncio
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from store_builders import start

from voi import config
from voi.execution import ladder, purse
from voi.memory import ledger, state_store

pytestmark = pytest.mark.asyncio

PRICES = ladder.prices_of(config.ModelSettings().ladder)


class Book:
    """A book whose limit and calendar can be changed."""

    def __init__(
        self, store: state_store.StateStore, limit: float | None = 3.0
    ) -> None:
        """Open it."""
        self.limit: float | None = 3.0
        self.today = datetime(2026, 12, 31, 23, tzinfo=UTC)
        self.ledger = ledger.Ledger(store, self.read, lambda: self.today)
        self.broken = False

    def read(self) -> float | None:
        """Return the limit."""
        if self.broken:
            raise OSError
        return self.limit


async def test_jobs_at_the_same_moment_cannot_share_the_last_dollar(
    store: state_store.StateStore,
) -> None:
    """Ten ask, three fit."""
    book = Book(store)
    answers = await asyncio.gather(
        *(book.ledger.reserve("job", None, 1.0) for _ in range(10)),
        return_exceptions=True,
    )
    refused = [a for a in answers if isinstance(a, ledger.LimitReachedError)]
    assert len(refused) == 7
    assert "$3.00" in str(refused[0])
    month = await book.ledger.month()
    assert (month.known, month.held, month.unknown, month.left) == (0, 3, 3, 0)


async def test_real_costs_replace_what_was_set_aside(
    store: state_store.StateStore,
) -> None:
    """Known costs free the rest. Unknown ones keep everything counted."""
    book = Book(store)
    task, _ = await start(store)
    cheap = await book.ledger.reserve("job", task.id, 1.0)
    await book.ledger.settle(cheap, ("a",), 10, 0.25)
    strange = await book.ledger.reserve("job", task.id, 1.0)
    found = await book.ledger.of_task(task.id)
    assert found == ledger.Entry(("a",), 10, None)
    await book.ledger.settle(strange, ("a", "b"), 5, None)
    month = await book.ledger.month()
    assert (month.known, month.held, month.left) == (0.25, 1.0, 1.75)
    await book.ledger.settle(strange, ("a", "b"), 5, 0.5)
    found = await book.ledger.of_task(task.id)
    assert found == ledger.Entry(("a", "b"), 15, 0.75)
    assert await book.ledger.of_task(uuid4()) is None


async def test_conversations_count_but_are_never_refused(
    store: state_store.StateStore,
) -> None:
    """Voi does not fall silent over money. Jobs do wait."""
    book = Book(store)
    await book.ledger.record("conversation", ("voice",), 100, 5.0)
    assert (await book.ledger.month()).left == 0.0
    with pytest.raises(ledger.LimitReachedError):
        await book.ledger.reserve("research", None, 0.1)
    book.limit = None
    await book.ledger.reserve("research", None, 0.1)
    assert (await book.ledger.month()).left is None


async def test_a_new_month_is_a_new_page(store: state_store.StateStore) -> None:
    """The old page stays as it is."""
    book = Book(store)
    await book.ledger.record("conversation", (), 1, 3.0)
    book.today = datetime(2027, 1, 1, tzinfo=UTC)
    assert (await book.ledger.month()).known == 0
    await book.ledger.reserve("job", None, 3.0)


async def test_unreadable_limit_means_no_spending(
    store: state_store.StateStore,
) -> None:
    """No settings, no money."""
    book = Book(store)
    book.broken = True
    with pytest.raises(ledger.LimitReachedError, match="cannot be read"):
        await book.ledger.reserve("job", None, 0.01)


async def test_purse_is_settled_however_the_job_ends(
    store: state_store.StateStore,
) -> None:
    """Also after a crash inside, and after a job that never asked anything."""
    book = Book(store)
    task, _ = await start(store)

    async def crash() -> None:
        """Pay once and fall over."""
        async with purse.open_purse(book.ledger, "job", task.id, 1.0, PRICES) as made:
            made.pay("claude-opus-5-5", ladder.Usage(output=10_000), whole=True)
            raise RuntimeError

    with pytest.raises(RuntimeError):
        await crash()
    async with purse.open_purse(book.ledger, "job", task.id, 1.0, PRICES):
        pass
    month = await book.ledger.month()
    assert (month.known, month.held, month.unknown) == (0.2, 0.0, 0)


@pytest.mark.parametrize("times", [1, 3])
@pytest.mark.parametrize("step", ["reserve", "settle"])
async def test_cancelling_never_leaves_money_locked(
    store: state_store.StateStore, step: str, times: int
) -> None:
    """Somebody presses stop exactly while the book is being written, maybe often."""
    book = Book(store)
    writing: asyncio.Future[object]
    if step == "reserve":
        writing = asyncio.ensure_future(book.ledger.reserve("job", None, 1.0))
    else:
        entry = await book.ledger.reserve("job", None, 1.0)
        writing = asyncio.ensure_future(book.ledger.settle(entry, ("m",), 5, 0.25))
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    for _ in range(times):
        writing.cancel()
        await asyncio.sleep(0)
    with pytest.raises(asyncio.CancelledError):
        await writing
    month = await book.ledger.month()
    assert (month.known, month.held) == (0.25 if step == "settle" else 0, 0)


async def test_costs_of_many_tasks_in_one_query(store: state_store.StateStore) -> None:
    """The panel asks for all its jobs at once."""
    book = Book(store, None)
    first, _ = await start(store)
    second, _ = await start(store)
    for task, cost in ((first, 0.5), (first, 0.25), (second, None)):
        entry = await book.ledger.reserve("job", task.id, 1.0)
        await book.ledger.settle(entry, ("m",), 10, cost)
    found = await book.ledger.of_tasks([first.id, second.id, uuid4()])
    assert {key: entry.cost for key, entry in found.items()} == {
        first.id: 0.75,
        second.id: None,
    }
    assert found[first.id].tokens == 20
    assert await book.ledger.of_tasks([]) == {}
