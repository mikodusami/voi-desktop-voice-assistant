"""Asking about one exact step, and what does not count as a yes (R12.2, R18.5; P05)."""

import asyncio
from typing import Any
from uuid import uuid4

import pytest
import pytest_asyncio
from store_builders import CORRELATION, make_attempt, make_task

from voi.memory import state_store
from voi.runtime import asking
from voi.security import engine
from voi.security import models as security_models

pytestmark = pytest.mark.asyncio


class Window:
    """A window and a finger."""

    def __init__(self) -> None:
        """Be there, and click nothing."""
        self.there = True
        self.asked: list[tuple[str, str, str]] = []
        self.ended: list[str] = []
        self.click: Any = None

    def ask_step(self, number: str, title: str, detail: str) -> bool:
        """Show it, and perhaps click a moment later."""
        self.asked.append((number, title, detail))
        if self.click is not None:
            asyncio.get_running_loop().call_soon(self.click, number)
        return self.there

    def end_ask(self, number: str) -> None:
        """Take it away."""
        self.ended.append(number)


class Case:
    """A running job that wants to do something."""

    def __init__(self, store: state_store.StateStore) -> None:
        """Build the desk."""
        self.store = store
        self.permissions = engine.PermissionEngine(
            store,
            security_models.GrantTemplate(
                allowed_tools=("act",),
                allowed_domains=("club.example",),
                maximum_risk=security_models.RiskLevel.CONSEQUENTIAL,
            ),
        )
        self.shown: list[str] = []
        self.window = Window()
        self.desk = asking.ApprovalDesk(
            lambda: self.permissions, self.shown.append, seconds=0.2
        )
        self.desk.window = self.window
        self.context: security_models.ExecutionContext

    async def ask(self, words: str = "Press 'Send'", **changes: Any) -> bool:
        """Ask about a step."""
        step: dict[str, Any] = {
            "tool": "act",
            "risk": security_models.RiskLevel.CONSEQUENTIAL,
            "summary": "press",
            "domains": ("club.example",),
            "arguments": (words,),
        }
        operation = security_models.Operation(**(step | changes))
        return await self.desk.ask(self.context, operation, "A step", words)

    def answer(self, yes: bool) -> None:
        """Click on the next question."""
        self.window.click = lambda number: self.desk.hear(number, yes)


@pytest_asyncio.fixture
async def case(store: state_store.StateStore) -> Case:
    """Return a case whose job runs."""
    made = Case(store)
    grant = made.permissions.new_grant(uuid4())
    task = make_task(id=grant.task_id, permission_grant_id=grant.id)
    attempt = make_attempt(task)
    async with store.transaction("test", CORRELATION) as tx:
        await tx.add_task(task)
        await made.permissions.add_grant(tx, grant)
        await tx.start_attempt(task, attempt)
    made.context = security_models.ExecutionContext(
        task_id=task.id, attempt_id=attempt.id, revision=1
    )
    return made


async def test_a_click_counts_once_for_one_step(case: Case) -> None:
    """The next step, even the same one, is asked about again."""
    case.answer(True)
    assert await case.ask()
    assert await case.ask()
    assert len(case.window.asked) == 2
    assert case.window.ended == [number for number, *_ in case.window.asked]
    case.answer(False)
    assert not await case.ask()


async def test_what_is_no_yes(case: Case) -> None:
    """Silence, an old number, no app, a text too long to read, or no window at all."""
    assert not await case.ask()
    case.window.click = lambda _number: case.desk.hear(str(uuid4()), True)
    assert not await case.ask("b")
    case.answer(True)
    before = len(case.window.asked)
    assert not await case.ask("x" * 2000)
    assert len(case.window.asked) == before  # Not even shown for a moment.
    case.window.there = False
    assert not await case.ask("c")
    case.desk.window = None
    assert not await case.ask("d")
    case.desk.hear("anything", True)
    assert "too long" in " ".join(case.shown)


async def test_the_button_wins_over_the_click(case: Case) -> None:
    """Pressed between the question and the yes: the yes is torn up."""

    def stop_then_click(number: str) -> None:
        """Press the red button, then say yes."""

        async def both() -> None:
            """In this order."""
            await case.permissions.engage_emergency()
            case.desk.hear(number, True)

        case.window.click = None
        both_done.append(asyncio.ensure_future(both()))

    both_done: list[Any] = []
    case.window.click = stop_then_click
    assert not await case.ask()
    await asyncio.gather(*both_done)


async def test_the_engine_decides_first(case: Case) -> None:
    """Another site is refused without a question. Looking needs none."""
    case.answer(True)
    assert not await case.ask(domains=("evil.example",))
    assert await case.ask(risk=security_models.RiskLevel.READ_ONLY)
    assert case.window.asked == []


async def test_questions_queue_and_tricks_are_cleaned(case: Case) -> None:
    """Two steps at once are two questions, one after the other."""
    case.answer(True)
    tricks = ("a\x1b[2J‮b", "rm\t-rf", "a\u00a0b")
    results = await asyncio.gather(*(case.ask(t) for t in tricks), case.ask("second"))
    assert results == [False, False, False, True]
    assert [detail for *_, detail in case.window.asked] == ["second"]
    assert "invisible" in " ".join(case.shown)


async def test_a_closed_app_is_a_no(case: Case) -> None:
    """When the app goes away mid-question, the answer is no at once, not later."""
    case.desk = asking.ApprovalDesk(lambda: case.permissions, case.shown.append)
    case.desk.window = case.window
    case.window.click = lambda _number: setattr(case.window, "is_connected", False)
    async with asyncio.timeout(3):
        assert not await case.ask()
    assert "the app closed" in " ".join(case.shown)


async def test_a_cancelled_question_is_closed(case: Case) -> None:
    """A job that ends while asking leaves no open question behind."""
    shown = asyncio.Event()
    case.window.click = lambda _number: shown.set()
    asking_now = asyncio.ensure_future(case.ask())
    await shown.wait()
    asking_now.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asking_now
    async with case.store.connection.execute(
        "SELECT count(*) FROM confirmations WHERE open = 1"
    ) as rows:
        row = await rows.fetchone()
    assert row is not None
    assert row[0] == 0
