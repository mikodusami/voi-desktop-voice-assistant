"""Adversarial tests for :mod:`voi.security.engine`.

:requirements: R12, R13, R14; properties P05, P06 and P12.
"""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError
from store_builders import CORRELATION, NOW, make_attempt, make_task

from voi.core.models import ExecutionBudget, Task, TaskStatus
from voi.core.transitions import IllegalTransitionError
from voi.memory.state_store import StateStore, Transaction
from voi.security.engine import PermissionDeniedError, PermissionEngine
from voi.security.models import (
    Approval,
    Channel,
    Decision,
    ExecutionContext,
    GrantTemplate,
    Operation,
    RiskLevel,
)

TEMPLATE = GrantTemplate(
    allowed_tools=("read", "write", "deploy"),
    readable_paths=("/project", "/docs"),
    writable_paths=("/project/out",),
    allowed_domains=("example.com",),
    maximum_risk=RiskLevel.CONSEQUENTIAL,
    lifetime_seconds=600,
)


class World:
    """An engine with an adjustable clock and one running task."""

    def __init__(self, store: StateStore) -> None:
        """Create the engine; call :meth:`begin` for the task."""
        self.store = store
        self.now: datetime = NOW
        self.engine = PermissionEngine(store, TEMPLATE, clock=lambda: self.now)
        self.task: Task
        self.context: ExecutionContext

    async def begin(self, **fields: Any) -> tuple[Task, ExecutionContext]:
        """Store and start a task with its own grant."""
        grant = self.engine.new_grant(uuid4())
        task = make_task(id=grant.task_id, permission_grant_id=grant.id, **fields)
        attempt = make_attempt(task)
        async with self.store.transaction("test", CORRELATION) as tx:
            await tx.add_task(task)
            await self.engine.add_grant(tx, grant)
            task = await tx.start_attempt(task, attempt)
        context = ExecutionContext(
            task_id=task.id, attempt_id=attempt.id, revision=task.revision
        )
        return task, context

    async def ask(self, **changes: Any) -> Decision:
        """Ask for a read of ``/project/a`` with ``changes`` applied."""
        return (
            await self.engine.authorize(self.context, make_operation(**changes))
        ).decision

    async def audit(self) -> list[tuple[Any, ...]]:
        """Return every audit row."""
        async with self.store.connection.execute("SELECT * FROM audit_log") as rows:
            return [tuple(row) async for row in rows]


def make_operation(**changes: Any) -> Operation:
    """Return an in-scope read with ``changes`` applied."""
    data: dict[str, Any] = {
        "tool": "read",
        "risk": RiskLevel.READ_ONLY,
        "summary": "read a file",
        "reads": ("/project/a",),
    }
    return Operation(**(data | changes))


DEPLOY = {"tool": "deploy", "risk": RiskLevel.CONSEQUENTIAL, "reads": ()}


@pytest_asyncio.fixture
async def world(store: StateStore) -> World:
    """Return a world whose task is running."""
    made = World(store)
    made.task, made.context = await made.begin()
    return made


# ---------------------------------------------------------------------------
# Scope (R12.1, SEC-INV-01, SEC-INV-05)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"reads": ("/project",)},
        {"reads": ("/project/out/x",)},
        {"tool": "write", "risk": RiskLevel.REVERSIBLE, "writes": ("/project/out/x",)},
        {"domains": ("example.com",)},
    ],
)
async def test_in_scope_is_allowed(world: World, changes: dict[str, Any]) -> None:
    """Exactly what the grant lists is allowed."""
    assert await world.ask(**changes) is Decision.ALLOW


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "changes",
    [
        {"tool": "shell"},
        {"tool": "READ"},
        {"reads": ("/etc/passwd",)},
        {"reads": ("/projectile/a",)},
        {"reads": ("/",)},
        {"reads": ("/project/a", "/secret")},
        {"writes": ("/project/a",)},
        {"writes": ("/docs/a",)},
        {"writes": ("/project/outside",)},
        {"domains": ("evil.com",)},
        {"domains": ("sub.example.com",)},
        {"risk": RiskLevel.PRIVILEGED},
    ],
)
async def test_out_of_scope_is_denied(world: World, changes: dict[str, Any]) -> None:
    """Anything else is denied, including look-alike paths and subdomains."""
    assert await world.ask(**changes) is Decision.DENY


