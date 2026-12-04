"""Tests for finding free time in a calendar.

Most examples use the week of Monday 2026-12-07 in New York. The clock changes are those
of New York: back on Sunday 2026-11-01 (1:00 to 2:00 happens twice), forward on Sunday
2027-03-14 (2:00 to 3:00 does not happen).
"""

from datetime import UTC, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from hypothesis import given
from hypothesis import strategies as st

from voi.execution import free_time

NEW_YORK = ZoneInfo("America/New_York")
HALF_HOUR = timedelta(minutes=30)
HOUR = timedelta(hours=1)


def at(day: int, hour: int, minute: int = 0, month: int = 12) -> datetime:
    """A New York time in December 2026 (or another month of the same years)."""
    year = 2027 if month < 11 else 2026
    return datetime(year, month, day, hour, minute, tzinfo=NEW_YORK)


def span(start: datetime, end: datetime) -> free_time.Span:
    """Shorter to read than the class name."""
    return free_time.Span(start, end)


WEEK = span(at(7, 0), at(12, 0))
"""Monday 7 December to Saturday 12 December, midnight to midnight."""


def starts(found: list[free_time.Span]) -> list[datetime]:
    """Just the start times, for comparing."""
    return [one.start for one in found]


def find(
    busy: list[free_time.Span],
    window: free_time.Span = WEEK,
    length: timedelta = HALF_HOUR,
    **options: Any,
) -> list[free_time.Span]:
    """Half-hour slots in New York, with the defaults unless told otherwise."""
    return free_time.free_slots(busy, window, length, NEW_YORK, **options)


# --- Span --------------------------------------------------------------------------


def test_span_length_and_overlap() -> None:
    """Length is real time; touching spans do not overlap, sharing ones do."""
    morning = span(at(7, 9), at(7, 10))
    assert morning.length == HOUR
    assert not morning.overlaps(span(at(7, 10), at(7, 11)))
    assert morning.overlaps(span(at(7, 9, 59), at(7, 11)))
    assert span(at(7, 8), at(7, 12)).overlaps(morning)


def test_span_compares_across_zones() -> None:
    """The same moment in another zone is the same moment."""
    in_utc = span(
        datetime(2026, 12, 7, 14, tzinfo=UTC), datetime(2026, 12, 7, 15, tzinfo=UTC)
    )
    assert in_utc.overlaps(span(at(7, 9, 30), at(7, 9, 45)))


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (datetime(2026, 12, 7, 9), at(7, 10)),
        (at(7, 9), datetime(2026, 12, 7, 10)),
    ],
)
def test_span_needs_time_zones(start: datetime, end: datetime) -> None:
    """A time without a zone could be anywhere in the world, so it is refused."""
    with pytest.raises(ValueError, match="zone"):
        free_time.Span(start, end)


@pytest.mark.parametrize("end", [at(7, 9), at(7, 8)])
def test_span_needs_its_end_after_its_start(end: datetime) -> None:
    """Empty and backwards spans are mistakes."""
    with pytest.raises(ValueError, match="after"):
        free_time.Span(at(7, 9), end)


# --- Hours ---------------------------------------------------------------------------


def test_hours_default_to_a_working_week() -> None:
    """Without settings: Monday to Friday, nine to six."""
    hours = free_time.Hours()
    assert (hours.start, hours.end, hours.days) == (
        time(9),
        time(18),
        frozenset(range(5)),
    )


@pytest.mark.parametrize(
    "settings",
    [
        {"start": time(18), "end": time(9)},
        {"start": time(9), "end": time(9)},
        {"days": frozenset()},
        {"days": frozenset({7})},
        {"days": frozenset({-1, 2})},
    ],
)
def test_hours_refuse_nonsense(settings: dict[str, Any]) -> None:
    """Reversed or empty hours, no days and unknown weekdays are refused."""
    with pytest.raises(ValueError, match="hours"):
        free_time.Hours(**settings)


# --- free_slots: refusals -----------------------------------------------------------


@pytest.mark.parametrize(
    "options",
    [
        {"length": timedelta(0)},
        {"length": -HOUR},
        {"step": timedelta(0)},
        {"buffer": timedelta(minutes=-1)},
        {"most": 0},
    ],
)
def test_free_slots_refuses_bad_options(options: dict[str, Any]) -> None:
    """Lengths and steps need to be above zero, buffers not below, most at least 1."""
    with pytest.raises(ValueError):
        find([], **options)


