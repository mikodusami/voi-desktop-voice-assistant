"""News that you may not have heard yet, kept until you have.

A finished job is announced out loud. But Voi may be off, crashed, in silent mode or cut
off in the middle of a sentence. So each piece of news is written down with a tick box,
and the box is ticked only when somebody has really told you.

Requirements: R15.1, R15.3, R16.2; property P09.
"""

from typing import Final
from uuid import UUID, uuid4

from voi.core import models
from voi.memory import state_store

__all__ = ["Notices"]

_MOST: Final[int] = 50


class Notices:
    """Reads and ticks the list in Voi's database."""

    def __init__(self, store: state_store.StateStore) -> None:
        """Remember the database."""
        self._store = store

    async def seen_until(self) -> int:
        """Return the number of the last event that was looked at."""
        async with self._store.connection.execute(
            "SELECT sequence FROM notice_cursor WHERE id = 1"
        ) as rows:
            row = await rows.fetchone()
        return int(row[0]) if row is not None else await self._store.last_sequence()

    async def add(self, event: models.Event) -> None:
        """Write down news about a task. Newer news about it replaces older news.

        The same event twice changes nothing, so a restart cannot untick a box.
        """
        async with self._store.transaction("notices", uuid4()) as tx:
            await tx.connection.execute(
                "INSERT INTO notices (task_id, sequence, told) VALUES (?, ?, 0)"
                " ON CONFLICT (task_id) DO UPDATE SET sequence = excluded.sequence,"
                " told = 0 WHERE excluded.sequence > notices.sequence",
                (str(event.task_id), event.sequence),
            )
            await tx.connection.execute(
                "UPDATE notice_cursor SET sequence = max(sequence, ?) WHERE id = 1",
                (event.sequence,),
            )

    async def untold(self) -> tuple[models.Task, ...]:
        """Return the tasks with news you may not have heard, oldest first.

        Tasks forgotten concurrently are skipped instead of breaking the list.
        """
        async with self._store.connection.execute(
            "SELECT n.task_id FROM notices n JOIN tasks t ON t.id = n.task_id"
            " WHERE n.told = 0 ORDER BY n.sequence LIMIT ?",
            (_MOST,),
        ) as rows:
            found = [UUID(str(row[0])) async for row in rows]
        tasks: list[models.Task] = []
        for task_id in found:
            try:
                tasks.append(await self._store.get_task(task_id))
            except state_store.RecordNotFoundError:
                continue
        return tuple(tasks)

    async def tick(self, task_id: UUID) -> None:
        """You have been told about this task."""
        async with self._store.transaction("notices", uuid4()) as tx:
            await tx.connection.execute(
                "UPDATE notices SET told = 1 WHERE told = 0 AND task_id = ?",
                (str(task_id),),
            )