@pytest.mark.parametrize(
    "path",
    [
        "a",
        "",
        "/project/../etc",
        "//project",
        "/project/",
        "/project/./a",
        "/a//b",
        "/a\0",
    ],
    ids=repr,
)
def test_unnormalised_path_cannot_be_described(path: str) -> None:
    """A path that could be read two ways is rejected before any decision."""
    with pytest.raises(ValidationError):
        make_operation(reads=(path,))


@given(
    parts=st.lists(st.sampled_from(["..", ".", "a", "project", "out"]), max_size=6),
)
def test_no_spelling_escapes_the_writable_scope(parts: list[str]) -> None:
    """Every path that can be described either has no ``..`` or is rejected."""
    path = "/" + "/".join(parts)
    try:
        operation = make_operation(writes=(path,))
    except ValidationError:
        return
    assert ".." not in operation.writes[0].split("/")


@pytest.mark.asyncio
async def test_default_template_allows_nothing(store: StateStore) -> None:
    """Without configuration, every tool is denied."""
    world = World(store)
    world.engine = PermissionEngine(store, clock=lambda: NOW)
    world.task, world.context = await world.begin()

    assert await world.ask(reads=()) is Decision.DENY


@pytest.mark.asyncio
async def test_risk_above_the_grant_is_denied(store: StateStore) -> None:
    """A read-only grant does not allow a write to a path it lists."""
    world = World(store)
    template = TEMPLATE.evolve(maximum_risk=RiskLevel.READ_ONLY)
    world.engine = PermissionEngine(store, template, clock=lambda: NOW)
    world.task, world.context = await world.begin()

    assert await world.ask() is Decision.ALLOW
    write = {"tool": "write", "risk": RiskLevel.REVERSIBLE, "reads": ()}
    assert await world.ask(**write) is Decision.DENY


@pytest.mark.asyncio
async def test_privileged_operation_has_its_own_rule(world: World) -> None:
    """It is refused as such, not merely because of one grant's ceiling."""
    answer = await world.engine.authorize(
        world.context, make_operation(risk=RiskLevel.PRIVILEGED)
    )
    assert answer.reason == "privileged operations are never allowed"


def test_privileged_grant_cannot_be_built() -> None:
    """No configuration can hand out privileged authority."""
    with pytest.raises(ValidationError, match="privileged"):
        GrantTemplate(maximum_risk=RiskLevel.PRIVILEGED)


# ---------------------------------------------------------------------------
# Identity, expiry, revocation and budget (R12.1, R12.3, P05)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_only_the_current_execution_is_authorised(world: World) -> None:
    """Another attempt, revision, task or a finished task gets nothing."""
    current = world.context
    for change in ({"attempt_id": uuid4()}, {"revision": 2}, {"task_id": uuid4()}):
        world.context = current.evolve(**change)
        assert await world.ask() is Decision.DENY
    world.context = current
    async with world.store.transaction("test", CORRELATION) as tx:
        await tx.update_task(world.task, status=TaskStatus.CANCELLING)
    assert await world.ask() is Decision.DENY


@pytest.mark.asyncio
async def test_grant_expires(world: World) -> None:
    """The grant works until its last second and not at its end."""
    world.now = NOW + timedelta(seconds=599)
    assert await world.ask() is Decision.ALLOW
    world.now = NOW + timedelta(seconds=600)
    assert await world.ask() is Decision.DENY


