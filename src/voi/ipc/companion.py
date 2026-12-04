"""Python's end of the line to the Swift app, which is Voi's ears and face.

The app may say "I heard the wake phrase", send microphone audio while we ask for it,
answer questions about the computer and the front window, pass on a menu choice (talk,
mute, wake listening, review), report a problem, and pass on your answer to the changes
in the review window. That is all. It cannot start tasks, touch the emergency stop or
see a key, because there are no messages for that.

Who may call: one program at a time, run by the same Mac user. The socket sits in Voi's
private folder, and macOS tells us who is calling.

.. warning::

   Another program running as the same user could pretend to be the app. It could also
   run ``voi`` itself, so this line gives it nothing new except a way to fake your
   voice. ``docs/SECURITY.md`` puts malware that already runs as you out of scope.

Requirements: R01, R17; properties P08 and P15.
"""

import asyncio
import contextlib
import json
import logging
import math
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

from voi.context import free_space
from voi.ipc import protocol, sockets

__all__ = [
    "MENU_ACTIONS",
    "CalendarError",
    "Companion",
    "CompanionError",
    "PagesError",
]

_log = logging.getLogger(__name__)

MENU_ACTIONS: Final[frozenset[str]] = frozenset(
    {"talk", "mute", "wake", "review", "map", "browser"}
)
"""What the menu may ask for. Each one is also a key or a terminal command, so the menu
adds convenience and no power. ``map`` says whether somebody looks at the live map."""

_HELLO_SECONDS: Final[float] = 5.0
_PING_SECONDS: Final[float] = 2.0
_MAX_UNSENT: Final[int] = 256 * 1024
_VITALS_SECONDS: Final[float] = 5.0
_MAX_PICTURE: Final[int] = 4 * 1024 * 1024
_JPEG: Final[bytes] = b"\xff\xd8\xff"
_PIECE: Final[int] = 5_000
_MAP: Final[int] = 15_000
"""Characters of text per message. One can take twelve bytes on the way."""

_CALENDAR_SECONDS: Final[float] = 60.0
"""How long a calendar question may take. The first one waits for the user's answer to
macOS, which asks whether Voi may see the calendar."""
_MOST_BUSY: Final[int] = 1_000
"""More busy times than this are refused rather than cut, because a cut calendar would
look free where it is not. A thousand pairs fit well inside one 64 KB message."""
_LATEST: Final[float] = 1e11
"""Seconds since 1970 beyond any real calendar (the year 5138), and within Python's."""
_MOST_ID: Final[int] = 200
_PAGES_SECONDS: Final[float] = 60.0
"""How long a Pages step may take. The first one starts Pages and may wait for the
user's answer to macOS, which asks whether Voi may control Pages."""
_MOST_DOCUMENT_ID: Final[int] = 100
_MOST_SCREENS: Final[int] = 16

_OLDEST_PHRASE: Final[float] = 15.0
"""A spoken answer that took longer to arrive does not count."""

_NUMBERS: Final[tuple[str, ...]] = (
    "cpu",
    "memory_used",
    "memory_total",
    "gpu",
    "wifi_dbm",
    "wifi_mbit",
    "download",
    "upload",
    "battery",
    "disk_free",
    "disk_total",
    "uptime",
)


class CompanionError(Exception):
    """The line cannot be opened. The message is safe to show."""


class CalendarError(Exception):
    """A calendar question got no usable answer. The message is safe to show."""


class PagesError(Exception):
    """A Pages step was not done. The message is safe to show."""


def _rect(raw: Any) -> free_space.Rect | None:
    """A rectangle with room in it, or ``None`` for anything else."""
    if not isinstance(raw, dict):
        return None
    numbers = [
        float(n)
        for n in (raw.get(key) for key in ("x", "y", "width", "height"))
        if isinstance(n, int | float) and not isinstance(n, bool)
    ]
    if len(numbers) != 4 or not all(
        math.isfinite(n) and abs(n) < 100_000 for n in numbers
    ):
        return None
    x, y, width, height = numbers
    if width <= 0 or height <= 0:
        return None
    return free_space.Rect(x, y, width, height)


