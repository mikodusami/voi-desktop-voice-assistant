"""Tests for finding free time and booking it after a click.

"Now" is Monday 7 December 2026, 8:00 in New York, before working hours.
"""

from collections.abc import Awaitable, Callable
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from voi.execution import bookings, free_time
from voi.ipc import companion

pytestmark = pytest.mark.asyncio

NEW_YORK = ZoneInfo("America/New_York")
NOW = datetime(2026, 12, 7, 8, tzinfo=NEW_YORK)


def at(day: int, hour: int, minute: int = 0, month: int = 12) -> datetime:
    """A New York time."""
    year = 2027 if month < 11 else 2026
    return datetime(year, month, day, hour, minute, tzinfo=NEW_YORK)


class FakeLine:
    """A calendar that remembers what was asked of it."""

    def __init__(self) -> None:
        """Start empty and working."""
        self.busy: list[tuple[datetime, datetime]] = []
        self.asked: list[tuple[datetime, datetime]] = []
        self.added: list[tuple[str, datetime, datetime, str]] = []
        self.removed: list[str] = []
        self.problem: str | None = None
        self.remove_problem: str | None = None

    async def ask_busy(
        self, start: datetime, end: datetime
    ) -> list[tuple[datetime, datetime]]:
        """Return the busy times, or fail."""
        if self.problem:
            raise companion.CalendarError(self.problem)
        self.asked.append((start, end))
        return [(s, e) for s, e in self.busy if s < end and start < e]

    async def add_event(
        self, title: str, start: datetime, end: datetime, notes: str
    ) -> str:
        """Add, or fail."""
        if self.problem:
            raise companion.CalendarError(self.problem)
        self.added.append((title, start, end, notes))
        return f"E{len(self.added)}"

    async def remove_event(self, event: str) -> None:
        """Remove, or fail."""
        if self.remove_problem:
            raise companion.CalendarError(self.remove_problem)
        self.removed.append(event)


class FakeAsker:
    """Shows questions and answers them as told, like the approval desk."""

    def __init__(self, yes: bool = True) -> None:
        """Answer every question with ``yes``."""
        self.yes = yes
        self.questions: list[tuple[str, str]] = []

    async def ask_arrangement(
        self, title: str, detail: str, allowed: Callable[[], Awaitable[bool]]
    ) -> bool:
        """Record the question; after a yes, the stop has the last word."""
        self.questions.append((title, detail))
        return self.yes and await allowed()


class FakeStop:
    """The emergency stop, off unless pressed."""

    def __init__(self) -> None:
        """Not pressed."""
        self.pressed = False
        self.tools: list[str] = []

    async def may_act(self, tool: str) -> bool:
        """Allow while not pressed."""
        self.tools.append(tool)
        return not self.pressed


class World:
    """The tools with their fakes."""

    def __init__(self, yes: bool = True) -> None:
        """Build everything for 'now'."""
        self.line = FakeLine()
        self.asker = FakeAsker(yes)
        self.stop = FakeStop()
        self.shown: list[str] = []
        self.tools = bookings.BookingTools(
            self.line,
            self.asker,
            self.stop,
            self.shown.append,
            NEW_YORK,
            clock=lambda: NOW,
        )

    async def call(self, name: str, **arguments: Any) -> dict[str, Any]:
        """Call one function."""
        return dict(await self.tools.handle(name, arguments))


@pytest.fixture
def world() -> World:
    """A fresh world, ready to say yes."""
    return World()


# --- local_zone -----------------------------------------------------------------------


async def test_local_zone_follows_the_link(tmp_path: Path) -> None:
    """The name after ``zoneinfo/`` in the link's target is the zone."""
    link = tmp_path / "localtime"
    link.symlink_to("/var/db/timezone/zoneinfo/Europe/Berlin")
    assert bookings.local_zone(link) == ZoneInfo("Europe/Berlin")