def test_free_slots_refuses_a_window_longer_than_a_year() -> None:
    """A search over years is a mistake, and would take a while."""
    with pytest.raises(ValueError, match="year"):
        find([], span(at(1, 0), at(3, 0, month=12) + timedelta(days=400)))


# --- free_slots: ordinary weeks -----------------------------------------------------


def test_empty_week_offers_three_mornings() -> None:
    """With nothing booked, the first slot of the first three days."""
    assert starts(find([])) == [at(7, 9), at(8, 9), at(9, 9)]


def test_results_are_in_the_zone_asked_for() -> None:
    """Whatever zone the calendar used, the answers are in the user's."""
    busy = [
        span(
            datetime(2026, 12, 7, 14, tzinfo=UTC), datetime(2026, 12, 7, 15, tzinfo=UTC)
        )
    ]
    found = find(busy)
    assert all(
        one.start.tzinfo is NEW_YORK and one.end.tzinfo is NEW_YORK for one in found
    )
    assert found[0].start == at(7, 10, 15)


def test_without_spreading_the_earliest_slots_follow_each_other() -> None:
    """Earliest wherever they fall, and never overlapping one another."""
    assert starts(find([], one_per_day=False)) == [at(7, 9), at(7, 9, 30), at(7, 10)]


def test_spreading_gives_second_slots_only_after_every_day_has_one() -> None:
    """Two days, four suggestions: one each, then a second each, earliest first."""
    two_days = span(at(7, 0), at(9, 0))
    found = find([], two_days, most=4)
    assert starts(found) == [at(7, 9), at(7, 9, 30), at(8, 9), at(8, 9, 30)]


def test_buffer_keeps_room_after_a_meeting() -> None:
    """After a meeting until ten, ten minutes of room, then the next quarter hour."""
    assert find([span(at(7, 9), at(7, 10))])[0].start == at(7, 10, 15)


def test_no_buffer_allows_back_to_back() -> None:
    """Without a buffer, the slot starts as the meeting ends."""
    found = find([span(at(7, 9), at(7, 10))], buffer=timedelta(0))
    assert found[0].start == at(7, 10)


def test_buffer_also_keeps_room_before_a_meeting() -> None:
    """A slot ending five minutes before a meeting is too close; ten minutes is fine."""
    too_close = find([span(at(7, 9, 35), at(7, 16, 30))])
    assert too_close[0].start == at(7, 16, 45)
    just_right = find([span(at(7, 9, 40), at(7, 16, 30))])
    assert just_right[0].start == at(7, 9)


def test_overlapping_and_unsorted_meetings_are_combined() -> None:
    """Overlapping meetings block everything from the first start to the last end."""
    busy = [span(at(7, 9, 30), at(7, 10)), span(at(7, 9), at(7, 9, 45))]
    assert find(busy)[0].start == at(7, 10, 15)


def test_a_full_day_is_skipped() -> None:
    """A day booked from before work to after it offers nothing."""
    assert starts(find([span(at(7, 8), at(7, 19))])) == [at(8, 9), at(9, 9), at(10, 9)]


def test_meetings_outside_the_window_still_count() -> None:
    """A meeting that started before the search still blocks its time."""
    window = span(at(7, 9, 30), at(8, 0))
    found = find([span(at(7, 8), at(7, 11))], window)
    assert found[0].start == at(7, 11, 15)


def test_search_starting_mid_morning_starts_at_the_next_quarter() -> None:
    """At 10:07 the first offer is 10:15, never 10:07."""
    assert find([], span(at(7, 10, 7), at(8, 0)))[0].start == at(7, 10, 15)


def test_odd_working_hours_start_on_the_next_mark() -> None:
    """Work starting at 9:10 gives a first slot at 9:15, counted from midnight."""
    hours = free_time.Hours(start=time(9, 10))
    assert find([], hours=hours)[0].start == at(7, 9, 15)


def test_weekend_is_skipped() -> None:
    """From Friday afternoon, the next offers are on Monday."""
    found = find([], span(at(11, 17), at(16, 0)))
    assert starts(found) == [at(11, 17), at(14, 9), at(15, 9)]


def test_a_slot_must_end_by_closing_time() -> None:
    """An hour starting at 17:30 would end after six, so it is not offered."""
    found = find([], span(at(11, 17, 30), at(15, 0)), length=HOUR)
    assert found[0].start == at(14, 9)


