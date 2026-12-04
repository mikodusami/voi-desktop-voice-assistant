"""Finds free time in your calendar and books it, after your click.

"Book a follow-up with Sam next week" becomes three small steps:

1. ``find_free_time``: the Swift app says when you are busy (times only, no titles),
   and ``free_time`` picks a few slots in your working hours.
2. ``book_event``: you see the exact title, time and notes in Voi's window, and click.
   No click, no booking. A spoken yes does not count, because a voice can be anyone's.
3. ``undo_booking``: takes back the last event Voi booked in this conversation. Voi
   cannot remove anything else, and the app checks that too.

The emergency stop blocks booking and undoing, also after a click.

Requirements: R04, R12.2, R13.1, R20.
"""

import contextlib
from collections.abc import Awaitable, Callable, Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any, Final, Protocol
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from voi.execution import free_time
from voi.ipc import companion

__all__ = ["DECLARATIONS", "BookingTools", "local_zone"]

DECLARATIONS: Final[tuple[Mapping[str, Any], ...]] = (
    {
        "name": "find_free_time",
        "description": (
            "Find free time in the user's calendar for a meeting or a block of work."
            " Dates are YYYY-MM-DD in the user's time zone; leave them out for the next"
            " seven days. Returns a few slots in working hours to offer the user."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "minutes": {"type": "integer", "description": "Length, 5 to 480."},
                "from_date": {"type": "string"},
                "until_date": {"type": "string"},
                "how_many": {"type": "integer", "description": "1 to 5, usually 3."},
            },
            "required": ["minutes"],
        },
    },
    {
        "name": "book_event",
        "description": (
            "Add one event to the user's calendar. The user must click yes on the"
            " screen; tell them it is waiting there. Use a start time from"
            " find_free_time or one the user said, as YYYY-MM-DDTHH:MM in their zone."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "start": {"type": "string"},
                "minutes": {"type": "integer", "description": "Length, 5 to 480."},
                "notes": {"type": "string"},
            },
            "required": ["title", "start", "minutes"],
        },
    },
    {
        "name": "undo_booking",
        "description": "Remove the last event Voi booked in this conversation.",
        "parameters": {"type": "object", "properties": {}},
    },
)
"""The forms for the calendar."""

LONGEST_SEARCH_DAYS: Final[int] = 31
"""A search for free time covers at most a month."""

_DAYS: Final[tuple[str, ...]] = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)


class _Form(BaseModel):
    """A form with no room for extra wishes."""

    model_config = ConfigDict(extra="forbid")


class _Search(_Form):
    """What ``find_free_time`` may be given."""

    minutes: int = Field(ge=5, le=480)
    from_date: date | None = None
    until_date: date | None = None
    how_many: int = Field(default=3, ge=1, le=5)


class _Booking(_Form):
    """What ``book_event`` may be given. Text is checked again for invisible signs."""

    title: str = Field(min_length=1, max_length=120)
    start: str = Field(max_length=40)
    minutes: int = Field(ge=5, le=480)
    notes: str = Field(default="", max_length=1000)


class _Nothing(_Form):
    """``undo_booking`` takes nothing, so it cannot be pointed at another event."""


class CalendarLine(Protocol):
    """What the Swift app offers. In real life, ``ipc.companion.Companion``."""

    async def ask_busy(
        self, start: datetime, end: datetime
    ) -> list[tuple[datetime, datetime]]:
        """When the user is busy. Raises ``CalendarError``."""
        ...

    async def add_event(
        self, title: str, start: datetime, end: datetime, notes: str
    ) -> str:
        """Add one event; return its identifier. Raises ``CalendarError``."""
        ...

    async def remove_event(self, event: str) -> None:
        """Remove one of Voi's events. Raises ``CalendarError``."""
        ...


class Asker(Protocol):
    """Who shows the question and takes the click. ``runtime.asking.ApprovalDesk``."""

    async def ask_arrangement(
        self, title: str, detail: str, allowed: Callable[[], Awaitable[bool]]
    ) -> bool:
        """Ask, and let ``allowed`` have the last word after a yes."""
        ...


class Acting(Protocol):
    """Who checks the emergency stop. ``security.engine.PermissionEngine``."""

    async def may_act(self, tool: str) -> bool:
        """Whether one clicked action may happen now."""
        ...


def local_zone(link: Path = Path("/etc/localtime")) -> ZoneInfo:
    """This Mac's time zone, from where ``/etc/localtime`` points, or UTC.

    macOS keeps the zone as a link into the zone database, such as
    ``/var/db/timezone/zoneinfo/Europe/Berlin``. The name after ``zoneinfo/`` is the
    zone. Anything unexpected gives UTC, and times are then said in UTC.
    """
    with contextlib.suppress(OSError, ValueError, ZoneInfoNotFoundError):
        _, found, name = str(link.readlink()).partition("zoneinfo/")
        if found and name:
            return ZoneInfo(name)
    return ZoneInfo("UTC")