@pytest.mark.parametrize(
    "target", [None, "/somewhere/else", "/x/zoneinfo/Not/AZone", "/x/zoneinfo/"]
)
async def test_local_zone_falls_back_to_utc(tmp_path: Path, target: str | None) -> None:
    """No link, an odd link or an unknown zone: UTC, not a crash."""
    link = tmp_path / "localtime"
    if target is not None:
        link.symlink_to(target)
    assert bookings.local_zone(link) == ZoneInfo("UTC")


# --- the forms ------------------------------------------------------------------------


async def test_names_match_the_declarations(world: World) -> None:
    """Each declared function is handled, and nothing else."""
    assert world.tools.names == {d["name"] for d in bookings.DECLARATIONS}
    assert (await world.call("send_invitations"))["error"]


# --- find_free_time -------------------------------------------------------------------


async def test_finding_the_next_seven_days(world: World) -> None:
    """Without dates: from now to the end of the seventh day, three slots."""
    found = await world.call("find_free_time", minutes=30)
    assert world.line.asked == [(NOW, at(14, 0))]
    assert [slot["say"] for slot in found["slots"]] == [
        "Monday 7 December at 9:00",
        "Tuesday 8 December at 9:00",
        "Wednesday 9 December at 9:00",
    ]
    assert found["slots"][0]["start"] == "2026-12-07T09:00"


async def test_busy_times_are_respected(world: World) -> None:
    """A meeting on Monday morning moves Monday's offer to after it, with room."""
    world.line.busy = [(at(7, 9), at(7, 11))]
    found = await world.call("find_free_time", minutes=60, how_many=1)
    assert [slot["start"] for slot in found["slots"]] == ["2026-12-07T11:15"]


async def test_dates_cover_whole_days(world: World) -> None:
    """From the start of the first day to the end of the last."""
    await world.call(
        "find_free_time", minutes=30, from_date="2026-12-09", until_date="2026-12-10"
    )
    assert world.line.asked == [(at(9, 0), at(11, 0))]


async def test_a_past_start_date_begins_now(world: World) -> None:
    """Free time in the past is no use."""
    await world.call("find_free_time", minutes=30, from_date="2026-12-01")
    assert world.line.asked[0][0] == NOW


async def test_no_free_time_is_said_plainly(world: World) -> None:
    """A full calendar gives no slots and a note that can be said."""
    world.line.busy = [(at(7, 0), at(14, 0))]
    found = await world.call("find_free_time", minutes=30)
    assert found["slots"] == []
    assert "9:00" in found["note"] and "Monday to Friday" in found["note"]


@pytest.mark.parametrize(
    "arguments",
    [
        {},
        {"minutes": 4},
        {"minutes": 481},
        {"minutes": "thirty"},
        {"minutes": 30, "how_many": 0},
        {"minutes": 30, "how_many": 6},
        {"minutes": 30, "from_date": "next week"},
        {"minutes": 30, "from_date": "2026-12-10", "until_date": "2026-12-09"},
        {"minutes": 30, "until_date": "2026-12-01"},
        {"minutes": 30, "from_date": "2026-12-08", "until_date": "2027-01-20"},
        {"minutes": 30, "secret": "x"},
    ],
)
async def test_unclear_searches_are_refused(
    world: World, arguments: dict[str, Any]
) -> None:
    """Odd lengths, dates and extras give an error, and nothing is asked."""
    found = await world.call("find_free_time", **arguments)
    assert found["error"]
    assert world.line.asked == []


async def test_a_calendar_problem_is_passed_on(world: World) -> None:
    """The app's reason reaches the user."""
    world.line.problem = "Voi may not use the calendar."
    found = await world.call("find_free_time", minutes=30)
    assert found == {"error": "Voi may not use the calendar."}


# --- book_event -----------------------------------------------------------------------