@pytest.mark.asyncio
async def test_revoked_grant_and_its_approvals_are_useless(world: World) -> None:
    """Revocation also kills an approval that was already given."""
    asked = await world.engine.authorize(world.context, make_operation(**DEPLOY))
    assert asked.confirmation_id is not None
    await world.engine.answer(
        asked.confirmation_id, approved=True, channel=Channel.TERMINAL
    )
    await _ask_deploy(world, arguments=("still unanswered",))
    assert len(await world.engine.pending_confirmations()) == 1
    async with world.store.transaction("test", CORRELATION) as tx:
        await world.engine.revoke_grant(tx, world.task)

    assert await world.ask() is Decision.DENY
    assert await world.ask(**DEPLOY) is Decision.DENY
    assert await world.engine.pending_confirmations() == ()


async def _point_at(tx: Transaction, task: Task, grant_id: UUID | None) -> None:
    """Change a task's grant behind the store's back. The front door refuses that."""
    with pytest.raises(IllegalTransitionError):
        await tx.update_task(task, permission_grant_id=grant_id)
    changed = task.evolve(permission_grant_id=grant_id)
    await tx.connection.execute(
        "UPDATE tasks SET record_json = ? WHERE id = ?",
        (changed.model_dump_json(), str(task.id)),
    )


@pytest.mark.asyncio
async def test_task_cannot_use_another_tasks_grant(world: World) -> None:
    """Pointing a task at a foreign grant gives it nothing."""
    other, _ = await world.begin()
    async with world.store.transaction("test", CORRELATION) as tx:
        await _point_at(tx, world.task, other.permission_grant_id)

    assert await world.ask() is Decision.DENY


@pytest.mark.asyncio
@pytest.mark.parametrize("grant_id", [None, UUID(int=5)])
async def test_missing_grant_is_denied(world: World, grant_id: UUID | None) -> None:
    """No grant, or one that does not exist, means no authority."""
    async with world.store.transaction("test", CORRELATION) as tx:
        await _point_at(tx, world.task, grant_id)

    assert await world.ask() is Decision.DENY


@pytest.mark.asyncio
async def test_tool_call_budget(world: World) -> None:
    """Allowed calls count, denied ones do not, and concurrency cannot cheat."""
    budget = ExecutionBudget(max_tool_calls=3)
    world.task, world.context = await world.begin(budget=budget)
    assert await world.ask(tool="shell") is Decision.DENY

    answers = await asyncio.gather(*(world.ask() for _ in range(10)))

    assert answers.count(Decision.ALLOW) == 3


# ---------------------------------------------------------------------------
# Confirmations (R12.2, SEC-INV-04)
# ---------------------------------------------------------------------------


async def _ask_deploy(world: World, **changes: Any) -> UUID:
    """Ask for a consequential operation and return the confirmation ID."""
    answer = await world.engine.authorize(
        world.context, make_operation(**(DEPLOY | changes))
    )
    assert answer.decision is Decision.CONFIRM
    assert answer.confirmation_id is not None
    return answer.confirmation_id


@pytest.mark.asyncio
async def test_approval_works_once_even_concurrently(world: World) -> None:
    """One approval allows one use, whoever asks first."""
    first = await _ask_deploy(world)
    assert await _ask_deploy(world) == first
    assert await world.engine.answer(first, approved=True, channel=Channel.VOICE)

    answers = await asyncio.gather(*(world.ask(**DEPLOY) for _ in range(5)))

    assert answers.count(Decision.ALLOW) == 1
    assert answers.count(Decision.CONFIRM) == 4


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change",
    [
        {"arguments": ("--force",)},
        {"summary": "something else"},
        {"domains": ("example.com",)},
        {"reads": ("/project/a",)},
    ],
)
async def test_approval_covers_only_the_exact_operation(
    world: World, change: dict[str, Any]
) -> None:
    """Changing anything after approval needs a new approval."""
    approved = await _ask_deploy(world)
    await world.engine.answer(approved, approved=True, channel=Channel.VOICE)

    assert await _ask_deploy(world, **change) != approved


@pytest.mark.asyncio
@pytest.mark.parametrize("answered_first", [True, False])
async def test_approval_expires(world: World, answered_first: bool) -> None:
    """After 60 seconds a confirmation can be neither answered nor used."""
    confirmation = await _ask_deploy(world)
    if answered_first:
        await world.engine.answer(confirmation, approved=True, channel=Channel.VOICE)
    world.now = NOW + timedelta(seconds=60)

    assert not await world.engine.answer(
        confirmation, approved=True, channel=Channel.TERMINAL
    )
    assert await _ask_deploy(world) != confirmation


