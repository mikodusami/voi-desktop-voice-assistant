"""The colleague who pops their head in: "your job is done".

A good one waits for a pause, says it once, keeps it short and leaves. So:

- it speaks only between conversations, and stops mid-word if you start one;
- jobs that end close together share one announcement;
- it checks the database again right before speaking, because old news is fake news;
- a job you cancelled is not news. You were there;
- silent mode means silent. The line in the terminal still appears;
- an emergency stop means quiet as well.

Nothing is lost if it never gets to speak. Each piece of news stays on a list until you
have been told, also while Voi is off. "What did I miss?" always works.

Requirements: R15; property P09; LLD section 11.
"""

import asyncio
import contextlib
import enum
import logging
from collections.abc import Awaitable, Callable
from contextlib import aclosing
from typing import Final
from uuid import UUID

from voi.core import models
from voi.events import bus as event_bus
from voi.memory import notices as memory_notices
from voi.memory import state_store
from voi.notifications import voice as local_voice

__all__ = ["Announcer"]

_log = logging.getLogger(__name__)

_WORDS: Final[dict[models.TaskStatus, str]] = {
    models.TaskStatus.COMPLETED: "is done",
    models.TaskStatus.FAILED: "did not work out",
    models.TaskStatus.INTERRUPTED: "was interrupted",
}
"""What counts as news, and how to put it."""

_NEWS: Final[frozenset[models.EventType]] = frozenset(
    {
        models.EventType.TASK_COMPLETED,
        models.EventType.TASK_FAILED,
        models.EventType.TASK_INTERRUPTED,
    }
)
_MOST: Final[int] = 3
_TITLE: Final[int] = 80


class _Ending(enum.Enum):
    """How an announcement ended."""

    SAID = "said"
    CUT_OFF = "cut off"
    BROKEN = "broken"


