"""The stage manager for a conversation in your terminal.

It does not listen, think or speak. It tells the parts that do when to go on, when
to shut up, and when the building is on fire.

Your remote control:

- Enter: start talking, or stop talking.
- ``m``: mute or unmute. Between conversations it also stops "Hey Voi".
- ``q``: go home.
- "Hey Voi": same as Enter, if wake listening is on and the Swift app is there.
- The menu bar icon: talk, mute and wake listening, for people with a mouse.

Without Claude, Gemini can look at the stored task list and end the conversation, and
that is it. With Claude switched on, it can also hand out read-only jobs.

Requirements: R01.3, R02, R03, R13.4, R14; ADR-15.
"""

import asyncio
import contextlib
import logging
import math
from collections import deque
from collections.abc import AsyncIterator, Callable, Collection, Mapping
from datetime import UTC, datetime, timedelta
from importlib import resources
from typing import Any, Final

from voi.audio import backend, buffers, mic_check
from voi.context import screen
from voi.conversation import file_tools, tools
from voi.core import models
from voi.execution import bookings, steps
from voi.ipc import companion
from voi.memory import ledger, state_store
from voi.memory import notices as memory_notices
from voi.notifications import announcer as notifications
from voi.runtime import review
from voi.security import engine
from voi.voice import provider as voice_provider
from voi.voice import session as voice_session

__all__ = [
    "PANEL_TOOL",
    "SPENDING_TOOL",
    "TOOLS",
    "VITALS_TOOL",
    "Foreground",
    "load_instruction",
]

_log = logging.getLogger(__name__)

TOOLS: Final[tuple[Mapping[str, Any], ...]] = (
    {
        "name": "list_tasks",
        "description": "List the user's most recent tasks with their real status.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "end_conversation",
        "description": "Stop listening. Tasks keep running.",
        "parameters": {"type": "object", "properties": {}},
    },
)
"""Everything Gemini may ask for. Short list, on purpose. Neither changes a task."""

NEWS_TOOL: Final[Mapping[str, Any]] = {
    "name": "whats_new",
    "description": (
        "Tell which jobs have ended that the user has not heard about yet, for example"
        " because Voi was off or silent. Call it when the user asks what they missed."
        " Each piece of news is given once, so tell the user all of it."
    ),
    "parameters": {"type": "object", "properties": {}},
}
"""Offered when there is a list of news."""

SPENDING_TOOL: Final[Mapping[str, Any]] = {
    "name": "check_spending",
    "description": (
        "Tell how much Voi's work has cost this month, as an estimate in dollars, and"
        " what is left of the user's limit. You cannot change the limit."
    ),
    "parameters": {"type": "object", "properties": {}},
}
"""Offered when there is a household book."""

PANEL_TOOL: Final[Mapping[str, Any]] = {
    "name": "show_computer_panel",
    "description": (
        "Show or hide a panel on the user's screen with live processor, memory,"
        " network, battery and job information. You cannot see its contents."
    ),
    "parameters": {
        "type": "object",
        "properties": {"visible": {"type": "boolean"}},
        "required": ["visible"],
    },
}
"""Offered only while the Swift app is in use. It moves pixels, not data."""

MAP_TOOL: Final[Mapping[str, Any]] = {
    "name": "show_work_map",
    "description": (
        "Show or hide a live map on the user's screen with every current job and the"
        " steps each worker reports. You cannot see its contents."
    ),
    "parameters": PANEL_TOOL["parameters"],
}
"""Also offered only with the Swift app."""

VITALS_TOOL: Final[Mapping[str, Any]] = {
    "name": "check_computer",
    "description": (
        "Measure how the user's computer is doing now: processor, memory, graphics,"
        " Wi-Fi, network speed, battery, heat level, disk and busiest apps. Call it"
        " only when the user asks about the computer. Missing values could not be"
        " measured. Shares are from 0 to 1, sizes in bytes. 'download' and 'upload' are"
        " the traffic at this moment in bytes per second, NOT how fast the internet"
        " connection is; nothing here measures that, so say so if asked. 'wifi_mbit' is"
        " the link to the router, not the internet. 'heat' is macOS's level, not a"
        " temperature."
    ),
    "parameters": {"type": "object", "properties": {}},
}
"""Also needs the Swift app. These numbers and app names do reach Gemini, so this is for
questions only (D-056)."""


