"""Finds free time in a calendar, the way a good assistant would offer it.

"Book a follow-up with Sam next week" needs three things: what is already in the
calendar, when you work, and how long the meeting is. This file turns those into a few
suggestions, earliest first and preferably on different days, so that "Tuesday at ten,
Wednesday at two or Thursday at nine?" is one sentence away.

Rules of good manners:

- Only inside your working hours, on your working days, in your time zone.
- A little room around every meeting you already have (``buffer``), so nothing is booked
  back to back unless you ask for that.
- Start times on tidy marks (``step``, a quarter of an hour by default), counted from
  local midnight: 9:00 and 9:15, never 9:07.
- Not in the past, and not too soon: ``window`` starts where the search starts.

Daylight saving is handled: working hours are wall-clock times, so 9:00 stays 9:00 on
the day the clocks change. A start time that does not exist that day (it falls into the
hour the clocks skip) is not offered.

This file only does arithmetic. Reading the calendar and booking happen elsewhere,
booking only after the user's yes.

Requirements: R04 (general work), R20.
"""

import bisect
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

__all__ = ["MOST_DAYS", "Hours", "Span", "free_slots"]

MOST_DAYS = 366
"""The longest search, in days. Longer ones are refused as mistakes."""

_Stretch = tuple[datetime, datetime]
"""A start and an end in UTC, for the arithmetic inside this file."""


@dataclass(frozen=True)
class Span:
    """A stretch of time with a real start and end, both with a time zone.

    The end comes after the start; zero-length spans are refused.
    """

    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        """Refuse times without a zone, and ends that do not come after the start."""
        if self.start.utcoffset() is None or self.end.utcoffset() is None:
            raise ValueError("a time needs a time zone, or it could be anywhere")
        if _utc(self.end) <= _utc(self.start):
            raise ValueError(f"a span must end after it starts: {self}")

    @property
    def length(self) -> timedelta:
        """How long the span lasts, in real time, also across a clock change."""
        return _utc(self.end) - _utc(self.start)

    def overlaps(self, other: "Span") -> bool:
        """Whether the two share any time. Touching ends share none."""
        return _utc(self.start) < _utc(other.end) and _utc(other.start) < _utc(self.end)


@dataclass(frozen=True)
class Hours:
    """When you work: from ``start`` to ``end`` on each of ``days``.

    ``days`` are weekday numbers, Monday 0 to Sunday 6. ``start`` must come before
    ``end`` on the same day; shifts past midnight are not supported.
    """

    start: time = time(9)
    end: time = time(18)
    days: frozenset[int] = frozenset(range(5))

    def __post_init__(self) -> None:
        """Refuse empty or reversed hours, unknown weekdays and no days at all."""
        if self.start >= self.end:
            raise ValueError(f"working hours must start before they end: {self}")
        if not self.days or not self.days <= frozenset(range(7)):
            raise ValueError(f"working hours need weekdays from 0 to 6: {self}")


def free_slots(
    busy: Iterable[Span],
    window: Span,
    length: timedelta,
    zone: ZoneInfo,
    hours: Hours | None = None,
    step: timedelta = timedelta(minutes=15),
    buffer: timedelta = timedelta(minutes=10),
    most: int = 3,
    one_per_day: bool = True,
) -> list[Span]:
    """Up to ``most`` free spans of ``length`` inside ``window``, earliest first.

    ``busy`` may be in any order, overlap and reach outside the window. Each one is
    widened by ``buffer`` on both sides. With ``one_per_day``, the first free slot of
    each day is offered before a second one on any day, so the suggestions spread over
    the days; without it, the earliest slots are offered, wherever they fall.

    The results are in ``zone``. Raises ``ValueError`` for a length or step that is not
    above zero, a negative buffer, ``most`` below 1, or a window longer than
    ``MOST_DAYS``. Suggestions never overlap each other.
    """
    hours = hours or Hours()
    if length <= timedelta(0):
        raise ValueError("a meeting needs a length above zero")
    if step <= timedelta(0):
        raise ValueError("the step between start times must be above zero")
    if buffer < timedelta(0):
        raise ValueError("the room around meetings cannot be negative")
    if most < 1:
        raise ValueError("ask for at least one suggestion")
    if window.length > timedelta(days=MOST_DAYS):
        raise ValueError("search at most a year at a time")
    blocked = _merged(
        (_utc(one.start) - buffer, _utc(one.end) + buffer) for one in busy
    )
    days = []
    day = window.start.astimezone(zone).date()
    while day <= window.end.astimezone(zone).date():
        if day.weekday() in hours.days:
            days.append(_slots_on(day, hours, zone, step, length, window, blocked))
        day += timedelta(days=1)
    chosen = _choose(days, most, one_per_day)
    return [Span(start.astimezone(zone), end.astimezone(zone)) for start, end in chosen]


