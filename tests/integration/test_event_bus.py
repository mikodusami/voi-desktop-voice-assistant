"""Tests for :mod:`voi.events.bus` with a real store (R11, P11)."""

import asyncio
from collections.abc import Sequence
from contextlib import aclosing

import pytest
from store_builders import CORRELATION, make_task, start

from voi.core.models import Event
from voi.events.bus import EventBus
from voi.memory.state_store import StateStore

pytestmark = pytest.mark.asyncio


def _bus(store: StateStore) -> EventBus:
    """Return a bus connected to ``store``."""
    bus = EventBus(store.events_after)
    store.set_commit_listener(bus.notify)
    return bus


async def _take(bus: EventBus, count: int, after: int = 0) -> list[Event]:
    """Return the next ``count`` events, then unsubscribe."""
    events: list[Event] = []
    async with aclosing(bus.subscribe(after)) as stream:
        async for event in stream:
            events.append(event)
            if len(events) == count:
                break
    return events


async def test_every_subscriber_gets_past_and_live_events(store: StateStore) -> None:
    """Subscribers see earlier events, then new ones, in order."""
    bus = _bus(store)
    await start(store)
    async with asyncio.timeout(5), asyncio.TaskGroup() as group:
        takers = [group.create_task(_take(bus, 4)) for _ in range(3)]
        await asyncio.sleep(0)
        await start(store)

    for taker in takers:
        assert [event.sequence for event in taker.result()] == [1, 2, 3, 4]


async def test_subscriber_resumes_after_sequence(store: StateStore) -> None:
    """A restarted subscriber continues from the last event it handled."""
    bus = _bus(store)
    await start(store)
    await start(store)

    assert [event.sequence for event in await _take(bus, 2, after=2)] == [3, 4]


async def test_slow_subscriber_loses_nothing(store: StateStore) -> None:
    """Hundreds of commits while a subscriber is busy are all delivered once."""
    bus = _bus(store)
    await start(store)
    seen: list[int] = []
    async with asyncio.timeout(20), aclosing(bus.subscribe(0)) as stream:
        async for event in stream:
            seen.append(event.sequence)
            if len(seen) == 1:
                for _ in range(250):
                    async with store.transaction("test", CORRELATION) as tx:
                        await tx.add_task(make_task())
            if len(seen) == 252:
                break

    assert seen == list(range(1, 253))


async def test_commit_during_read_is_not_missed() -> None:
    """A commit that lands while the subscriber is reading still wakes it."""
    reads = 0
    bus: EventBus

    async def read(_after: int, _limit: int) -> tuple[Event, ...]:
        """Return nothing, but announce a commit during the first read."""
        nonlocal reads
        reads += 1
        if reads == 1:
            bus.notify()
        return ()

    bus = EventBus(read)
    stream = bus.subscribe(0)
    with pytest.raises(TimeoutError):
        async with asyncio.timeout(0.05):
            await anext(stream)

    assert reads == 2


async def test_unsubscribing_releases_the_subscriber(store: StateStore) -> None:
    """A closed or cancelled subscriber is forgotten by the bus."""
    bus = _bus(store)
    await start(store)
    await _take(bus, 1)
    waiting = asyncio.ensure_future(_take(bus, 99))
    await asyncio.sleep(0.05)
    assert len(bus._wake_ups) == 1

    waiting.cancel()
    await asyncio.gather(waiting, return_exceptions=True)

    assert bus._wake_ups == set()


async def test_one_event_is_one_question(store: StateStore) -> None:
    """A batch that is not full was the last one, so nobody asks again."""
    asked: list[int] = []

    async def read(after: int, limit: int) -> Sequence[Event]:
        """Count the questions."""
        asked.append(after)
        return await store.events_after(after, limit)

    bus = EventBus(read)
    store.set_commit_listener(bus.notify)
    await start(store)
    async with asyncio.timeout(5):
        taking = asyncio.ensure_future(_take(bus, 4))
        await asyncio.sleep(0.05)
        assert asked == [0]
        await start(store)
        assert len(await taking) == 4
