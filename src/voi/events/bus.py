"""Ordered delivery of committed events.

Subscribers read events from the store, starting after a sequence number they
choose. The bus only wakes them when something has been committed. This gives:

- **No lost events.** A slow subscriber falls behind and catches up from the
  store; nothing is dropped.
- **Bounded memory.** There are no per-subscriber queues, only one batch.
- **Publish after commit.** Uncommitted events cannot be read at all.

Delivery is at least once across restarts: a subscriber that restarts from an
older sequence sees events again and must ignore IDs it has already handled.

:requirements: R11, R15, R16; property P11.
"""

import asyncio
from collections.abc import AsyncGenerator, Awaitable, Callable, Sequence
from typing import Final

from voi.core import models

__all__ = ["EventBus", "EventReader"]

EventReader = Callable[[int, int], Awaitable[Sequence[models.Event]]]
"""Returns up to ``limit`` committed events after ``sequence``, in order."""

_BATCH_SIZE: Final[int] = 100


class EventBus:
    """Wakes subscribers after each commit.

    :thread safety: Not thread-safe. Use it from the event loop's thread.
    """

    def __init__(self, read: EventReader) -> None:
        """Create a bus.

        :param read: Normally ``StateStore.events_after``.
        """
        self._read = read
        self._wake_ups: set[asyncio.Event] = set()

    def notify(self) -> None:
        """Wake every subscriber. Never blocks; extra calls are harmless."""
        for wake_up in self._wake_ups:
            wake_up.set()

    async def subscribe(self, after: int) -> AsyncGenerator[models.Event, None]:
        """Yield every committed event after ``after``, then wait for more.

        Close the iterator (``contextlib.aclosing``) or cancel its task to
        unsubscribe. One slow or failing subscriber does not affect others.

        :param after: The last sequence already handled; 0 for the beginning.
        :yields: Events in sequence order.
        """
        wake_up = asyncio.Event()
        self._wake_ups.add(wake_up)
        try:
            while True:
                # Clear before reading: a commit during the read sets it again.
                wake_up.clear()
                while batch := await self._read(after, _BATCH_SIZE):
                    for event in batch:
                        yield event
                        after = event.sequence
                    if len(batch) < _BATCH_SIZE:
                        break  # That was all. Anything newer has set the event again.
                await wake_up.wait()
        finally:
            self._wake_ups.discard(wake_up)
