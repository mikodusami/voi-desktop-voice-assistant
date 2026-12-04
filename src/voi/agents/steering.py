"""Changes you make to a job while Claude works on it, delivered without starting over.

Claude Code is started with its input left open (``--input-format stream-json``). The
job goes in as the first message. When you say "skip that one" or "only the last two
years", Voi writes your words in as one more message, and Claude Code shows them to the
model at its next step: "The user sent a new message while you were working" (F9,
D-101). When Claude gives its final answer, Voi closes the input, and Claude Code ends
as before.

A change can steer the job, never widen it. What Claude may reach is fixed when the job
starts: the job's sites at the gate, its folder in the room, its grant at the permission
engine. A message cannot open any of them. Only Voi writes into this input; nothing from
a page or a file goes there.

Claude Code repeats each message on its output at the moment it takes it in
(``--replay-user-messages``), just before the request to the model that carries it. A
change that comes when Claude has already given its final answer is never taken in. Voi
counts the repeats, so it knows which changes were used and says so, instead of
pretending.

Requirements: R04 (follow-ups), R09, R13; ADR-49.
"""

import contextlib
import json
import os
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Iterator
from dataclasses import dataclass
from typing import Final
from uuid import UUID

__all__ = ["MOST_CHANGES", "MOST_WORDS", "Change", "Channel", "SteeringDesk"]

MOST_WORDS: Final[int] = 500
"""Characters in one change. A change is a sentence or two, not a new job."""
MOST_CHANGES: Final[int] = 20
"""Changes to one job. After that, a new job is clearer."""
_MOST_JOBS: Final[int] = 50
"""Jobs whose changes are remembered for ``check_task``."""


@dataclass
class Change:
    """One change and what became of it.

    - ``words``: what you said, as given to Claude.
    - ``number``: its place among the messages written to Claude, the job being 1.
    - ``used``: ``None`` while the job runs, then whether Claude took it in.
    """

    words: str
    number: int
    used: bool | None = None


class Channel:
    """The open input of one running Claude Code, written to only by Voi."""

    def __init__(self, descriptor: int, heard: Callable[[], int]) -> None:
        """Take over the writing end of the input, and a way to count what Claude Code
        has taken in.

        The writing end is made non-blocking: a full input loses a change rather than
        stopping Voi.
        """
        os.set_blocking(descriptor, False)
        self._descriptor: int | None = descriptor
        self._heard = heard
        self._sent = 0
        self.changes: list[Change] = []

    @property
    def is_open(self) -> bool:
        """Whether Claude can still be told something."""
        return self._descriptor is not None

    def send(self, words: str) -> bool:
        """Write one message from the user. Return whether it went in."""
        if self._descriptor is None:
            return False
        line = json.dumps(
            {"type": "user", "message": {"role": "user", "content": words}}
        )
        data = line.encode() + b"\n"
        try:
            # A pipe takes a write of up to 512 bytes whole or not at all, and far more
            # in practice; a change is at most a few kilobytes and the pipe holds 64.
            written = os.write(self._descriptor, data)
        except OSError:
            # Claude Code is gone, or its input is full.
            self.close()
            return False
        if written != len(data):
            # Half a message would spoil the rest. Nothing more is sent.
            self.close()
            return False
        self._sent += 1
        return True

    def tell(self, words: str) -> bool:
        """Pass on one change from you. Return whether it went in."""
        if len(self.changes) >= MOST_CHANGES:
            return False
        if not self.send(f"The user adds, by voice: {words}"):
            return False
        self.changes.append(Change(words, self._sent))
        return True

    def close(self) -> None:
        """Close the input. Claude Code ends once it has answered. Closing twice is
        fine."""
        if self._descriptor is not None:
            with contextlib.suppress(OSError):
                os.close(self._descriptor)
            self._descriptor = None

    def settle(self) -> None:
        """The run is over: decide which changes Claude saw, and close."""
        self.close()
        taken = self._heard()
        for change in self.changes:
            if change.used is None:
                change.used = taken >= change.number


async def _never() -> bool:
    """No emergency stop to ask: never stopped."""
    return False


class SteeringDesk:
    """Where running jobs listen, by task. Use it from the event loop's thread."""

    def __init__(self, stopped: Callable[[], Awaitable[bool]] = _never) -> None:
        """Nobody listens yet. ``stopped`` says whether the emergency stop is on."""
        self._stopped = stopped
        self._open: dict[UUID, Channel] = {}
        self._past: OrderedDict[UUID, list[Change]] = OrderedDict()

    @contextlib.contextmanager
    def listening(self, task_id: UUID, channel: Channel) -> Iterator[Channel]:
        """Let changes for this task reach this channel while the block runs.

        Afterwards the channel is settled and closed, and its changes are kept for
        ``changes_of``. A second listener for the same task replaces the first.
        """
        self._open[task_id] = channel
        try:
            yield channel
        finally:
            if self._open.get(task_id) is channel:
                del self._open[task_id]
            channel.settle()
            kept = self._past.setdefault(task_id, [])
            kept.extend(channel.changes)
            self._past.move_to_end(task_id)
            while len(self._past) > _MOST_JOBS:
                self._past.popitem(last=False)

    async def steer(self, task_id: UUID, words: str) -> bool:
        """Like ``tell``, but never while the emergency stop is on, or if unsure."""
        try:
            if await self._stopped():
                return False
        except Exception:
            return False
        return self.tell(task_id, words)

    def tell(self, task_id: UUID, words: str) -> bool:
        """Give a change to the job if it is listening. Return whether it went in.

        Raises ``ValueError`` for words that are empty, too long or not plain text.
        """
        words = " ".join(words.split())
        if not words or len(words) > MOST_WORDS:
            raise ValueError(f"a change has 1 to {MOST_WORDS} characters")
        if not words.isprintable():
            raise ValueError("a change must be plain text")
        channel = self._open.get(task_id)
        return channel is not None and channel.is_open and channel.tell(words)

    def changes_of(self, task_id: UUID) -> list[Change]:
        """Every change given to a job, oldest first: past runs', then the running
        one's."""
        past = list(self._past.get(task_id, ()))
        channel = self._open.get(task_id)
        return past + (list(channel.changes) if channel is not None else [])