@pytest.mark.asyncio
async def test_declined_and_unknown_confirmations(world: World) -> None:
    """A refusal is final, and an answer needs a real pending request."""
    declined = await _ask_deploy(world)
    assert await world.engine.answer(declined, approved=False, channel=Channel.VOICE)
    for confirmation in (declined, uuid4()):
        assert not await world.engine.answer(
            confirmation, approved=True, channel=Channel.TERMINAL
        )
    assert await world.ask(**DEPLOY) is Decision.CONFIRM


@pytest.mark.asyncio
async def test_sensitive_operation_needs_the_terminal(world: World) -> None:
    """Speech cannot approve it, whatever its risk level; the terminal can."""
    sensitive = {"sensitive": True}
    answer = await world.engine.authorize(world.context, make_operation(**sensitive))
    assert answer.confirmation_id is not None

    assert not await world.engine.answer(
        answer.confirmation_id, approved=True, channel=Channel.VOICE
    )
    assert await world.ask(**sensitive) is Decision.CONFIRM
    assert await world.engine.answer(
        answer.confirmation_id, approved=True, channel=Channel.TERMINAL
    )
    assert await world.ask(**sensitive) is Decision.ALLOW


@pytest.mark.asyncio
async def test_ambiguous_spoken_approval_is_refused(world: World) -> None:
    """A spoken "yes" with two requests pending approves neither."""
    first = await _ask_deploy(world)
    second = await _ask_deploy(world, arguments=("other",))
    assert len(await world.engine.pending_confirmations()) == 2

    assert not await world.engine.answer(first, approved=True, channel=Channel.VOICE)
    assert await world.engine.answer(second, approved=False, channel=Channel.VOICE)
    assert await world.engine.answer(first, approved=True, channel=Channel.VOICE)


# ---------------------------------------------------------------------------
# Failing closed, latch and audit (R12.4, R13.4, R14.2)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_internal_failure_is_a_denial(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If the check or its audit record cannot be completed, nothing is allowed."""

    async def broken(*_args: object, **_kwargs: object) -> None:
        """Fail as a full disk would."""
        raise OSError("disk")

    monkeypatch.setattr(world.engine, "_audit", broken)
    assert await world.ask() is Decision.DENY