def load_instruction(
    *,
    workers: Collection[str] = (),
    can_look: bool = False,
    can_see: bool = False,
    can_book: bool = False,
) -> str:
    """Fetch the pep talk Gemini gets before every conversation.

    It is put together from what works today: one page per worker, whether files can be
    looked at, and what to say about the rest. It never promises more.

    It lives in ``voice/``, under version control, so nobody can quietly change Voi's
    personality on a Friday night.
    """
    pages = ["instruction", "can_look" if can_look else "cannot_look"]
    order = ("claude", "claude_edit", "tests", "research", "browser", "worker")
    pages += [f"can_{name}" for name in order if name in workers]
    if can_see:
        pages.append("can_see")
    if can_book:
        pages.append("can_book")
    pages.append("jobs" if workers else "no_jobs")
    if "claude" not in workers:
        pages.append("no_claude")
    folder = resources.files("voi.voice")
    return "\n".join(
        (folder / f"{page}.md").read_text(encoding="utf-8") for page in pages
    )


_ENDED: Final[frozenset[models.TaskStatus]] = frozenset(
    {
        models.TaskStatus.COMPLETED,
        models.TaskStatus.FAILED,
        models.TaskStatus.INTERRUPTED,
    }
)
"""What counts as news. A job you cancelled does not."""

_WORKERS: Final[Mapping[str, str]] = {
    "claude": "Claude reads",
    "claude_edit": "Claude edits",
    "tests": "Tests",
    "research": "Web research",
    "browser": "Browser",
    "worker": "Workbench",
}
"""What the map calls the workers. Others are simply called "Worker"."""

_ON_MAP: Final[int] = 12
_STAYS_SECONDS: Final[float] = 120.0

_QUIET_SECONDS: Final[float] = 3.0
_TICK_SLACK: Final[float] = 0.5
"""Voi's speech is noticed every tenth of a second, so short gaps are not gaps."""


