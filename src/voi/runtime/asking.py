"""Asks you about one exact step, and takes only your own click for an answer.

The permission engine decides which steps need a yes. This desk shows the step in the
app, waits a little less than a minute, and hands your answer to the engine, which binds
it to exactly that step, once. No window, no click in time, or any doubt: no.

The words come from outside programs. They are shown, cut and cleaned, and never obeyed.

Requirements: R12.2, R13.1, R18.5; property P05.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Final, Protocol
from uuid import UUID, uuid4

from voi.security import engine
from voi.security import models as security_models

__all__ = ["ApprovalDesk", "AskWindow"]

_SECONDS: Final[float] = 55.0
_LONGEST: Final[int] = 1_500
_LOOK_SECONDS: Final[float] = 1.0

_log = logging.getLogger(__name__)


class AskWindow(Protocol):
    """Whatever can show a question. In real life, the Swift app."""

    def ask_step(self, number: str, title: str, detail: str) -> bool:
        """Show a question. ``False`` means that nobody can see it."""
        ...

    def end_ask(self, number: str) -> None:
        """Take the question away."""
        ...


class ApprovalDesk:
    """One question at a time, so that a click can only mean one thing."""

    def __init__(
        self,
        permissions: Callable[[], engine.PermissionEngine],
        show: Callable[[str], None] = lambda _line: None,
        seconds: float = _SECONDS,
    ) -> None:
        """Remember who decides, where to print a line, and how long to wait."""
        self._permissions = permissions
        self._show = show
        self._seconds = seconds
        self._turn = asyncio.Lock()
        self._number: UUID | None = None
        self._answer: asyncio.Future[bool] | None = None
        self.window: AskWindow | None = None

    async def ask(
        self,
        context: security_models.ExecutionContext,
        operation: security_models.Operation,
        title: str,
        detail: str,
    ) -> bool:
        """Return whether a step may be done now, asking you if the engine wants that.

        A yes covers this step once. The engine checks it again right before it counts,
        so a stop or a cancellation in between wins.
        """
        async with self._turn:
            first = await self._permissions().authorize(context, operation)
            if first.decision is not security_models.Decision.CONFIRM:
                return first.decision is security_models.Decision.ALLOW
            if first.confirmation_id is None:
                return False
            try:
                yes = await self._wait(first.confirmation_id, title, detail)
            except asyncio.CancelledError:
                # The job ended while asking. The question must not stay open.
                await asyncio.shield(
                    self._permissions().answer(
                        first.confirmation_id,
                        approved=False,
                        channel=security_models.Channel.TERMINAL,
                    )
                )
                raise
            accepted = await self._permissions().answer(
                first.confirmation_id,
                approved=yes,
                channel=security_models.Channel.TERMINAL,
            )
            if not (yes and accepted):
                return False
            second = await self._permissions().authorize(context, operation)
            return second.decision is security_models.Decision.ALLOW

    async def ask_arrangement(
        self, title: str, detail: str, allowed: Callable[[], Awaitable[bool]]
    ) -> bool:
        """Ask about something that stays, such as a test command. Not part of a job.

        ``allowed`` asks the permission engine after the click, and has the last word.
        """
        async with self._turn:
            return await self._wait(uuid4(), title, detail) and await allowed()

    async def _wait(self, number: UUID, title: str, detail: str) -> bool:
        """Show the question and wait for your click.

        Refused before anything is shown: text that is too long to read to the end, and
        text with invisible or control characters, because then what you would read is
        not exactly what would happen. The title is Voi's own, but cleaned all the same.
        """
        title = "".join(c for c in title if c.isprintable())[:200]
        if len(detail) > _LONGEST:
            self._show(f"[{title}: refused, because it is too long to show]")
            return False
        if not all(c.isprintable() or c == "\n" for c in detail):
            self._show(f"[{title}: refused, because it has invisible characters]")
            return False
        self._number = number
        self._answer = asyncio.get_running_loop().create_future()
        try:
            if self.window is None or not self.window.ask_step(
                str(number), title, detail
            ):
                self._show(f"[{title}: refused, because the app cannot ask you]")
                return False
            self._show(f"[{title}: waiting for your click]")
            async with asyncio.timeout(self._seconds):
                while not self._answer.done():
                    await asyncio.wait({self._answer}, timeout=_LOOK_SECONDS)
                    if not getattr(self.window, "is_connected", True):
                        # The app is gone, and with it the only way to say yes.
                        self._show(f"[{title}: the app closed, so no]")
                        return False
                return self._answer.result()
        except TimeoutError:
            self._show(f"[{title}: no answer in time, so no]")
            return False
        finally:
            if self.window is not None:
                self.window.end_ask(str(number))
            self._number = self._answer = None

    def hear(self, number: str, yes: bool) -> None:
        """Take a click from the app, if it is about the question that is open."""
        if self._answer is None or self._answer.done() or number != str(self._number):
            _log.warning("a click about no open question was ignored")
            return
        self._answer.set_result(yes)
