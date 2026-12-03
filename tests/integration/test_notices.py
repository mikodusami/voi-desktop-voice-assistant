"""News that waits until you have heard it (R15.1, R15.3, R16.2; P09)."""

import pytest
from fake_voice import FakeAudio, FakeProvider
from store_builders import CORRELATION, make_result, start

from voi.core import models
from voi.memory import notices, state_store
from voi.runtime import foreground
from voi.security import engine
from voi.voice import provider

pytestmark = pytest.mark.asyncio


async def _end(store: state_store.StateStore, title: str) -> models.Event:
    """Let a job end and return the event that says so."""
    _task, attempt = await start(store, title=title)
    async with store.transaction("test", CORRELATION) as tx:
        await tx.record_result(make_result(attempt))
    return (await store.events_after(0, 100))[-1]


async def test_told_once_and_kept_until_then(store: state_store.StateStore) -> None:
    """The same event twice changes nothing. Newer news about a job counts again."""
    listed = notices.Notices(store)
    assert await listed.seen_until() == 0
    event = await _end(store, "One")
    await listed.add(event)
    await listed.add(event)
    (task,) = await listed.untold()
    assert task.title == "One"
    assert await listed.seen_until() == event.sequence
    await listed.tick(task.id)
    await listed.add(event)
    assert await listed.untold() == ()
    await listed.add(event.evolve(sequence=event.sequence + 1))
    assert len(await listed.untold()) == 1


async def test_asking_what_is_new(store: state_store.StateStore) -> None:
    """Gemini gets each piece of news once, and only news about ended jobs."""
    listed = notices.Notices(store)
    await listed.add(await _end(store, "One"))
    running, _ = await start(store, title="Again")
    await listed.add((await store.events_after(0, 100))[-1])
    stage = foreground.Foreground(
        store,
        FakeProvider(),
        FakeAudio(),
        engine.PermissionEngine(store),
        lambda _line: None,
        notices=listed,
    )
    call = provider.ToolCall("1", "whats_new")
    (news,) = (await stage._handle_tool(call))["news"]
    assert (news["title"], news["status"]) == ("One", "completed")
    assert (await stage._handle_tool(call))["news"] == []
    assert [task.id for task in await listed.untold()] == [running.id]