def _seconds(moment: datetime) -> float:
    """Seconds since 1970 for a time with a zone. Times without one are refused."""
    if moment.utcoffset() is None:
        raise ValueError("a calendar time needs a time zone")
    return moment.timestamp()


def _clean_busy(answer: Any) -> list[tuple[datetime, datetime]]:
    """Turn the app's busy times into UTC pairs, or refuse the whole answer.

    One bad entry spoils everything: leaving it out could make a busy hour look free.
    Entries of no length take no time and are left out.
    """
    raw = answer.get("busy") if isinstance(answer, dict) else None
    if not isinstance(raw, list) or len(raw) > _MOST_BUSY:
        raise CalendarError("The calendar's answer could not be read.")
    busy: list[tuple[datetime, datetime]] = []
    for entry in raw:
        if not (
            isinstance(entry, list)
            and len(entry) == 2
            and all(
                isinstance(n, int | float)
                and not isinstance(n, bool)
                and math.isfinite(n)
                and abs(n) < _LATEST
                for n in entry
            )
        ):
            raise CalendarError("The calendar's answer could not be read.")
        start, end = (datetime.fromtimestamp(n, UTC) for n in entry)
        if end > start:
            busy.append((start, end))
    return busy


def _line(value: Any, limit: int) -> str | None:
    """Return one printable line, or ``None`` for anything that is not text."""
    if not isinstance(value, str):
        return None
    return "".join(c for c in value if c.isprintable()).strip()[:limit] or None


def _clean_context(raw: dict[str, Any]) -> dict[str, Any]:
    """Keep only the fields we know, as short printable text."""
    document = raw.get("document")
    usable = isinstance(document, str) and document.startswith("/")
    return {
        "app": _line(raw.get("app"), 200),
        "title": _line(raw.get("title"), 300),
        "document": document if usable and "\0" not in str(document) else None,
        "titles_allowed": raw.get("titles_allowed") is True,
        "bundle": _line(raw.get("bundle"), 200),
    }


def _spoken(content: dict[str, Any]) -> tuple[float, float] | None:
    """Return when a phrase began and ended, in seconds ago. Anything odd is no time."""
    began, ended = content.get("began"), content.get("ended")
    if (
        content.get("by") == "voice"
        and isinstance(began, int | float)
        and isinstance(ended, int | float)
        and not isinstance(began, bool)
        and not isinstance(ended, bool)
        and math.isfinite(began)
        and math.isfinite(ended)
        and 0 <= ended <= began <= _OLDEST_PHRASE
    ):
        return float(began), float(ended)
    return None


def _clean_vitals(raw: Any) -> dict[str, Any]:
    """Keep only what we know: numbers by name, the heat word, and up to four apps."""
    if not isinstance(raw, dict):
        return {}

    def number(value: Any) -> bool:
        """Whether this is a real, finite number. ``True`` is not a number here."""
        return (
            isinstance(value, int | float)
            and not isinstance(value, bool)
            and math.isfinite(value)
        )

    clean: dict[str, Any] = {
        name: round(raw[name], 3) for name in _NUMBERS if number(raw.get(name))
    }
    if raw.get("heat") in {"Normal", "Raised", "High", "Critical"}:
        clean["heat"] = raw["heat"]
    apps = raw.get("busiest")
    clean["busiest"] = [
        {
            "name": "".join(c for c in str(app.get("name") or "") if c.isprintable())[
                :60
            ],
            "cores": round(app["share"], 2),
        }
        for app in (apps if isinstance(apps, list) else [])[:4]
        if isinstance(app, dict) and number(app.get("share"))
    ]
    return clean