def test_a_meeting_longer_than_the_working_day_finds_nothing() -> None:
    """Ten hours do not fit into nine."""
    assert find([], length=timedelta(hours=10)) == []


def test_a_window_outside_working_hours_finds_nothing() -> None:
    """Early morning only: nothing to offer."""
    assert find([], span(at(7, 5), at(7, 8))) == []


def test_fewer_slots_than_most_returns_what_there_is() -> None:
    """Asking for ten in a window with two gives two."""
    window = span(at(7, 17), at(7, 18))
    assert starts(find([], window, most=10)) == [at(7, 17), at(7, 17, 30)]


# --- free_slots: clocks that change --------------------------------------------------


def test_nine_stays_nine_when_the_clocks_go_forward() -> None:
    """Friday before and Monday after the change both start at nine, local time."""
    window = span(at(12, 0, month=3), at(17, 0, month=3))
    found = find([], window)
    assert [one.start.time() for one in found] == [time(9)] * 3
    assert found[0].start.utcoffset() != found[1].start.utcoffset()


def test_skipped_hour_is_not_offered() -> None:
    """On 14 March 2027, 2:00 and 2:30 do not exist in New York."""
    night = free_time.Hours(start=time(1), end=time(5), days=frozenset(range(7)))
    window = span(at(14, 0, month=3), at(15, 0, month=3))
    found = find([], window, hours=night, step=HALF_HOUR, one_per_day=False, most=10)
    assert [one.start.time() for one in found] == [
        time(1),
        time(1, 30),
        time(3),
        time(3, 30),
        time(4),
        time(4, 30),
    ]
    assert all(one.length == HALF_HOUR for one in found)


def test_hour_that_happens_twice_is_offered_once() -> None:
    """On 1 November 2026, 1:00 to 2:00 happens twice; it is offered the first time."""
    night = free_time.Hours(start=time(1), end=time(3), days=frozenset(range(7)))
    window = span(at(1, 0, month=11), at(2, 0, month=11))
    found = find([], window, hours=night, step=HALF_HOUR, one_per_day=False, most=10)
    assert [one.start.time() for one in found] == [
        time(1),
        time(1, 30),
        time(2),
        time(2, 30),
    ]
    assert all(one.length == HALF_HOUR for one in found)


# --- free_slots: properties ----------------------------------------------------------


@st.composite
def calendars(draw: st.DrawFn) -> list[free_time.Span]:
    """Up to eight meetings somewhere in the week, any length up to a day."""
    meetings = []
    for _ in range(draw(st.integers(0, 8))):
        start = WEEK.start + timedelta(minutes=draw(st.integers(-600, 7 * 24 * 60)))
        meetings.append(
            span(start, start + timedelta(minutes=draw(st.integers(1, 1440))))
        )
    return meetings


@given(
    calendars(),
    st.integers(1, 240),
    st.sampled_from([5, 15, 30, 60]),
    st.integers(0, 30),
    st.integers(1, 6),
    st.booleans(),
)
def test_free_slot_promises(
    busy: list[free_time.Span],
    minutes: int,
    step: int,
    buffer: int,
    most: int,
    spread: bool,
) -> None:
    """In the window, in working hours, the right length, clear of meetings and of
    each other, earliest first, and no more than asked for."""
    hours = free_time.Hours()
    gap = timedelta(minutes=buffer)
    found = free_time.free_slots(
        busy,
        WEEK,
        timedelta(minutes=minutes),
        NEW_YORK,
        hours,
        timedelta(minutes=step),
        gap,
        most,
        spread,
    )
    assert len(found) <= most
    moments = [one.start.astimezone(UTC) for one in found]
    assert moments == sorted(moments)
    for number, one in enumerate(found):
        assert WEEK.start <= one.start and one.end <= WEEK.end
        assert one.length == timedelta(minutes=minutes)
        assert one.start.weekday() in hours.days
        assert hours.start <= one.start.time() and one.end.time() <= hours.end
        assert one.start.date() == one.end.date()
        assert (one.start.hour * 60 + one.start.minute) % step == 0
        for meeting in busy:
            assert not one.overlaps(span(meeting.start - gap, meeting.end + gap))
        for other in found[number + 1 :]:
            assert not one.overlaps(other)