async def test_booking_asks_with_the_exact_details_then_adds(world: World) -> None:
    """The click window shows what will be added, and exactly that is added."""
    done = await world.call(
        "book_event",
        title="Follow-up with Sam",
        start="2026-12-08T10:15",
        minutes=30,
        notes="Bring the numbers",
    )
    ((title, detail),) = world.asker.questions
    assert title == "Add to your calendar"
    assert detail == (
        "Follow-up with Sam\n"
        "Tuesday 8 December 2026, 10:15 to 10:45 (America/New_York)\n"
        "Notes: Bring the numbers"
    )
    assert world.line.added == [
        ("Follow-up with Sam", at(8, 10, 15), at(8, 10, 45), "Bring the numbers")
    ]
    assert world.stop.tools == ["calendar.add"]
    assert world.tools.booked == ("E1",)
    assert "Tuesday 8 December at 10:15" in done["ok"]
    assert world.shown == ["[added 'Follow-up with Sam' to the calendar]"]


async def test_a_start_with_another_zone_is_shown_in_the_users(world: World) -> None:
    """15:15 UTC is 10:15 in New York, and that is what the user sees."""
    await world.call("book_event", title="Call", start="2026-12-08T15:15Z", minutes=15)
    assert "10:15 to 10:30" in world.asker.questions[0][1]
    assert world.line.added[0][1] == at(8, 10, 15)


async def test_no_click_means_no_booking(world: World) -> None:
    """Without a yes, nothing is added and that is said."""
    world.asker.yes = False
    done = await world.call(
        "book_event", title="Call", start="2026-12-08T10:00", minutes=15
    )
    assert "Nothing was booked" in done["declined"]
    assert world.line.added == [] and world.tools.booked == ()


async def test_the_stop_wins_over_a_click(world: World) -> None:
    """With the emergency stop pressed, a yes books nothing."""
    world.stop.pressed = True
    done = await world.call(
        "book_event", title="Call", start="2026-12-08T10:00", minutes=15
    )
    assert "declined" in done
    assert world.line.added == []


async def test_a_clash_is_shown_before_the_click(world: World) -> None:
    """The user decides, knowing that the time is already taken."""
    world.line.busy = [(at(8, 10), at(8, 11))]
    await world.call("book_event", title="Call", start="2026-12-08T10:30", minutes=15)
    assert "overlaps something already in your calendar" in world.asker.questions[0][1]


@pytest.mark.parametrize(
    "arguments",
    [
        {"title": "Call", "start": "2026-12-07T07:00", "minutes": 15},  # the past
        {"title": "Call", "start": "tomorrow at ten", "minutes": 15},
        {"title": "Call", "start": "2027-03-14T02:30", "minutes": 15},  # skipped hour
        {"title": "Call", "start": "2026-12-08T10:00", "minutes": 3},
        {"title": "", "start": "2026-12-08T10:00", "minutes": 15},
        {"title": "Two\nlines", "start": "2026-12-08T10:00", "minutes": 15},
        {"title": "Bell\x07", "start": "2026-12-08T10:00", "minutes": 15},
        {"title": "x" * 121, "start": "2026-12-08T10:00", "minutes": 15},
        {
            "title": "Call",
            "start": "2026-12-08T10:00",
            "minutes": 15,
            "notes": "y" * 1001,
        },
        {
            "title": "Call",
            "start": "2026-12-08T10:00",
            "minutes": 15,
            "notes": "\x1b[2J",
        },
        {"title": "Call", "start": "2026-12-08T10:00", "minutes": 15, "guests": "all"},
    ],
)
async def test_unclear_bookings_are_refused_before_asking(
    world: World, arguments: dict[str, Any]
) -> None:
    """Nothing odd reaches the click window, let alone the calendar."""
    done = await world.call("book_event", **arguments)
    assert done["error"]
    assert world.asker.questions == [] and world.line.added == []


async def test_notes_may_have_several_lines(world: World) -> None:
    """Notes are allowed line breaks, and are shown with them."""
    await world.call(
        "book_event", title="Call", start="2026-12-08T10:00", minutes=15, notes="a\nb"
    )
    assert world.asker.questions[0][1].endswith("Notes: a\nb")


async def test_without_notes_none_are_shown(world: World) -> None:
    """No notes, no notes line."""
    await world.call("book_event", title="Call", start="2026-12-08T10:00", minutes=15)
    assert "Notes" not in world.asker.questions[0][1]