class Foreground:
    """Runs one conversation at a time, bossed around by typed commands."""

    def __init__(
        self,
        store: state_store.StateStore,
        provider: voice_provider.VoiceProvider,
        audio: backend.AudioBackend,
        permissions: engine.PermissionEngine,
        show: Callable[[str], None],
        *,
        limits: voice_session.SessionLimits | None = None,
        latch_seconds: float = 0.25,
        silence_seconds: float = 5.0,
        tasks: tools.TaskTools | None = None,
        announcer: notifications.Announcer | None = None,
        line: companion.Companion | None = None,
        wake_enabled: bool = True,
        looking: file_tools.FileTools | None = None,
        save_wake: Callable[[bool], None] = lambda _on: None,
        seeing: screen.ScreenTools | None = None,
        desk: review.Reviewer | None = None,
        book: ledger.Ledger | None = None,
        voice_price: Callable[[voice_provider.TokensUsed], float] = lambda _used: 0.0,
        voice_model: str = "",
        notices: memory_notices.Notices | None = None,
        board: steps.StepBoard | None = None,
        booking: bookings.BookingTools | None = None,
    ) -> None:
        """Collect the parts. Nothing starts yet, and the mic stays shut.

        The parts come from outside instead of being built in here. That is called
        dependency injection, which is a posh way of saying "bring your own microphone".
        It is why the tests can hand in a fake mic and a fake Gemini.

        - ``store``: the database, already open.
        - ``provider``: whoever answers. Today, Gemini.
        - ``audio``: mic and speaker.
        - ``permissions``: knows if the big red button is pressed.
        - ``show``: prints one line for you.
        - ``limits``: how long Voi waits for things.
        - ``latch_seconds``: how often to look at the red button.
        - ``silence_seconds``: how long to hear nothing before saying something.
        - ``tasks``: lets Gemini start and steer real jobs. ``None`` means chat only.
        - ``announcer``: says when jobs end, and is kept quiet during conversations.
        - ``line``: the line to the Swift app, for "Hey Voi", the pill and the panel.
        - ``wake_enabled``: whether the app may listen for "Hey Voi" at all.
        - ``looking``: finds and reads files, if the user allowed any places.
        - ``save_wake``: remembers the wake listening switch for next time.
        - ``seeing``: finds out what is in front of the user, through the Swift app.
        - ``desk``: where the user reviews and approves Claude's changes.
        - ``book``: where costs are written down.
        - ``voice_price``: what a stretch of conversation costs, roughly.
        - ``voice_model``: the name of the model that talks, for the book.
        - ``notices``: the news that the user may not have heard yet.
        - ``board``: where workers pin their steps, for the live map.
        - ``booking``: finds free time in the calendar and books it after a click.
        """
        self._store = store
        self._provider = provider
        self._audio = audio
        self._permissions = permissions
        self._show = show
        self._limits = limits
        self._latch_seconds = latch_seconds
        self._silence_seconds = silence_seconds
        self._tasks = tasks
        self._announcer = announcer
        self._line = line
        self._wake_enabled = wake_enabled
        self._looking = looking
        self._save_wake = save_wake
        self._seeing = seeing
        self._desk = desk
        self._book = book
        self._voice_price = voice_price
        self._voice_model = voice_model
        self._notices = notices
        self._board = board or steps.StepBoard()
        self._booking = booking
        self._board.changed = self._note_step
        self._map_open = False
        self._map_old = True
        self._voice_cost = 0.0
        self._voice_tokens = 0
        self._plays_until = 0.0
        # When Voi was heard lately: start and end of each stretch.
        self._speech: deque[list[float]] = deque(maxlen=50)
        if announcer is not None:
            announcer.on_speak = self._announcing
            announcer.deliver_live = self._deliver_live
        if desk is not None:
            desk.was_quiet = self.was_quiet
        if tasks is not None and seeing is not None:
            tasks.remember = seeing.remember
        self._menu_jobs: set[asyncio.Task[None]] = set()
        self._menu_lock = asyncio.Lock()
        self._deaf = False
        self._heard_at: float | None = None
        self._delay: float | None = None
        self._trouble_until = 0.0
        self._session: voice_session.VoiceSession | None = None
        self._waking: asyncio.Task[None] | None = None
        self._leaving: asyncio.Task[None] | None = None
        self._goodbye_seconds = 2.0
        self._running: asyncio.Task[None] | None = None
        self._said: list[str] = []
        self._news = True
        self._blocked = True
        self._over = False

    async def run(self, commands: AsyncIterator[str]) -> None:
        """Do what you type until you type ``q`` or the input ends.

        A guard watches the red button the whole time. However this ends, the
        ``finally`` part sends the guard home and closes the mic. No hot mics. Ever.
        """
        self._show("Enter: start or end talking.  m: mute.  q: quit.")
        watcher = asyncio.create_task(self._watch_latch())
        painter = asyncio.create_task(self._keep_the_app_informed())
        try:
            async for line in commands:
                match line.strip().lower():
                    case "q":
                        break
                    case "m":
                        await self._toggle_mute()
                    case "":
                        await self._toggle_conversation()
                    case _:
                        self._show("Unknown command. Use Enter, m or q.")
        finally:
            # From now on, nobody may open the microphone again, whoever asks.
            self._over = True
            extra = [job for job in (self._waking, self._leaving) if job is not None]
            jobs = [watcher, painter, *self._menu_jobs, *extra]
            for job in jobs:
                job.cancel()
            await asyncio.gather(*jobs, return_exceptions=True)
            await self._stop()

    @property
    def wake_enabled(self) -> bool:
        """Whether "Hey Voi" is switched on now."""
        return self._wake_enabled

    def status(self) -> Mapping[str, Any]:
        """Return what the terminal may know: facts about now, and nothing said."""
        session = self._session
        return {
            "talking": session is not None,
            "muted": session.is_muted if session else self._deaf,
            "waiting_for_phrase": self._line is not None
            and self._wake_enabled
            and not self._deaf
            and session is None
            and not self._blocked,
            "app": self._line is not None and self._line.is_connected,
        }

    async def mute(self, on: bool) -> dict[str, Any]:
        """Mute or unmute for the terminal, and report how it is now."""
        await self._menu("mute", on)
        return {"ok": self.status()["muted"] is on, "muted": self.status()["muted"]}

    def menu(self, action: str, on: bool) -> None:
        """Do what was chosen in the menu bar. Returns at once; the work follows."""
        job = asyncio.create_task(self._menu(action, on))
        self._menu_jobs.add(job)
        job.add_done_callback(self._menu_jobs.discard)

    async def _menu(self, action: str, on: bool) -> None:
        """Bring about a wish, unless it is already so.

        The menu says "on" or "off", never "the other one". Two quick clicks on "Start
        Talking" therefore start one conversation, instead of starting and ending it.
        """
        async with self._menu_lock:
            if self._over:
                return
            session = self._session
            match action:
                case "map":
                    # The app says whether anybody is looking. Nobody? No work for it.
                    self._map_open = self._map_old = on
                case "browser" if self._tasks is not None:
                    self._show(await self._tasks.open_browser())
                case "talk" if on != (session is not None):
                    await self._toggle_conversation()
                case "mute" if on != (session.is_muted if session else self._deaf):
                    await self._toggle_mute()
                case "review" if self._desk is not None:
                    answer = await self._desk.open()
                    if "error" in answer:
                        self._show(answer["error"])
                case "wake" if on != self._wake_enabled:
                    self._wake_enabled = on
                    self._deaf = False
                    self._show(f"Wake listening is {'on' if on else 'off'}.")
                    try:
                        await asyncio.to_thread(self._save_wake, on)
                    except Exception as error:
                        self._show(f"It was not saved for next time: {error}")
                case _:
                    pass

    def was_quiet(self, began: float, ended: float) -> bool:
        """Whether Voi was silent while a phrase was spoken, and three seconds before.

        The phrase began and ended so many seconds ago. A spoken yes counts only then.
        Otherwise Voi could read "apply it" out loud and obey itself. An answer that Voi
        starts after the phrase does no harm.
        """
        now = asyncio.get_running_loop().time()
        self._note_speech(now)
        first, last = now - began - _QUIET_SECONDS, now - ended
        return not any(start <= last and end >= first for start, end in self._speech)

    def _note_speech(self, now: float) -> None:
        """Remember when Voi is heard, in either of its voices."""
        if (self._session is not None and self._session.is_speaking) or (
            self._announcer is not None and self._announcer.is_speaking
        ):
            self._record_speech(now, now)

    def _record_speech(self, began: float, ended: float) -> None:
        """Mark a stretch of time as Voi speaking. ``ended`` can lie in the future."""
        if self._speech and began - self._speech[-1][1] < _TICK_SLACK:
            self._speech[-1][1] = max(self._speech[-1][1], ended)
        else:
            self._speech.append([began, ended])

    def _record_answer(self, size: int) -> None:
        """Mark the time that a new piece of speech will take to play.

        Right when it arrives, because the regular look can come late, and a short "yes"
        would be over by then. Pieces arrive faster than they play, so they queue up.
        """
        now = asyncio.get_running_loop().time()
        seconds = size / buffers.OUTPUT_BYTES_PER_SECOND
        self._plays_until = max(self._plays_until, now) + seconds
        self._record_speech(now, self._plays_until)

    def _answer_cut(self) -> None:
        """The answer was interrupted, so the rest of it will not be heard."""
        now = asyncio.get_running_loop().time()
        self._plays_until = min(self._plays_until, now)
        if self._speech:
            self._speech[-1][1] = min(self._speech[-1][1], now)

    def _announcing(self, on: bool) -> None:
        """An announcement begins or is over. Until it is over, its end is unknown."""
        now = asyncio.get_running_loop().time()
        if on:
            self._record_speech(now, math.inf)
        elif self._speech:
            self._speech[-1][1] = min(self._speech[-1][1], now)

    def wake(self) -> None:
        """The app heard the phrase. Start talking, unless we already are."""
        if (
            self._session is None
            and not self._over
            and self._wake_enabled
            and not self._deaf
            and (self._waking is None or self._waking.done())
        ):
            self._waking = asyncio.create_task(self._toggle_conversation())

    async def _toggle_conversation(self) -> None:
        """Enter was pressed. Talking? Stop. Not talking? Start.

        If the red button is pressed, it refuses to start and tells you how to reset it.

        The conversation runs as a background job, so Voi can still hear your keyboard
        while it hears you.
        """
        if self._session is not None:
            await self._stop()
            return
        if await self._permissions.emergency_engaged():
            self._show("Emergency stop is active. Run: voi emergency-reset")
            return
        if self._over or self._session is not None:
            return  # Enter and "Hey Voi" at the same moment. One conversation will do.
        self._heard_at = None
        self._session = voice_session.VoiceSession(
            self._provider,
            self._audio,
            self._handle_tool,
            limits=self._limits,
            on_event=self._report,
        )
        self._running = asyncio.create_task(self._converse(self._session))

    async def _converse(self, session: voice_session.VoiceSession) -> None:
        """Run one conversation and say how it ended.

        Good ending, bad ending, or an ending nobody planned: you get one line about it.
        For surprises it prints only the type of error, because the full message could
        contain something private.
        """
        listener = asyncio.create_task(self._warn_if_silent(session))
        try:
            if self._announcer is not None:
                await self._announcer.hold()  # One voice at a time.
            reason = await session.run()
            self._show(f"Conversation over ({reason.value}). Tasks are unaffected.")
        except (backend.AudioUnavailableError, voice_provider.ProviderError) as error:
            self._show(f"Conversation failed: {error}.")
            self._show_trouble()
        except Exception as error:
            self._show(f"Conversation failed unexpectedly ({type(error).__name__}).")
            self._show_trouble()
        finally:
            listener.cancel()
            await self._write_down()
            if self._session is session:
                self._session = None
            if self._announcer is not None and self._session is None:
                self._announcer.release()

    async def _write_down(self) -> None:
        """Put the conversation's estimated cost in the book. Never stops anything."""
        tokens, cost = self._voice_tokens, self._voice_cost
        self._voice_tokens, self._voice_cost = 0, 0.0
        if self._book is None or tokens == 0:
            return
        try:
            await self._book.record("conversation", (self._voice_model,), tokens, cost)
        except Exception as error:
            _log.warning("a cost was not written down: %s", type(error).__name__)

    async def _warn_if_silent(self, session: voice_session.VoiceSession) -> None:
        """Hello? Is this thing on?

        Waits a few seconds, then checks once. If you are not muted and the mic has
        heard basically nothing, it points you to ``voi mic-check``. We added this after
        Voi left Tish talking to a wall.
        """
        await asyncio.sleep(self._silence_seconds)
        if (
            not session.is_muted
            and session.take_microphone_peak() <= mic_check.QUIET_PEAK
        ):
            self._show("I cannot hear anything. Press q, then run: voi mic-check")

    async def _stop(self) -> None:
        """End the conversation and wait until it has really finished.

        The waiting matters. Without it, Voi could say "stopped" while the mic was still
        packing up its things.
        """
        if self._session is not None:
            self._session.end()
        running = self._running
        if running is not None:
            await asyncio.gather(running, return_exceptions=True)
            if self._running is running:
                self._running = None

    async def _toggle_mute(self) -> None:
        """Mute or unmute.

        Mute really closes the microphone. It does not keep listening and promise not to
        tell anyone. If the mic will not open again, you stay muted and Voi says so.
        """
        session = self._session
        if session is None:
            self._toggle_standby()
        elif not session.is_muted:
            await session.mute()
            self._show("Muted. The microphone is closed.")
        else:
            try:
                session.unmute()
                self._show("Listening again.")
            except backend.AudioUnavailableError as error:
                self._show(f"Still muted: {error}.")

    def _toggle_standby(self) -> None:
        """Mute or unmute "Hey Voi" itself, if it is in use at all."""
        if self._line is None or not self._wake_enabled:
            self._show("The microphone is already closed.")
            return
        self._deaf = not self._deaf
        self._show(
            "Not waiting for the wake phrase. The microphone closes."
            if self._deaf
            else "Waiting for the wake phrase again."
        )

    def _show_trouble(self) -> None:
        """Let the pill show a problem for three seconds."""
        self._trouble_until = asyncio.get_running_loop().time() + 3.0

    async def _keep_the_app_informed(self) -> None:
        """Tell the app whether to wait for the phrase, and what the pill should say.

        Ten times a second, but the line sends only changes. The database is asked
        little: for the jobs only after something was saved, at most once a second, or
        every half minute in case of a new month. For the red button, once a second.
        """
        rounds = since_jobs = 0
        while self._line is not None:
            since_jobs += 1
            if rounds == 0 or since_jobs >= (10 if self._news else 300):
                self._news = False
                since_jobs = 0
                await self._send_jobs(self._line)
            if (
                self._map_open
                and rounds % 5 == 0
                and (self._map_old or rounds % 50 == 0)
            ):
                self._map_old = False
                await self._send_map(self._line)
            if rounds % 10 == 0:
                self._blocked = await self._permissions.emergency_engaged()
                await self._send_emergency(self._line)
            rounds += 1
            self._note_speech(asyncio.get_running_loop().time())
            if self._blocked or not self._wake_enabled or self._deaf:
                self._line.set_standby(False)
            elif self._session is None:
                self._line.set_standby(True)
            # With a conversation open, capturing has already switched standby off.
            self._line.show_state(self._pill())
            session = self._session
            self._line.show_status(
                talking=session is not None,
                muted=session.is_muted if session else self._deaf,
                wake=self._wake_enabled,
            )
            self._line.show_voice(
                session is not None and session.is_connected, self._delay
            )
            await asyncio.sleep(0.1)

    async def _send_emergency(self, line: companion.Companion) -> None:
        """Report the red button with facts. Doubt counts as "still running"."""
        running = 0
        if self._blocked:
            try:
                running = len(await self._store.list_live())
            except Exception as error:
                _log.warning("running jobs were not counted: %s", type(error).__name__)
                running = 1
        line.show_emergency(self._blocked, running)

    def note_commit(self) -> None:
        """Something was saved, so the panel may be out of date."""
        self._news = True
        self._map_old = True

    def _note_step(self) -> None:
        """A worker pinned a step, so the map is out of date."""
        self._map_old = True

    async def _send_map(self, line: companion.Companion) -> None:
        """Put every current job on the map, and those that ended a moment ago.

        The jobs and their states are facts from the database. The steps are what was
        pinned, and each says whether Voi or the worker claims it.
        """
        try:
            current = await self._store.list_unfinished()
            recent = await self._store.list_tasks(limit=_ON_MAP)
        except Exception as error:
            _log.warning("the map was not read: %s", type(error).__name__)
            return
        edge = datetime.now(UTC) - timedelta(seconds=_STAYS_SECONDS)
        known = {task.id for task in current}
        ended = [
            task for task in recent if task.id not in known and task.updated_at > edge
        ]
        shown = [*current, *ended]
        line.show_map(
            [
                {
                    "id": str(task.id),
                    "title": task.title,
                    "worker": _WORKERS.get(task.executor_id or "", "Worker"),
                    "status": task.status.value,
                    "since": task.updated_at.timestamp(),
                    "count": self._board.count(task.id),
                    "steps": self._board.describe(task.id),
                }
                for task in shown[:_ON_MAP]
            ]
        )

    async def _send_jobs(self, line: companion.Companion) -> None:
        """Put the five newest jobs on the panel, straight from the database.

        ``since`` is when the job got its current status, so the time shown is a fact. A
        database hiccup only skips one round.
        """
        try:
            jobs = await self._store.list_tasks(limit=5)
            costs: list[str] = [""] * len(jobs)
            if self._book is not None:
                by_task = await self._book.of_tasks([job.id for job in jobs])
                costs = [_cost(by_task.get(job.id)) for job in jobs]
        except Exception as error:
            _log.warning("the job list was not read: %s", type(error).__name__)
            return
        line.show_jobs(
            [
                {
                    "title": job.title,
                    "status": job.status.value,
                    "since": job.updated_at.timestamp(),
                    "cost": cost,
                }
                for job, cost in zip(jobs, costs, strict=True)
            ]
        )

    def _pill(self) -> str | None:
        """Return the pill's state, from facts only, or ``None`` to hide it."""
        session = self._session
        now = asyncio.get_running_loop().time()
        if session is None:
            return "error" if now < self._trouble_until else None
        if session.is_muted:
            return "muted"
        if session.is_speaking:
            return "speaking"
        if not session.is_connected:
            return "connecting"
        # You said something, then paused, and no answer has started yet.
        if self._heard_at is not None and now - self._heard_at > 0.7:
            return "thinking"
        return "listening"

    async def _watch_latch(self) -> None:
        """The guard who stares at the red button.

        Looks four times a second, unless told otherwise. Someone runs
        ``voi emergency-stop`` in another window? The guard sees it in the database
        and shuts off mic and speech (R14).
        """
        while True:
            if self._session is not None and (
                await self._permissions.emergency_engaged()
            ):
                self._show("Emergency stop: the microphone and speech are off.")
                await self._stop()
            await asyncio.sleep(self._latch_seconds)

    async def _handle_tool(self, call: voice_provider.ToolCall) -> Mapping[str, Any]:
        """Gemini asked for something. This is the bouncer.

        Job requests go to ``conversation/tools.py``, if Claude is on. Here, two names
        are on the list: ``list_tasks`` (the 20 newest tasks, straight from the
        database) and ``end_conversation``. Anything else, or any extra arguments, gets
        a polite error. The AI asking nicely does not make it allowed.
        """
        if self._tasks is not None and call.name in self._tasks.names:
            return await self._tasks.handle(call)
        if self._looking is not None and call.name in self._looking.names:
            return await self._looking.handle(call)
        if (
            self._seeing is not None
            and self._session is not None
            and call.name in self._seeing.names
        ):
            return await self._seeing.handle(call, self._session.send_picture)
        if self._booking is not None and call.name in self._booking.names:
            return await self._booking.handle(call.name, call.arguments)
        if self._line is not None and call.name == PANEL_TOOL["name"]:
            visible = call.arguments.get("visible")
            if not isinstance(visible, bool) or len(call.arguments) != 1:
                return {"error": "Say whether the panel should be visible."}
            if not self._line.show_panel(visible):
                return {"error": "The app that draws the panel is not running."}
            return {"ok": True}
        if self._line is not None and call.name == MAP_TOOL["name"]:
            visible = call.arguments.get("visible")
            if not isinstance(visible, bool) or len(call.arguments) != 1:
                return {"error": "Say whether the map should be visible."}
            if not self._line.open_map(visible):
                return {"error": "The app that draws the map is not running."}
            return {"ok": True}
        if call.arguments:
            return {"error": "This function takes no arguments."}
        match call.name:
            case "check_computer" if self._line is not None:
                if not await self._permissions.may_glance("computer.vitals"):
                    return {"error": "Voi does not allow this now."}
                vitals = await self._line.ask_vitals()
                return vitals or {"error": "The computer could not be measured now."}
            case "whats_new" if self._notices is not None:
                return await self._whats_new(self._notices)
            case "check_spending" if self._book is not None:
                return await self._spending(self._book)
            case "list_tasks":
                tasks = await self._store.list_tasks(limit=20)
                return {
                    "tasks": [
                        {
                            "task_id": str(task.id),
                            "title": task.title,
                            "status": task.status.value,
                        }
                        for task in tasks
                    ]
                }
            case "end_conversation":
                if self._session is not None:
                    self._leaving = asyncio.create_task(self._leave(self._session))
                return {"ok": True}
            case _:
                return {"error": "There is no such function."}

    async def _deliver_live(self, text: str, _tasks: tuple[models.Task, ...]) -> bool:
        """Deliver a background-job update into the active voice conversation."""
        session = self._session
        if session is None or not session.is_connected or self._blocked:
            return False
        deadline = asyncio.get_running_loop().time() + 8.0
        while session.is_speaking:
            if (
                self._session is not session
                or not session.is_connected
                or self._blocked
            ):
                return False
            if asyncio.get_running_loop().time() >= deadline:
                break
            await asyncio.sleep(0.1)
        if self._session is not session or not session.is_connected or self._blocked:
            return False
        return await session.send_note(text)

    async def _whats_new(self, notices: memory_notices.Notices) -> Mapping[str, Any]:
        """Hand over the news, with failure reasons, and tick it as told."""
        news = []
        for task in await notices.untold():
            if task.status in _ENDED:
                item: dict[str, Any] = {
                    "task_id": str(task.id),
                    "title": task.title,
                    "status": task.status.value,
                }
                if task.status is models.TaskStatus.FAILED:
                    attempts = await self._store.list_attempts(task.id)
                    result = attempts[-1].result if attempts else None
                    if result is not None and result.error:
                        item["problem"] = result.error
                news.append(item)
                await notices.tick(task.id)
        return {"news": news}

    async def _spending(self, book: ledger.Ledger) -> Mapping[str, Any]:
        """Return this month's numbers, called what they are: estimates."""
        try:
            month = await book.month()
        except Exception as error:
            _log.warning("the costs were not read: %s", type(error).__name__)
            return {"error": "The costs cannot be read now."}
        return {
            "this_month_estimated_usd": round(month.known, 2),
            "held_for_running_or_unknown_usd": round(month.held, 2),
            "monthly_limit_usd": "off" if month.limit is None else month.limit,
            "left_for_background_jobs_usd": (
                "no limit" if month.left is None else round(month.left, 2)
            ),
            "note": "An estimate, not a bill. voi spending-limit changes the limit.",
        }

    async def _leave(self, session: voice_session.VoiceSession) -> None:
        """Hang up once the goodbye has been said. We are not animals.

        Two seconds for it to start, then until Voi is quiet, but never more than ten.
        """
        await asyncio.sleep(self._goodbye_seconds)
        with contextlib.suppress(TimeoutError):
            async with asyncio.timeout(self._goodbye_seconds * 4):
                # The speaker gives no signal when it runs dry.
                while session.is_speaking:  # noqa: ASYNC110
                    await asyncio.sleep(0.05)
        session.end()

    def _report(
        self, event: voice_provider.VoiceEvent | voice_session.SessionState
    ) -> None:
        """Print what is going on: ``[connected]``, what you said, what Voi said.

        Voi's words arrive in crumbs, so they are collected in ``_said`` and printed as
        one line when the turn is over. If you interrupt, or the conversation closes,
        the unfinished bit is printed as "cut off", so it cannot haunt the next answer.
        This is for your eyes only. Nothing is stored.
        """
        if self._said and (
            event is voice_session.SessionState.CLOSED
            or isinstance(event, voice_provider.Interrupted)
        ):
            self._show(f"Voi (cut off): {_plain(''.join(self._said))}")
            self._said.clear()
        if isinstance(event, voice_provider.AudioOut):
            if self._heard_at is not None:
                # From your last understood words to the first sound of the answer.
                waited = asyncio.get_running_loop().time() - self._heard_at
                self._delay = round(waited, 1)
            self._record_answer(len(event.data))
        if event is voice_session.SessionState.CLOSED or isinstance(
            event, voice_provider.Interrupted
        ):
            self._answer_cut()
        if isinstance(
            event,
            voice_provider.AudioOut
            | voice_provider.Interrupted
            | voice_provider.TurnComplete,
        ):
            self._heard_at = None
        match event:
            case voice_session.SessionState():
                self._show(f"[{event.value}]")
            case voice_provider.TokensUsed():
                self._voice_tokens += sum(vars(event).values())
                self._voice_cost += self._voice_price(event)
            case voice_provider.InputText():
                self._heard_at = asyncio.get_running_loop().time()
                self._show(f"You: {_plain(event.text)}")
            case voice_provider.OutputText():
                self._said.append(event.text)
            case voice_provider.TurnComplete() if self._said:
                self._show(f"Voi: {_plain(''.join(self._said))}")
                self._said.clear()
            case _:
                pass


def _plain(text: str) -> str:
    """Return one printable line. Speech has no business steering your terminal."""
    return "".join(c for c in " ".join(text.split()) if c.isprintable())


def _cost(spent: ledger.Entry | None) -> str:
    """Return a job's cost for the panel: an estimate, unknown, or nothing to say."""
    if spent is None or not spent.models:
        return ""
    return "cost unknown" if spent.cost is None else f"about ${spent.cost:.2f}"


async def typed_commands(read: Callable[[], str]) -> AsyncIterator[str]:
    """Hand over typed lines, one by one, until there are no more.

    Waiting for a keyboard blocks everything, and humans are slow. So the waiting
    happens on a separate thread while the conversation carries on.
    """
    with contextlib.suppress(EOFError):
        while line := await asyncio.to_thread(read):
            yield line