def _merged(stretches: Iterable[_Stretch]) -> list[_Stretch]:
    """Busy stretches sorted, with overlapping and touching ones joined into one."""
    joined: list[_Stretch] = []
    for start, end in sorted(stretches):
        if joined and start <= joined[-1][1]:
            joined[-1] = (joined[-1][0], max(joined[-1][1], end))
        else:
            joined.append((start, end))
    return joined


def _slots_on(
    day: date,
    hours: Hours,
    zone: ZoneInfo,
    step: timedelta,
    length: timedelta,
    window: Span,
    blocked: Sequence[_Stretch],
) -> list[_Stretch]:
    """The free slots of one day, earliest first, none overlapping another.

    Start times are walked on the wall clock, on marks counted from local midnight, so
    9:00 stays 9:00 when the clocks change. Lengths and limits are checked in UTC.
    """
    midnight = datetime.combine(day, time())
    closing_wall = datetime.combine(day, hours.end)
    closing = _utc(closing_wall.replace(tzinfo=zone))
    since_midnight = datetime.combine(day, hours.start) - midnight
    wall = midnight + step * -(-since_midnight // step)  # rounded up to the next mark
    free_from, until = _utc(window.start), _utc(window.end)
    found: list[_Stretch] = []
    while wall <= closing_wall:
        local = wall.replace(tzinfo=zone)
        if _exists(local):
            start = _utc(local)
            end = start + length
            fits = start >= free_from and end <= closing and end <= until
            if fits and not _clashes(start, end, blocked):
                found.append((start, end))
                free_from = end
        wall += step
    return found


def _exists(local: datetime) -> bool:
    """Whether a wall-clock time really happens, rather than in a skipped hour.

    A time that does not exist comes back from a trip through UTC as another time.
    """
    return local.astimezone(UTC).astimezone(local.tzinfo).replace(
        tzinfo=None
    ) == local.replace(tzinfo=None)


def _clashes(start: datetime, end: datetime, blocked: Sequence[_Stretch]) -> bool:
    """Whether ``start`` to ``end`` overlaps a busy stretch; ``blocked`` is merged."""
    # The first busy stretch that ends after ``start`` is the only one that can clash,
    # because merged stretches are sorted and do not overlap.
    after = bisect.bisect_right([stretch_end for _, stretch_end in blocked], start)
    return after < len(blocked) and blocked[after][0] < end


def _choose(days: list[list[_Stretch]], most: int, one_per_day: bool) -> list[_Stretch]:
    """Pick up to ``most`` slots from the days' lists, and put them in time order."""
    if not one_per_day:
        return [slot for slots in days for slot in slots][:most]
    chosen: list[_Stretch] = []
    turn = 0
    while len(chosen) < most and any(len(slots) > turn for slots in days):
        for slots in days:
            if len(slots) > turn and len(chosen) < most:
                chosen.append(slots[turn])
        turn += 1
    return sorted(chosen)


def _utc(moment: datetime) -> datetime:
    """The same moment in UTC.

    Python compares and subtracts two times of the same zone by their clock faces, which
    is wrong across a clock change. In UTC the clock never jumps, so all arithmetic here
    happens in UTC.
    """
    return moment.astimezone(UTC)