async def test_a_calendar_that_cannot_be_checked_books_nothing(world: World) -> None:
    """Without knowing about clashes, nothing is offered for a click."""
    world.line.problem = "The Voi app is not running."
    done = await world.call(
        "book_event", title="Call", start="2026-12-08T10:00", minutes=15
    )
    assert done == {"error": "The Voi app is not running."}
    assert world.asker.questions == []


async def test_a_failed_add_is_said_and_not_remembered(world: World) -> None:
    """If the calendar refuses after the click, the user hears why."""

    async def refuse(*_args: Any) -> str:
        """Fail like a calendar with no default."""
        raise companion.CalendarError("There is no calendar for new events.")

    world.line.add_event = refuse  # type: ignore[method-assign]
    done = await world.call(
        "book_event", title="Call", start="2026-12-08T10:00", minutes=15
    )
    assert done == {"error": "There is no calendar for new events."}
    assert world.tools.booked == ()


# --- undo_booking ---------------------------------------------------------------------


async def book(world: World, hour: int) -> None:
    """Book one call on Tuesday."""
    await world.call(
        "book_event", title="Call", start=f"2026-12-08T{hour}:00", minutes=15
    )


async def test_undo_removes_the_last_booking_only(world: World) -> None:
    """Last booked, first undone."""
    await book(world, 10)
    await book(world, 11)
    assert "removed" in (await world.call("undo_booking"))["ok"]
    assert world.line.removed == ["E2"]
    assert world.tools.booked == ("E1",)
    assert world.stop.tools[-1] == "calendar.remove"


async def test_undo_with_nothing_booked(world: World) -> None:
    """There is nothing of Voi's to take back."""
    assert "nothing" in (await world.call("undo_booking"))["error"].casefold()


async def test_undo_takes_no_arguments(world: World) -> None:
    """Undo cannot be pointed at another event."""
    await book(world, 10)
    assert (await world.call("undo_booking", event="E-someone-else"))["error"]
    assert world.line.removed == []


async def test_undo_respects_the_stop(world: World) -> None:
    """During an emergency stop, nothing changes, and the booking is kept in mind."""
    await book(world, 10)
    world.stop.pressed = True
    assert (await world.call("undo_booking"))["error"]
    assert world.line.removed == [] and world.tools.booked == ("E1",)


async def test_undo_of_an_event_already_gone_forgets_it(world: World) -> None:
    """Deleted by hand meanwhile: said, and not tried again."""
    await book(world, 10)
    world.line.remove_problem = "That event is no longer in the calendar."
    assert (await world.call("undo_booking"))["error"].startswith("That event")
    assert world.tools.booked == ()


async def test_undo_that_fails_otherwise_keeps_it(world: World) -> None:
    """A calendar that does not answer may be asked again later."""
    await book(world, 10)
    world.line.remove_problem = "The Voi app did not answer."
    assert (await world.call("undo_booking"))["error"]
    assert world.tools.booked == ("E1",)


async def test_clock_is_used_for_now_and_defaults_to_the_real_one() -> None:
    """Without a clock, the real time is used: a booking in 2020 is in the past."""
    tools = bookings.BookingTools(
        FakeLine(), FakeAsker(), FakeStop(), lambda _line: None, NEW_YORK
    )
    done = await tools.handle(
        "book_event", {"title": "Call", "start": "2020-01-06T10:00", "minutes": 15}
    )
    assert "past" in done["error"]


async def test_other_working_days_are_named_in_the_note() -> None:
    """A weekend worker hears their own days when nothing is free."""
    line = FakeLine()
    line.busy = [(at(7, 0), at(14, 0))]
    weekend = free_time.Hours(days=frozenset({5, 6}))
    tools = bookings.BookingTools(
        line,
        FakeAsker(),
        FakeStop(),
        lambda _line: None,
        NEW_YORK,
        weekend,
        lambda: NOW,
    )
    found = await tools.handle("find_free_time", {"minutes": 30})
    assert found["note"].endswith("Saturday, Sunday.")