class BookingTools:
    """Handles the calendar forms, and remembers what it booked in this conversation."""

    def __init__(
        self,
        line: CalendarLine,
        asker: Asker,
        permissions: Acting,
        show: Callable[[str], None],
        zone: ZoneInfo,
        hours: free_time.Hours | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        """Remember the app, who asks, who checks the stop, and how to say things."""
        self._line = line
        self._asker = asker
        self._permissions = permissions
        self._show = show
        self._zone = zone
        self._hours = hours or free_time.Hours()
        self._clock = clock or (lambda: datetime.now(UTC))
        self._booked: list[str] = []

    @property
    def names(self) -> frozenset[str]:
        """The functions this handles."""
        return frozenset(tool["name"] for tool in DECLARATIONS)

    @property
    def booked(self) -> Sequence[str]:
        """Identifiers of the events booked in this conversation, oldest first."""
        return tuple(self._booked)

    async def handle(
        self, name: str, arguments: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        """Answer one call. Every problem becomes an ``error`` that can be said."""
        try:
            if name == "find_free_time":
                return await self._find(_Search.model_validate(arguments))
            if name == "book_event":
                return await self._book(_Booking.model_validate(arguments))
            if name == "undo_booking":
                _Nothing.model_validate(arguments)
                return await self._undo()
        except ValidationError as error:
            wrong = ", ".join(
                str(part["loc"][0]) for part in error.errors() if part["loc"]
            )
            return {"error": f"These details are not right: {wrong or 'the form'}."}
        except companion.CalendarError as error:
            return {"error": str(error)}
        return {"error": "There is no such function."}

    async def _find(self, search: _Search) -> Mapping[str, Any]:
        """Ask for busy times and pick slots, from now at the earliest."""
        now = self._clock().astimezone(self._zone)
        first = search.from_date or now.date()
        last = search.until_date or first + timedelta(days=6)
        start = max(now, self._midnight(first))
        end = self._midnight(last + timedelta(days=1))
        if end <= start:
            return {"error": "That time is already over."}
        if end - start > timedelta(days=LONGEST_SEARCH_DAYS):
            return {"error": f"Search at most {LONGEST_SEARCH_DAYS} days at a time."}
        busy = await self._line.ask_busy(start, end)
        slots = free_time.free_slots(
            [free_time.Span(s, e) for s, e in busy],
            free_time.Span(start, end),
            timedelta(minutes=search.minutes),
            self._zone,
            self._hours,
            most=search.how_many,
        )
        found = [
            {"say": _say(slot.start), "start": f"{slot.start:%Y-%m-%dT%H:%M}"}
            for slot in slots
        ]
        if found:
            return {"slots": found}
        return {
            "slots": [],
            "note": f"No free {search.minutes} minutes in working hours, "
            f"{_clock(self._hours.start)} to {_clock(self._hours.end)}, "
            f"{_days(self._hours.days)}.",
        }

    async def _book(self, booking: _Booking) -> Mapping[str, Any]:
        """Check the details, show them, and add the event only after a click."""
        if not booking.title.isprintable():
            return {"error": "The title must be one line of plain text."}
        if not all(c.isprintable() or c == "\n" for c in booking.notes):
            return {"error": "The notes have invisible characters."}
        start = self._time(booking.start)
        if start is None:
            return {"error": "The start time is not clear. Use YYYY-MM-DDTHH:MM."}
        if start <= self._clock():
            return {"error": "That time is in the past."}
        end = (start.astimezone(UTC) + timedelta(minutes=booking.minutes)).astimezone(
            self._zone
        )
        clashes = await self._line.ask_busy(start, end)
        lines = [
            booking.title,
            f"{_day(start)} {start.year}, {_clock(start)} to {_clock(end)}"
            f" ({self._zone.key})",
        ]
        if booking.notes:
            lines.append(f"Notes: {booking.notes}")
        if clashes:
            lines.append("This overlaps something already in your calendar.")
        allowed = await self._asker.ask_arrangement(
            "Add to your calendar",
            "\n".join(lines),
            lambda: self._permissions.may_act("calendar.add"),
        )
        if not allowed:
            return {
                "declined": "The user did not allow it in time. Nothing was booked."
            }
        made = await self._line.add_event(booking.title, start, end, booking.notes)
        self._booked.append(made)
        self._show(f"[added '{booking.title}' to the calendar]")
        return {"ok": f"Booked '{booking.title}' for {_say(start)}. It can be undone."}

    async def _undo(self) -> Mapping[str, Any]:
        """Remove the newest booking of this conversation, while the stop is off."""
        if not self._booked:
            return {"error": "Voi has booked nothing in this conversation."}
        if not await self._permissions.may_act("calendar.remove"):
            return {"error": "Voi may not change the calendar right now."}
        try:
            await self._line.remove_event(self._booked[-1])
        except companion.CalendarError as error:
            if "no longer" in str(error):
                self._booked.pop()  # Gone already; trying again would not help.
            raise
        self._booked.pop()
        return {"ok": "The last booking was removed from the calendar."}

    def _midnight(self, day: date) -> datetime:
        """The start of ``day`` in the user's zone."""
        return datetime.combine(day, time(), tzinfo=self._zone)

    def _time(self, text: str) -> datetime | None:
        """A start time in the user's zone, or ``None`` if unclear or nonexistent.

        Without a zone, the user's is meant. A time inside the hour that a clock change
        skips does not exist, and is refused rather than guessed.
        """
        try:
            moment = datetime.fromisoformat(text)
        except ValueError:
            return None
        if moment.utcoffset() is not None:
            return moment.astimezone(self._zone)
        local = moment.replace(tzinfo=self._zone)
        if local.astimezone(UTC).astimezone(self._zone).replace(tzinfo=None) != moment:
            return None
        return local


def _clock(moment: datetime | time) -> str:
    """Like 9:00 or 17:45."""
    return f"{moment.hour}:{moment.minute:02d}"


def _day(moment: datetime) -> str:
    """Like Tuesday 8 December."""
    return f"{_DAYS[moment.weekday()]} {moment.day} {moment:%B}"


def _say(moment: datetime) -> str:
    """Like Tuesday 8 December at 10:15."""
    return f"{_day(moment)} at {_clock(moment)}"


def _days(days: frozenset[int]) -> str:
    """Working days in words: "Monday to Friday", or a list."""
    if days == frozenset(range(5)):
        return "Monday to Friday"
    return ", ".join(_DAYS[day] for day in sorted(days))
