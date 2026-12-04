"""Tests for changes given to running jobs, on real pipes (D-101)."""

import contextlib
import json
import os
from collections.abc import Iterator
from uuid import uuid4

import pytest

from voi.agents import steering


class Claude:
    """The reading end of a pipe, as Claude Code would have it, and what it took in."""

    def __init__(self) -> None:
        """A fresh pipe; nothing taken in yet."""
        self.reading, writing = os.pipe()
        self.heard = 0
        """How many messages Claude Code has repeated, that is, taken in."""
        self.channel = steering.Channel(writing, lambda: self.heard)

    def messages(self) -> list[dict[str, object]]:
        """Every message written so far."""
        os.set_blocking(self.reading, False)
        data = b""
        while True:
            try:
                part = os.read(self.reading, 65536)
            except BlockingIOError:
                break
            if not part:
                break
            data += part
        return [json.loads(line) for line in data.splitlines()]

    def leave(self) -> None:
        """Claude Code is gone: its end of the pipe closes."""
        os.close(self.reading)


@pytest.fixture
def claude() -> Iterator[Claude]:
    """A listening Claude, cleaned up afterwards."""
    made = Claude()
    yield made
    made.channel.close()
    with contextlib.suppress(OSError):
        os.close(made.reading)


def test_nobody_listening_means_not_delivered() -> None:
    """A task that is not running live cannot be told anything."""
    assert steering.SteeringDesk().tell(uuid4(), "skip Amazon") is False


def test_a_change_arrives_as_a_message_from_the_user(claude: Claude) -> None:
    """One line of JSON in Claude Code's own input format, marked as the user's."""
    desk, task = steering.SteeringDesk(), uuid4()
    claude.channel.send("Do the job in your instructions.")
    with desk.listening(task, claude.channel):
        assert desk.tell(task, "  skip\n Amazon  ") is True
        assert claude.messages()[1:] == [
            {
                "type": "user",
                "message": {
                    "role": "user",
                    "content": "The user adds, by voice: skip Amazon",
                },
            }
        ]
        # The job was message 1; this change is message 2.
        assert desk.changes_of(task) == [steering.Change("skip Amazon", 2)]


@pytest.mark.parametrize(
    "words", ["", "   ", "x" * (steering.MOST_WORDS + 1), "bell\x07", "esc\x1b[2J"]
)
def test_odd_words_are_refused(claude: Claude, words: str) -> None:
    """Nothing empty, nothing long, nothing invisible."""
    desk, task = steering.SteeringDesk(), uuid4()
    with desk.listening(task, claude.channel), pytest.raises(ValueError):
        desk.tell(task, words)
    assert claude.messages() == []


def test_the_longest_change_is_fine(claude: Claude) -> None:
    """Exactly the most characters still goes in."""
    desk, task = steering.SteeringDesk(), uuid4()
    with desk.listening(task, claude.channel):
        assert desk.tell(task, "y" * steering.MOST_WORDS)


def test_a_job_takes_only_so_many_changes(claude: Claude) -> None:
    """After the most changes, more are not delivered."""
    desk, task = steering.SteeringDesk(), uuid4()
    with desk.listening(task, claude.channel):
        for number in range(steering.MOST_CHANGES):
            assert desk.tell(task, f"change {number}")
        assert desk.tell(task, "one too many") is False
    assert len(claude.messages()) == steering.MOST_CHANGES


def test_afterwards_voi_knows_which_changes_were_seen(claude: Claude) -> None:
    """Used if Claude Code took it in; unused if it never did, as when it had already
    answered."""
    desk, task = steering.SteeringDesk(), uuid4()
    with desk.listening(task, claude.channel):
        desk.tell(task, "early")
        claude.heard += 1
        desk.tell(task, "late")
        assert [c.used for c in desk.changes_of(task)] == [None, None]
    assert [(c.words, c.used) for c in desk.changes_of(task)] == [
        ("early", True),
        ("late", False),
    ]


def test_settling_twice_keeps_the_first_verdict(claude: Claude) -> None:
    """A late count does not turn an unseen change into a seen one."""
    claude.channel.tell("skip")
    claude.channel.settle()
    claude.heard += 1
    claude.channel.settle()
    assert [c.used for c in claude.channel.changes] == [False]