@pytest.mark.asyncio
async def test_failed_audit_does_not_consume_the_approval(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Denying and consuming must not be split."""
    confirmation = await _ask_deploy(world)
    await world.engine.answer(confirmation, approved=True, channel=Channel.VOICE)
    with monkeypatch.context() as patch:

        async def broken(*_args: object, **_kwargs: object) -> None:
            """Fail as a full disk would."""
            raise OSError("disk")

        patch.setattr(world.engine, "_audit", broken)
        assert await world.ask(**DEPLOY) is Decision.DENY
    assert await world.ask(**DEPLOY) is Decision.ALLOW


async def _delete_latch(world: World) -> None:
    """Remove the latch row, as tampering or corruption might."""
    async with world.store.transaction("test", CORRELATION) as tx:
        await tx.connection.execute("DELETE FROM emergency_latch")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "engage", [lambda world: world.engine.engage_emergency(), _delete_latch]
)
async def test_latch_denies_until_reset(
    world: World, engage: Callable[[World], Awaitable[None]]
) -> None:
    """An engaged or missing latch denies; a reset allows again."""
    await engage(world)
    assert await world.engine.emergency_engaged()
    assert await world.ask() is Decision.DENY
    await world.engine.reset_emergency()
    assert await world.ask() is Decision.ALLOW


@pytest.mark.asyncio
@pytest.mark.parametrize("answered", [True, False])
async def test_emergency_stop_tears_up_approvals(world: World, answered: bool) -> None:
    """A "yes" from before the panic must not come back to life after the reset."""
    confirmation = await _ask_deploy(world)
    if answered:
        assert await world.engine.answer(
            confirmation, approved=True, channel=Channel.TERMINAL
        )

    await world.engine.engage_emergency()
    await world.engine.reset_emergency()

    assert await world.engine.pending_confirmations() == ()
    assert not await world.engine.answer(
        confirmation, approved=True, channel=Channel.TERMINAL
    )
    assert await _ask_deploy(world) != confirmation


@pytest.mark.asyncio
async def test_latch_holds_when_it_cannot_be_stored(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A database failure during an emergency stop must not leave work allowed."""
    with monkeypatch.context() as patch:

        def broken(*_args: object) -> None:
            """Fail as a broken database would."""
            raise OSError("disk")

        patch.setattr(world.store, "transaction", broken)
        with pytest.raises(OSError, match="disk"):
            await world.engine.engage_emergency()

    assert await world.engine.emergency_engaged()
    assert await world.ask() is Decision.DENY


@pytest.mark.asyncio
async def test_require_raises_with_the_decision(world: World) -> None:
    """The helper for tools returns only when allowed."""
    await world.engine.require(world.context, make_operation())
    with pytest.raises(PermissionDeniedError) as denied:
        await world.engine.require(world.context, make_operation(**DEPLOY))
    assert denied.value.authorization.decision is Decision.CONFIRM


@pytest.mark.asyncio
async def test_audit_records_decisions_without_content(world: World) -> None:
    """Each decision is recorded; paths, arguments and summaries are not."""
    secret = "sk-test-SECRET-1234567890"  # noqa: S105 (fake)
    await world.ask(arguments=(secret,), summary=secret, reads=(f"/project/{secret}",))
    await world.ask(tool="shell", arguments=(secret,))
    confirmation = await _ask_deploy(world, arguments=(secret,))
    await world.engine.answer(confirmation, approved=True, channel=Channel.VOICE)

    rows = await world.audit()

    assert [row[3] for row in rows] == ["allow", "allow", "deny", "confirm", "allow"]
    assert secret not in repr(rows)


@pytest.mark.asyncio
async def test_paths_that_go_up_are_never_inside(world: World) -> None:
    """``/ok/../secret`` starts with ``/ok`` and leads elsewhere."""
    may = world.engine.may_look
    assert await may("files.read", ("/ok/a",), ("/ok",))
    for paths in (("/ok/../secret",), ("ok/a",), ("",), (), ("/ok/a", "/ok/..")):
        assert not await may("files.read", paths, ("/ok",))
    assert not await may("files.read", ("/ok/a",), ())
    assert not await may("files.read", ("/ok/../secret",), ("/ok/..",))
    assert not await world.engine.may_change("/ok/..", ("/ok",), Approval.BUTTON)
    with pytest.raises(ValidationError):
        await world.ask(reads=("/project/../etc/passwd",))


@pytest.mark.asyncio
async def test_glancing_needs_no_path_but_respects_the_button(world: World) -> None:
    """The screen has no path. The emergency stop covers it all the same."""
    assert await world.engine.may_glance("screen.context")
    await world.engine.engage_emergency()
    assert not await world.engine.may_glance("screen.context")


@pytest.mark.asyncio
async def test_acting_after_a_click_still_stops_at_the_button(world: World) -> None:
    """A clicked yes for one calendar event counts only while the stop is off.

    Both decisions are recorded as actions, with the tool and without any details.
    """
    assert await world.engine.may_act("calendar.add")
    await world.engine.engage_emergency()
    assert not await world.engine.may_act("calendar.add")
    acted = [row for row in await world.audit() if row[2] == "act"]
    assert [(row[3], row[6]) for row in acted] == [
        ("allow", "calendar.add"),
        ("deny", "calendar.add"),
    ]


@pytest.mark.asyncio
async def test_acting_is_refused_when_recording_fails(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If the decision cannot be written down, the answer is no."""

    async def broken(*_args: Any, **_kwargs: Any) -> None:
        """Fail like a full disk."""
        raise OSError("disk full")

    monkeypatch.setattr(world.engine, "_audit", broken)
    assert not await world.engine.may_act("calendar.add")