class Companion:
    """The line to the app. Use it with ``async with``, from the event loop's thread."""

    def __init__(
        self,
        path: Path,
        words: Sequence[Sequence[str]],
        device: str,
        on_wake: Callable[[], None],
        show: Callable[[str], None],
        on_menu: Callable[[str, bool], None] = lambda _action, _on: None,
        on_review: Callable[
            [str, str, str, tuple[float, float] | None], None
        ] = lambda *_wish: None,
        on_asked: Callable[[str, bool], None] = lambda _number, _yes: None,
        language: str = "en_US",
    ) -> None:
        """Prepare the line.

        - ``path``: where the socket goes.
        - ``words``: the wake phrase, word by word, with accepted mishearings.
        - ``device``: the microphone's name, or ``"default"``.
        - ``on_wake``: called when the phrase was heard. It must not dawdle.
        - ``show``: prints one line.
        - ``on_menu``: called for a menu choice: what, and whether on or off.
        - ``on_review``: called for an answer in the review window: what, which change
          set, its fingerprint, and for a spoken one, how many seconds ago it began and
          ended.
        - ``on_asked``: called for a click on a question about one step.
        - ``language``: in which the wake phrase is listened for.
        """
        self._path = path
        self._words = [list(word) for word in words]
        self._device = device
        self._on_wake = on_wake
        self._show = show
        self._on_menu = on_menu
        self._on_review = on_review
        self._on_asked = on_asked
        self._language = language
        self._reviewing = asyncio.Lock()
        self._status: dict[str, Any] = {}
        self._server: asyncio.Server | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._callers: set[asyncio.Task[Any]] = set()
        self._standby = False
        self._push: Callable[[bytes], None] | None = None
        self._lost: Callable[[], None] = lambda: None
        self._capture = 0
        self._delivering = 0
        self._state: str | None = None
        self._jobs: list[dict[str, Any]] = []
        self._emergency: dict[str, Any] = {}
        self._voice: dict[str, Any] = {}
        self._map: list[dict[str, Any]] = []
        self._vitals: asyncio.Future[Any] | None = None
        self._question = 0
        self._waiting: asyncio.Future[Any] | None = None
        self._picture: bytearray | None = None
        self._asking = asyncio.Lock()

    @property
    def is_connected(self) -> bool:
        """Whether the app is there."""
        return self._writer is not None

    async def __aenter__(self) -> "Companion":
        """Open the socket, for this user only.

        Raises ``CompanionError`` if another Voi has it, or if the path will not do.
        """
        try:
            self._server = await sockets.open_private(self._path, self._answer)
        except sockets.SocketError as error:
            raise CompanionError(str(error)) from None
        return self

    async def __aexit__(self, *_error: object) -> None:
        """Hang up. The app quits by itself when the line drops, and its mic with it."""
        self._push = None
        if self._server is None:
            return
        self._server.close()
        for caller in self._callers:
            caller.cancel()
        await asyncio.gather(*self._callers, return_exceptions=True)
        with contextlib.suppress(OSError):
            self._path.unlink()

    # ------------------------------------------------------------------
    # What Python wants
    # ------------------------------------------------------------------

    def set_standby(self, on: bool) -> None:
        """Wait for the wake phrase, or stop waiting. Repeating it changes nothing."""
        if on != self._standby:
            self._standby = on
            self._send_standby()

    def start_capture(
        self, push: Callable[[bytes], None], lost: Callable[[], None]
    ) -> bool:
        """Ask for microphone audio, starting with what followed the wake phrase.

        ``lost`` is called if the app disappears meanwhile. Returns ``False`` if it is
        not there to begin with.

        Order matters: first "send it", then "stop waiting for the phrase". The other
        way round, the app would throw away the words it kept for us.
        """
        if self._writer is None:
            return False
        self._capture += 1
        self._push, self._lost = push, lost
        self._send({"type": "capture", "on": True, "id": self._capture})
        self.set_standby(False)
        return True

    def stop_capture(self) -> None:
        """No more audio. Anything still on its way is dropped."""
        if self._push is not None:
            self._push = None
            self._lost = lambda: None
            self._send({"type": "capture", "on": False, "id": self._capture})

    def show_state(self, name: str | None) -> None:
        """Change the pill, or hide it with ``None``."""
        if name != self._state:
            self._state = name
            self._send({"type": "state", "name": name})

    def show_status(self, *, talking: bool, muted: bool, wake: bool) -> None:
        """Keep the menu bar icon's menu truthful. Only changes are sent."""
        status = {"talking": talking, "muted": muted, "wake": wake}
        if status != self._status:
            self._status = status
            self._send({"type": "status", **status})

    def show_panel(self, visible: bool) -> bool:
        """Open or close the computer panel. ``False`` means the app is not there."""
        self._send({"type": "panel", "visible": visible})
        return self.is_connected

    async def show_review(self, head: dict[str, Any], text: str) -> bool:
        """Fill the review window. ``False`` means that nobody is there to show it.

        The text goes in pieces below the message limit, and each waits until the app
        has read enough of the ones before.
        """
        async with self._reviewing:
            writer = self._writer
            if writer is None:
                return False
            if not self._send_to(writer, {"type": "review", **head}):
                return False
            try:
                for start in range(0, len(text), _PIECE):
                    if self._writer is not writer:
                        return False
                    piece = text[start : start + _PIECE]
                    if not self._send_to(
                        writer, {"type": "review_text", "text": piece}
                    ):
                        return False
                    async with asyncio.timeout(_VITALS_SECONDS):
                        await writer.drain()
            except (OSError, TimeoutError):
                return False
            if self._writer is not writer:
                return False
            # Only now may the window offer its buttons.
            return self._send_to(writer, {"type": "review_end", "id": head["id"]})

    async def ask_vitals(self) -> dict[str, Any] | None:
        """Ask the app how the computer is doing. ``None`` if it does not answer.

        Only known numbers and a few short app names come back, whatever the app sends.
        """
        if self._writer is None:
            return None
        if self._vitals is None or self._vitals.done():
            self._vitals = asyncio.get_running_loop().create_future()
            self._send({"type": "vitals"})
        waiting = self._vitals
        try:
            async with asyncio.timeout(_VITALS_SECONDS):
                raw = await asyncio.shield(waiting)
        except TimeoutError:
            if self._vitals is waiting and not waiting.done():
                self._vitals = None
            return None
        return None if raw is None else _clean_vitals(raw)

    async def ask_context(self, refused: Sequence[str] = ()) -> dict[str, Any] | None:
        """Ask what is in front. ``None`` if the app does not answer in time."""
        details: dict[str, Any] = {"refuse": list(refused)} if refused else {}
        async with self._asking:
            answer = await self._ask("context", details)
        return _clean_context(answer) if isinstance(answer, dict) else None

    async def ask_picture(
        self, refused: Sequence[str]
    ) -> tuple[str | None, bytes | None]:
        """Ask for one picture of the front window.

        Returns the app's name and a JPEG, or a reason that is safe to show and
        ``None``.
        """
        async with self._asking:
            try:
                answer = await self._ask("picture", {"refuse": list(refused)})
                picture = bytes(self._picture or b"")
            finally:
                self._picture = None
        if not isinstance(answer, dict):
            return None, None
        name = _line(answer.get("app"), 200)
        if answer.get("size") == len(picture) and picture.startswith(_JPEG) and name:
            return name, picture
        return _line(answer.get("problem"), 200), None

    async def ask_busy(
        self, start: datetime, end: datetime
    ) -> list[tuple[datetime, datetime]]:
        """Ask when the user is busy between ``start`` and ``end``, in all calendars.

        Only times come back, never titles, places or people. Raises ``CalendarError``
        with a reason that is safe to say, and ``ValueError`` for times without a zone.
        """
        details = {"from": _seconds(start), "until": _seconds(end)}
        return _clean_busy(await self._ask_calendar("calendar_busy", details))

    async def add_event(
        self, title: str, start: datetime, end: datetime, notes: str
    ) -> str:
        """Add one event, exactly as the user approved it, and return its identifier.

        Only call this after the user's click on these exact words and times. Raises
        ``CalendarError`` with a reason that is safe to say.
        """
        details = {
            "title": title,
            "start": _seconds(start),
            "end": _seconds(end),
            "notes": notes,
        }
        answer = await self._ask_calendar("calendar_add", details)
        made = answer.get("event") if isinstance(answer, dict) else None
        if (
            not isinstance(made, str)
            or not 0 < len(made) <= _MOST_ID
            or not made.isprintable()
        ):
            raise CalendarError("The calendar's answer could not be read.")
        return made

    async def remove_event(self, event: str) -> None:
        """Remove one event that Voi added. The app refuses any other.

        Raises ``CalendarError`` with a reason that is safe to say.
        """
        answer = await self._ask_calendar("calendar_remove", {"event": event})
        if not isinstance(answer, dict) or answer.get("removed") is not True:
            raise CalendarError("The calendar's answer could not be read.")

    async def _ask_calendar(self, kind: str, details: dict[str, Any]) -> Any:
        """Ask the app a calendar question. A refusal from the app becomes an error."""
        return await self._ask_app(kind, details, _CALENDAR_SECONDS, CalendarError)

    async def ask_layout(
        self,
    ) -> tuple[list[free_space.Rect], free_space.Rect | None] | None:
        """Ask where the displays and the front window are, or ``None`` if unknown.

        Only frames come back: the app sends no titles, and anything else is dropped.
        A front window that makes no sense counts as none.
        """
        if self._writer is None:
            return None
        async with self._asking:
            answer = await self._ask("layout", {})
        if not isinstance(answer, dict):
            return None
        raw = answer.get("screens")
        if not isinstance(raw, list) or not 0 < len(raw) <= _MOST_SCREENS:
            return None
        screens = [_rect(screen) for screen in raw]
        found = [screen for screen in screens if screen is not None]
        if len(found) != len(screens):
            return None
        return found, _rect(answer.get("front"))

    async def front_process(self) -> int | None:
        """Return the process number of the app in front, or ``None`` if unknown.

        It tells Voi's own Chrome apart from yours, which has the same name.
        """
        if self._writer is None:
            return None
        async with self._asking:
            answer = await self._ask("layout", {})
        number = answer.get("pid") if isinstance(answer, dict) else None
        return number if type(number) is int and number > 0 else None

    async def pages_new(self) -> str:
        """Make a new Pages document; return its identifier. Raises ``PagesError``."""
        answer = await self._ask_app("pages_new", {}, _PAGES_SECONDS, PagesError)
        made = answer.get("document") if isinstance(answer, dict) else None
        if (
            not isinstance(made, str)
            or not 0 < len(made) <= _MOST_DOCUMENT_ID
            or not made.isprintable()
        ):
            raise PagesError("Pages' answer could not be read.")
        return made

    async def pages_add(self, document: str, text: str, font: str, size: int) -> None:
        """Add one paragraph at the end of ``document``. Raises ``PagesError``."""
        details = {"document": document, "text": text, "font": font, "size": size}
        answer = await self._ask_app("pages_add", details, _PAGES_SECONDS, PagesError)
        number = answer.get("paragraph") if isinstance(answer, dict) else None
        if not isinstance(number, int) or isinstance(number, bool):
            raise PagesError("Pages' answer could not be read.")

    async def pages_show(self, document: str, frame: free_space.Rect) -> None:
        """Place the document's window at ``frame`` and show it without focus."""
        x, y, width, height = frame.pixels()
        details = {"document": document, "x": x, "y": y, "width": width}
        details["height"] = height
        answer = await self._ask_app("pages_show", details, _PAGES_SECONDS, PagesError)
        if not isinstance(answer, dict) or answer.get("shown") is not True:
            raise PagesError("Pages' answer could not be read.")

    async def pages_save(self, document: str, path: Path) -> None:
        """Ask Pages to save ``document`` at ``path``. Pages may not say when it is
        done, so the caller looks for the file. Raises ``PagesError``."""
        details = {"document": document, "path": str(path)}
        answer = await self._ask_app("pages_save", details, _PAGES_SECONDS, PagesError)
        if not isinstance(answer, dict) or answer.get("saving") is not True:
            raise PagesError("Pages' answer could not be read.")

    async def _ask_app(
        self,
        kind: str,
        details: dict[str, Any],
        seconds: float,
        problem: type[CalendarError] | type[PagesError],
    ) -> Any:
        """Ask the app one question. Silence and refusals become ``problem``."""
        if self._writer is None:
            raise problem("The Voi app is not running.")
        async with self._asking:
            answer = await self._ask(kind, details, seconds)
        if answer is None:
            raise problem("The Voi app did not answer.")
        if isinstance(answer, dict) and "problem" in answer:
            raise problem(_line(answer["problem"], 200) or "The app refused.")
        return answer

    async def _ask(
        self, kind: str, details: dict[str, Any], seconds: float | None = None
    ) -> Any:
        """Ask one question and wait for its answer, or return ``None``.

        Each question has a number, so a late answer to an old one is ignored. Only one
        is asked at a time.
        """
        if self._writer is None:
            return None
        self._question += 1
        waiting = self._waiting = asyncio.get_running_loop().create_future()
        self._send({"type": kind, "id": self._question, **details})
        try:
            async with asyncio.timeout(seconds or _VITALS_SECONDS):
                return await waiting
        except TimeoutError:
            return None

    def show_emergency(self, engaged: bool, running: int) -> None:
        """Report the red button, and how many jobs are not proved to have stopped."""
        emergency = {"engaged": engaged, "running": running}
        if emergency != self._emergency:
            self._emergency = emergency
            self._send({"type": "emergency", **emergency})

    def show_voice(self, connected: bool, delay: float | None) -> None:
        """Report the line to Gemini and the last measured answer delay in seconds."""
        voice = {"connected": connected, "delay": delay, "microphone": self._device}
        if voice != self._voice:
            self._voice = voice
            self._send({"type": "voice", **voice})

    def show_map(self, jobs: list[dict[str, Any]]) -> None:
        """Update the live map. Only changes are sent. Too much is cut, newest kept."""
        while jobs and len(json.dumps(jobs, ensure_ascii=False)) > _MAP:
            for job in jobs:
                job["steps"] = job["steps"][len(job["steps"]) // 2 + 1 :]
            if not any(job["steps"] for job in jobs):
                jobs = jobs[: len(jobs) // 2]
        if jobs != self._map:
            self._map = jobs
            self._send({"type": "map", "jobs": jobs})

    def ask_step(self, number: str, title: str, detail: str) -> bool:
        """Ask the user about one step. ``False`` means that the app is not there."""
        writer = self._writer
        message = {"type": "ask", "id": number, "title": title, "detail": detail}
        return writer is not None and self._send_to(writer, message)

    def end_ask(self, number: str) -> None:
        """Take the question away."""
        self._send({"type": "ask_end", "id": number})

    def open_map(self, visible: bool) -> bool:
        """Open or close the live map. ``False`` means the app is not there."""
        self._send({"type": "map_panel", "visible": visible})
        return self.is_connected

    def show_jobs(self, jobs: list[dict[str, Any]]) -> None:
        """Update the job list on the panel. Only changes are sent."""
        if jobs != self._jobs:
            self._jobs = jobs
            self._send({"type": "jobs", "jobs": jobs})

    # ------------------------------------------------------------------
    # The line itself
    # ------------------------------------------------------------------

    def _send(self, message: dict[str, Any]) -> None:
        """Send without waiting. An app that does not read its post is hung up on."""
        writer = self._writer
        if writer is not None:
            self._send_to(writer, message)

    def _send_to(self, writer: asyncio.StreamWriter, message: dict[str, Any]) -> bool:
        """Send one message on ``writer``, refusing oversized or invalid JSON."""
        if writer.is_closing():
            return False
        if writer.transport.get_write_buffer_size() > _MAX_UNSENT:
            _log.warning("the companion does not read its messages")
            writer.transport.abort()
            return False
        try:
            data = protocol.pack(message)
        except protocol.ProtocolError as error:
            _log.warning("refused to send companion message: %s", error)
            return False
        writer.write(data)
        return True

    def _send_standby(self) -> None:
        """Send the phrase to wait for, or none."""
        self._send(
            {
                "type": "standby",
                "words": self._words if self._standby else None,
                "language": self._language,
                "device": self._device,
            }
        )

    async def _answer(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Deal with one caller from hello to goodbye."""
        if (caller := asyncio.current_task()) is not None:
            self._callers.add(caller)
            caller.add_done_callback(self._callers.discard)
        pinging: asyncio.Task[None] | None = None
        try:
            if not sockets.is_same_user(writer):
                _log.warning("a caller from another user was refused")
                return
            async with asyncio.timeout(_HELLO_SECONDS):
                kind, hello = await protocol.read(reader)
            if (
                self._writer is not None
                or kind != protocol.JSON
                or hello.get("type") != "hello"
                or hello.get("version") != protocol.VERSION
            ):
                _log.warning("a caller was refused")
                return
            self._writer = writer
            self._delivering = 0
            self._send_standby()
            self._send({"type": "state", "name": self._state})
            self._send({"type": "jobs", "jobs": self._jobs})
            self._send({"type": "status", **self._status})
            if self._emergency:
                self._send({"type": "emergency", **self._emergency})
            if self._voice:
                self._send({"type": "voice", **self._voice})
            pinging = asyncio.create_task(self._ping())
            while True:
                self._receive(*await protocol.read(reader))
        except (asyncio.IncompleteReadError, OSError, TimeoutError):
            pass  # The line dropped, or nobody said hello.
        except protocol.ProtocolError as error:
            _log.warning("the companion sent nonsense: %s", error)
        except asyncio.CancelledError:
            pass  # Voi is closing.
        finally:
            if pinging is not None:
                pinging.cancel()
            writer.close()
            if self._writer is writer:
                self._hung_up()

    def _hung_up(self) -> None:
        """The app is gone. Wake any waiters and release the microphone callback."""
        self._writer = None
        if self._vitals is not None and not self._vitals.done():
            self._vitals.set_result(None)
        self._vitals = None
        if self._waiting is not None and not self._waiting.done():
            self._waiting.set_result(None)
        self._waiting = None
        self._picture = None
        self._map = []
        lost = self._lost
        self._lost = lambda: None
        if self._push is not None:
            self._push = None
            lost()

    async def _ping(self) -> None:
        """Prove that Python is alive. After ten silent seconds, the app quits."""
        while True:
            await asyncio.sleep(_PING_SECONDS)
            self._send({"type": "ping"})

    def _receive(self, kind: int, content: Any) -> None:
        """Handle one message. Unknown ones are ignored, not obeyed."""
        if kind == protocol.AUDIO:
            # Audio that belongs to an earlier capture was spoken before a mute.
            if self._push is not None and self._delivering == self._capture:
                self._push(content)
            return
        if kind == protocol.IMAGE:
            if (
                self._picture is not None
                and len(self._picture) + len(content) <= _MAX_PICTURE
            ):
                self._picture += content
            return
        match content.get("type"):
            case "drawing":
                # Announces a picture. Pieces of an older one are dropped from here on.
                current = content.get("id") == self._question
                self._picture = bytearray() if current else None
            case "answer":
                if (
                    self._waiting is not None
                    and not self._waiting.done()
                    and content.get("id") == self._question
                ):
                    self._waiting.set_result(content.get("answer"))
            case "wake":
                if self._standby:
                    self._on_wake()
            case "capturing":
                capture_id = content.get("id")
                if isinstance(capture_id, int) and not isinstance(capture_id, bool):
                    self._delivering = capture_id
            case "menu":
                action, on = content.get("action"), content.get("on")
                if (
                    isinstance(action, str)
                    and action in MENU_ACTIONS
                    and isinstance(on, bool)
                ):
                    self._on_menu(action, on)
            case "review":
                wish = [content.get(key) for key in ("action", "id", "digest")]
                if all(isinstance(part, str) and len(part) <= 100 for part in wish):
                    action, which, digest = map(str, wish)
                    if content.get("by") == "button":
                        self._on_review(action, which, digest, None)
                    elif (spoken := _spoken(content)) is not None:
                        self._on_review(action, which, digest, spoken)
            case "asked":
                number, yes = content.get("id"), content.get("yes")
                if isinstance(number, str) and isinstance(yes, bool):
                    self._on_asked(number, yes)
            case "vitals":
                if self._vitals is not None and not self._vitals.done():
                    self._vitals.set_result(content.get("vitals"))
            case "problem":
                raw_text = content.get("text")
                text = (
                    "".join(c for c in raw_text if c.isprintable())
                    if isinstance(raw_text, str)
                    else ""
                )
                self._show(f"Wake listening: {text[:200]}")
            case _:
                pass