def test_after_the_job_nothing_more_goes_in(claude: Claude) -> None:
    """The input is closed when the job ends, and the desk forgets the channel."""
    desk, task = steering.SteeringDesk(), uuid4()
    with desk.listening(task, claude.channel):
        pass
    assert not claude.channel.is_open
    assert desk.tell(task, "too late") is False
    assert os.read(claude.reading, 10) == b""


def test_a_closed_input_is_not_written_to(claude: Claude) -> None:
    """After Claude's final answer, Voi closes the input and tells nothing more."""
    desk, task = steering.SteeringDesk(), uuid4()
    with desk.listening(task, claude.channel):
        claude.channel.close()
        claude.channel.close()
        assert desk.tell(task, "skip") is False
        assert claude.channel.send("raw") is False
    assert desk.changes_of(task) == []


def test_a_departed_claude_closes_the_channel(claude: Claude) -> None:
    """If Claude Code has gone, writing fails quietly and the channel closes."""
    desk, task = steering.SteeringDesk(), uuid4()
    claude.leave()
    with desk.listening(task, claude.channel):
        assert desk.tell(task, "skip") is False
        assert not claude.channel.is_open


def test_a_full_input_loses_the_change_not_voi(claude: Claude) -> None:
    """Voi never waits on Claude's input. A full pipe means "not delivered"."""
    desk, task = steering.SteeringDesk(), uuid4()
    with desk.listening(task, claude.channel):
        while claude.channel.send("x" * 4000):
            pass
        assert desk.tell(task, "skip") is False


def test_half_a_message_stops_all_further_ones(
    claude: Claude, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A write cut short would spoil the next message, so nothing more is sent."""
    desk, task = steering.SteeringDesk(), uuid4()
    with desk.listening(task, claude.channel):
        monkeypatch.setattr(os, "write", lambda _number, data: len(data) // 2)
        assert desk.tell(task, "skip") is False
        monkeypatch.undo()
        assert not claude.channel.is_open


def test_a_second_listener_takes_over() -> None:
    """A new run of the same task listens instead; the old one ending changes
    nothing."""
    desk, task = steering.SteeringDesk(), uuid4()
    first, second = Claude(), Claude()
    try:
        with desk.listening(task, first.channel):
            with desk.listening(task, second.channel):
                desk.tell(task, "to the second")
            assert desk.tell(task, "to nobody") is False
        assert [m["message"] for m in second.messages()] == [
            {"role": "user", "content": "The user adds, by voice: to the second"}
        ]
        assert first.messages() == []
    finally:
        for one in (first, second):
            os.close(one.reading)


def test_changes_of_several_runs_are_kept_together() -> None:
    """A job that ran twice shows the changes of both, oldest first."""
    desk, task = steering.SteeringDesk(), uuid4()
    for words in ("first run", "second run"):
        one = Claude()
        with desk.listening(task, one.channel):
            desk.tell(task, words)
        os.close(one.reading)
    assert [c.words for c in desk.changes_of(task)] == ["first run", "second run"]


def test_only_so_many_jobs_are_remembered(monkeypatch: pytest.MonkeyPatch) -> None:
    """Old jobs' changes fall off."""
    monkeypatch.setattr(steering, "_MOST_JOBS", 2)
    desk = steering.SteeringDesk()
    tasks = [uuid4() for _ in range(3)]
    for task in tasks:
        one = Claude()
        with desk.listening(task, one.channel):
            desk.tell(task, "hello")
        os.close(one.reading)
    assert desk.changes_of(tasks[0]) == []
    assert [c.words for c in desk.changes_of(tasks[2])] == ["hello"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("stop", "delivered"), [("off", True), ("on", False), ("?", False)]
)
async def test_nothing_is_steered_during_an_emergency_stop(
    claude: Claude, stop: str, delivered: bool
) -> None:
    """With STOP on, or when that cannot be asked, no change goes in."""

    async def stopped() -> bool:
        """Answer as the permission engine would, or fall over."""
        if stop == "?":
            raise RuntimeError("database locked")
        return stop == "on"

    desk, task = steering.SteeringDesk(stopped), uuid4()
    with desk.listening(task, claude.channel):
        assert await desk.steer(task, "skip") is delivered
    assert len(claude.messages()) == int(delivered)


@pytest.mark.asyncio
async def test_without_a_stop_to_ask_steering_works(claude: Claude) -> None:
    """A desk made without a STOP check delivers as ``tell`` does."""
    desk, task = steering.SteeringDesk(), uuid4()
    with desk.listening(task, claude.channel):
        assert await desk.steer(task, "skip")