class Announcer:
    """Announces finished jobs. Use it from the event loop's thread."""

    def __init__(
        self,
        store: state_store.StateStore,
        bus: event_bus.EventBus,
        voice: local_voice.Voice,
        show: Callable[[str], None],
        stopped: Callable[[], Awaitable[bool]],
        *,
        notices: memory_notices.Notices | None = None,
        silent: bool = False,
        wakes: Callable[[str], bool] = lambda _text: False,
        window_seconds: float = 5.0,
        gap_seconds: float = 15.0,
    ) -> None:
        """Collect the parts.

        - ``store`` and ``bus``: where the facts and the "something happened" come from.
        - ``voice``: says things out loud.
        - ``show``: prints one line.
        - ``stopped``: whether the emergency stop is active.
        - ``notices``: the list of news with tick boxes. By default, ``store`` has it.
        - ``silent``: print only, never speak. The news stays on the list.
        - ``wakes``: whether a sentence would set off "Hey Voi". Those are never said.
        - ``window_seconds``: how long to wait for other jobs to finish too.
        - ``gap_seconds``: the least time between two announcements.
        """
        self._store = store
        self._bus = bus
        self._voice = voice
        self._show = show
        self._stopped = stopped
        self._notices = notices or memory_notices.Notices(store)
        self._silent = silent
        self._wakes = wakes
        self.on_speak: Callable[[bool], None] = lambda _on: None
        """Called with ``True`` right before speech begins, and ``False`` after it."""
        self.deliver_live: (
            Callable[[str, tuple[models.Task, ...]], Awaitable[bool]] | None
        ) = None
        """Optional hook to deliver task updates into an active voice conversation."""
        self._window = window_seconds
        self._gap = gap_seconds
        # A dict keeps the order and refuses doubles.
        self._pending: dict[UUID, None] = {}
        self._news = asyncio.Event()
        self._free = asyncio.Event()
        self._free.set()
        self._speaking: asyncio.Task[None] | None = None

    async def run(self) -> None:
        """Announce what happens, until cancelled.

        News from while Voi was off, and news you were not told last time, come first.
        """
        start = await self._notices.seen_until()
        if not self._silent:
            for task in await self._notices.untold():
                self._pending[task.id] = None
                self._news.set()
        async with asyncio.TaskGroup() as group:
            group.create_task(self._collect(start))
            if not self._silent:
                group.create_task(self._talk())

    async def hold(self) -> None:
        """A conversation starts. Shut up, and return once it is actually quiet."""
        self._free.clear()
        if self._speaking is not None:
            self._speaking.cancel()
            await asyncio.wait({self._speaking})

    def release(self) -> None:
        """The conversation is over. Back to popping heads in."""
        self._free.set()

    @property
    def is_speaking(self) -> bool:
        """Whether the Mac's own voice is talking right now."""
        return self._speaking is not None

    async def _collect(self, after: int) -> None:
        """Note each ended job and print it at once. Printing interrupts nobody."""
        async with aclosing(self._bus.subscribe(after)) as events:
            async for event in events:
                if event.type not in _NEWS:
                    continue
                try:
                    await self._notices.add(event)
                    task = await self._store.get_task(event.task_id)
                except Exception as error:
                    _log.warning("announcement lookup failed: %s", type(error).__name__)
                    continue
                if task.status in _WORDS:
                    clean = "".join(c for c in task.title if c.isprintable())
                    self._show(f"[{clean}: {task.status.value}]")
                    if not self._silent:
                        self._pending[task.id] = None
                        self._news.set()

    async def _talk(self) -> None:
        """Wait for news, then deliver it to the active call or speak when quiet."""
        while True:
            await self._news.wait()
            await asyncio.sleep(self._window)
            if not self._free.is_set() and self.deliver_live is not None:
                batch = tuple(self._pending)
                if await self._deliver_in_conversation(batch):
                    continue
            await self._free.wait()
            batch = tuple(self._pending)
            named: tuple[UUID, ...] = ()
            try:
                text, named = await self._sentence(batch)
            except Exception as error:
                _log.warning("announcement failed: %s", type(error).__name__)
                text = None
            # Checked again: reading the database took a moment, and you may have
            # started talking meanwhile. Nothing below waits before speech starts.
            if not self._free.is_set():
                continue
            ending = _Ending.BROKEN if text is None else await self._say(text)
            if ending is not _Ending.CUT_OFF:
                for task_id in batch:
                    self._pending.pop(task_id, None)
                    if ending is _Ending.SAID and task_id in named:
                        await self._tick(task_id)
                if not self._pending:
                    self._news.clear()
                if text is not None:
                    await asyncio.sleep(self._gap)

    async def _deliver_in_conversation(self, batch: tuple[UUID, ...]) -> bool:
        """Hand a batch of ended or failed jobs to the active voice conversation.

        Returns ``True`` when handled (whether delivered or nothing left to say),
        or ``False`` if live delivery was unavailable and offline speech should wait.
        """
        deliver = self.deliver_live
        if deliver is None or not batch:
            return False
        try:
            if await self._stopped():
                return False
            untold = {task.id: task for task in await self._notices.untold()}
            ended = tuple(
                untold[task_id]
                for task_id in batch
                if task_id in untold and untold[task_id].status in _WORDS
            )
            if not ended:
                for task_id in batch:
                    self._pending.pop(task_id, None)
                if not self._pending:
                    self._news.clear()
                return True
            lines: list[str] = []
            for task in ended[:_MOST]:
                lines.append(await self._live_line(task))
            if len(ended) > _MOST:
                extra = len(ended) - _MOST
                lines.append(
                    f"- Plus {extra} more ended job(s). Call whats_new for the rest."
                )
            text = (
                "[Background job update from Voi — proactively tell the user about"
                " every job listed below in one brief, clear response:]\n"
                + "\n".join(lines)
            )
            delivered = await deliver(text, ended[:_MOST])
        except Exception as error:
            _log.warning("live announcement failed: %s", type(error).__name__)
            return False
        if not delivered:
            return False
        named_ids = {task.id for task in ended[:_MOST]}
        for task_id in batch:
            self._pending.pop(task_id, None)
            if task_id in named_ids:
                await self._tick(task_id)
        if not self._pending:
            self._news.clear()
        await asyncio.sleep(min(self._gap, 1.0))
        return True

    async def _live_line(self, task: models.Task) -> str:
        """Format one ended or failed task concisely for an active voice session."""
        title = "".join(c for c in task.title[:_TITLE] if c.isprintable())
        if task.status is models.TaskStatus.FAILED:
            reason = await self._failure_reason(task.id)
            detail = f" — reason: {reason}" if reason else ""
            return f"- Failed: {title} (task_id: {task.id}){detail}"
        if task.status is models.TaskStatus.INTERRUPTED:
            return f"- Interrupted: {title} (task_id: {task.id})"
        return (
            f"- Completed: {title} (task_id: {task.id})."
            " Call check_task if the user wants the full result."
        )

    async def _failure_reason(self, task_id: UUID) -> str:
        """Return a short printable failure reason from the latest attempt, if any."""
        attempts = await self._store.list_attempts(task_id)
        result = attempts[-1].result if attempts else None
        if result is None or not result.error:
            return ""
        clean = "".join(c for c in result.error if c.isprintable()).strip()
        return clean[:180]

    async def _tick(self, task_id: UUID) -> None:
        """Note that you were told. If that fails, you may simply hear it twice."""
        try:
            await self._notices.tick(task_id)
        except Exception as error:
            _log.warning("news was not ticked: %s", type(error).__name__)

    async def _say(self, text: str) -> "_Ending":
        """Speak, and return how that ended.

        Cut off by a conversation: it is said again later. A broken voice: not again,
        because trying forever would be worse, but the news stays on the list.
        """
        self.on_speak(True)
        self._speaking = asyncio.create_task(self._voice.speak(text))
        try:
            await asyncio.wait({self._speaking})
            if self._speaking.cancelled():
                return _Ending.CUT_OFF
            if (error := self._speaking.exception()) is not None:
                _log.error("announcement failed: %s", type(error).__name__)
                return _Ending.BROKEN
            return _Ending.SAID
        finally:
            if not self._speaking.done():
                self._speaking.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await asyncio.wait({self._speaking})
            self.on_speak(False)
            self._speaking = None

    async def _news_about(self, task: models.Task) -> str:
        """Return one sentence about an ended job.

        For a test run or an edit, "is done" would hide the point, so it gives Voi's own
        verdict, which is the first sentence of the summary. Nothing that the tests
        printed or Claude wrote is read out.
        """
        title = task.title[:_TITLE]
        ended_well = task.status is models.TaskStatus.COMPLETED
        if task.executor_id in {"tests", "claude_edit", "worker"} and ended_well:
            attempts = await self._store.list_attempts(task.id)
            result = attempts[-1].result if attempts else None
            if result is not None:
                return f"{title}: {result.summary.partition('.')[0]}."
        return f"{title} {_WORDS[task.status]}."

    async def _sentence(
        self, batch: tuple[UUID, ...]
    ) -> tuple[str | None, tuple[UUID, ...]]:
        """Return what to say about these jobs now, and which ones it names.

        ``None`` if it is not news, for example because you asked about it meanwhile.
        "Five jobs have ended" names none of them, so they stay on the list.
        """
        if await self._stopped():
            return None, ()
        untold = {task.id: task for task in await self._notices.untold()}
        ended = [
            untold[task_id]
            for task_id in batch
            if task_id in untold and untold[task_id].status in _WORDS
        ]
        if not ended:
            return None, ()
        if len(ended) > _MOST:
            return f"{len(ended)} jobs have ended. Ask me about them.", ()
        parts = [await self._news_about(task) for task in ended]
        text = " ".join(["Voi here.", *parts])
        # A job called "Hey Voi bug" would have Voi waking itself up. Awkward.
        if self._wakes(text):
            return "A job has ended. Ask me about it.", ()
        return text, tuple(task.id for task in ended)
