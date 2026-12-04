"""The permission engine: default deny, checked just before every operation.

Every decision is made and audited inside one database transaction, against the
current task, grant, latch and confirmation. If the check itself cannot be
completed, the operation is denied (R12.4).

The engine decides. Tools and the process supervisor enforce. An external
program that is already running is contained by neither; see
``docs/SECURITY.md``.

:requirements: R12, R13, R14; properties P05, P06 and P12.
"""

import json
import logging
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import PurePosixPath
from typing import Final
from uuid import UUID, uuid4

from voi.core.models import Task, TaskStatus
from voi.memory.state_store import RecordNotFoundError, StateStore, Transaction
from voi.security.models import (
    Allowance,
    Approval,
    Authorization,
    Channel,
    Confirmation,
    Decision,
    ExecutionContext,
    Grant,
    GrantTemplate,
    Operation,
    RiskLevel,
)

__all__ = ["CONFIRMATION_SECONDS", "PermissionDeniedError", "PermissionEngine"]

_log = logging.getLogger(__name__)

CONFIRMATION_SECONDS: Final[int] = 60
"""How long a confirmation can be answered and used."""


class PermissionDeniedError(Exception):
    """A protected operation was not authorised.

    :ivar authorization: The decision, which may ask for confirmation.
    """

    def __init__(self, authorization: Authorization) -> None:
        """Store the decision that refused the operation."""
        super().__init__(authorization.reason)
        self.authorization = authorization


def _utc_now() -> datetime:
    """Return the current UTC time."""
    return datetime.now(UTC)


def _within(paths: Sequence[str], roots: Sequence[str]) -> bool:
    """Return whether every path is one of ``roots`` or below one.

    A path with ``..`` in it, or a relative one, is never inside anything: the text
    ``/ok/../secret`` starts with ``/ok`` and leads elsewhere.

    This compares normalised text. Tools must open the path without following
    symbolic links (:mod:`voi.security.files`), or the comparison means nothing.

    :param paths: Absolute paths.
    :param roots: Absolute directories or files.
    :returns: ``True`` if all are covered.
    """
    return all(
        _is_plain(path)
        and any(
            _is_plain(root) and PurePosixPath(path).is_relative_to(root)
            for root in roots
        )
        for path in paths
    )


def _is_plain(path: str) -> bool:
    """Return whether a path is absolute and goes nowhere but down."""
    return path.startswith("/") and ".." not in path.split("/")


class PermissionEngine:
    """Issues grants and answers every request to do something protected."""

    def __init__(
        self,
        store: StateStore,
        template: GrantTemplate | None = None,
        *,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        """Create an engine.

        :param store: The open state store.
        :param template: What new tasks may do; nothing by default.
        :param clock: Returns the current aware time; replaced in tests.
        """
        self._store = store
        self._template = template or GrantTemplate()
        self._clock = clock
        self._tripped = False

    # ------------------------------------------------------------------
    # Grants
    # ------------------------------------------------------------------

    def new_grant(
        self,
        task_id: UUID,
        folder: str | None = None,
        allowance: Allowance | None = None,
        sites: Sequence[str] = (),
    ) -> Grant:
        """Build the grant for a new task from the configured template.

        ``folder`` makes it smaller: the task may read that folder and nothing else. It
        must already lie in what the template allows, so a grant can shrink here but
        never grow. Raises ``ValueError`` if it does not.

        ``allowance`` cuts it down further, to what this kind of job needs. With one and
        without a folder, the task may read nothing.

        ``sites`` are the public sites of a browser job. They go into the grant one by
        one, and only if both the template and the allowance know about browsing.
        """
        now = self._clock()
        authority = dict(self._template)
        if sites and not (
            self._template.any_site and allowance is not None and allowance.any_site
        ):
            raise ValueError("this kind of job may not open websites")
        if folder is not None:
            if not _within((folder,), self._template.readable_paths):
                raise ValueError("the folder is outside the allowed places")
            authority["readable_paths"] = (folder,)
        if allowance is not None:
            if not (
                set(allowance.tools) <= set(self._template.allowed_tools)
                and set(allowance.domains) <= set(self._template.allowed_domains)
                and allowance.risk <= self._template.maximum_risk
            ):
                raise ValueError("this kind of job is not allowed")
            authority |= {
                "allowed_tools": allowance.tools,
                "allowed_domains": (*allowance.domains, *sites),
                "any_site": False,
                "maximum_risk": allowance.risk,
                "writable_paths": (),
                "readable_paths": () if folder is None else (folder,),
            }
        return Grant(
            **authority,
            id=uuid4(),
            task_id=task_id,
            created_at=now,
            expires_at=now + timedelta(seconds=self._template.lifetime_seconds),
        )

    async def add_grant(self, tx: Transaction, grant: Grant) -> None:
        """Store a grant in the transaction that creates its task.

        :param tx: The transaction, after the task has been added.
        :param grant: The grant.
        """
        await tx.connection.execute(
            "INSERT INTO permission_grants (id, task_id, record_json) VALUES (?, ?, ?)",
            (str(grant.id), str(grant.task_id), grant.model_dump_json()),
        )
        await self._audit(
            tx, "grant.issued", Decision.ALLOW, "task created", grant.task_id
        )

    async def revoke_grant(self, tx: Transaction, task: Task) -> None:
        """Withdraw a task's authority and its open confirmations.

        The caller must also stop the task's execution.

        :param tx: An open transaction.
        :param task: The stored task.
        """
        grant = await self._grant_of(tx, task)
        if grant is not None and grant.revoked_at is None:
            await tx.connection.execute(
                "UPDATE permission_grants SET record_json = ? WHERE id = ?",
                (
                    grant.evolve(revoked_at=self._clock()).model_dump_json(),
                    str(grant.id),
                ),
            )
        await tx.connection.execute(
            "UPDATE confirmations SET open = 0 WHERE open = 1 AND task_id = ?",
            (str(task.id),),
        )
        await self._audit(tx, "grant.revoked", Decision.DENY, "revoked", task.id)

    async def grant_seconds_left(self, tx: Transaction, task: Task) -> float:
        """Return how long a task's grant can still be used.

        :param tx: An open transaction.
        :param task: The stored task.
        :returns: 0 if the grant is missing, foreign, expired or revoked.
        """
        grant = await self._grant_of(tx, task)
        if grant is None or self._grant_problem(grant, task) is not None:
            return 0.0
        return (grant.expires_at - self._clock()).total_seconds()

    # ------------------------------------------------------------------
    # Decisions
    # ------------------------------------------------------------------

    async def authorize(
        self, context: ExecutionContext, operation: Operation
    ) -> Authorization:
        """Decide whether an execution may perform one operation now.

        ``ALLOW`` covers this operation once, immediately. An approval found
        for it is consumed in the same transaction.

        :param context: The execution asking, as assigned by Voi.
        :param operation: The exact operation.
        :returns: The decision. Any internal failure is a denial.
        """
        try:
            async with self._store.transaction("security", uuid4()) as tx:
                answer = await self._decide(tx, context, operation)
                await self._audit(
                    tx,
                    "operation",
                    answer.decision,
                    answer.reason,
                    context.task_id,
                    operation.tool,
                    operation.digest(context),
                )
            return answer
        except Exception as error:
            _log.error("authorisation failed: %s", type(error).__name__)
            return Authorization(
                decision=Decision.DENY, reason="security enforcement is unavailable"
            )

    async def may_look(
        self, tool: str, paths: Sequence[str], places: Sequence[str]
    ) -> bool:
        """Decide whether a conversation may look at something itself, without a task.

        Only for reading, only inside the places the user allowed, and never during an
        emergency stop. The decision is recorded, the paths are not. Any internal
        trouble means no, and so does asking about no path at all.
        """
        return await self._may("look", tool, paths, places)

    async def may_glance(self, tool: str) -> bool:
        """Decide about looking at something that has no path, such as the screen.

        The emergency stop blocks it, and the decision is recorded.
        """
        return await self._may("look", tool, None, ())

    async def may_act(self, tool: str) -> bool:
        """Decide about one action outside any job, right after the user clicked yes.

        Adding one calendar event is such an action. The click is the user's decision;
        this checks only that the emergency stop is off, and records the decision.
        """
        return await self._may("act", tool, None, ())

    async def may_arrange(
        self, folder: str, places: Sequence[str], *, on: bool
    ) -> bool:
        """Decide whether the user's button may set or end a standing approval.

        Setting one follows the rules for changing the folder. Ending one only takes
        power away, so it always works, and is recorded if possible.
        """
        if on:
            return await self._may("arrange", "changes.always", (folder,), places)
        try:
            async with self._store.transaction("security", uuid4()) as tx:
                await self._audit(
                    tx, "arrange", Decision.ALLOW, "withdrawn", tool="changes.ask"
                )
        except Exception as error:
            _log.error("not recorded: %s", type(error).__name__)
        return True

    async def may_change(
        self, folder: str, places: Sequence[str], by: Approval
    ) -> bool:
        """Decide whether approved changes may be written to a project, or undone.

        The caller has the user's yes for the exact changes; ``by`` says where it came
        from. The folder must be inside the user's places, and the emergency stop must
        be off. Any internal trouble means no.
        """
        return await self._may("change", f"changes.{by}", (folder,), places)

    async def _may(
        self, kind: str, tool: str, paths: Sequence[str] | None, places: Sequence[str]
    ) -> bool:
        """Check the latch and the places, and record the decision without the paths.

        ``None`` means that there is no path to check. An empty list is a mistake, and
        mistakes are refused.
        """
        try:
            async with self._store.transaction("security", uuid4()) as tx:
                allowed = False
                if self._tripped or await self._latched(tx):
                    reason = "emergency stop is active"
                elif paths is not None and not (paths and _within(paths, places)):
                    reason = "a path is outside the allowed places"
                elif paths is None:
                    reason = "nothing with a path"
                    allowed = True
                else:
                    reason = "within the allowed places"
                    allowed = True
                decision = Decision.ALLOW if allowed else Decision.DENY
                await self._audit(tx, kind, decision, reason, tool=tool)
            return allowed
        except Exception as error:
            _log.error("authorisation failed: %s", type(error).__name__)
            return False

    async def require(self, context: ExecutionContext, operation: Operation) -> None:
        """Return only if an operation is authorised.

        :param context: The execution asking.
        :param operation: The exact operation.
        :raises PermissionDeniedError: If it is denied or needs confirmation.
        """
        answer = await self.authorize(context, operation)
        if answer.decision is not Decision.ALLOW:
            raise PermissionDeniedError(answer)

    async def _decide(
        self, tx: Transaction, context: ExecutionContext, operation: Operation
    ) -> Authorization:
        """Apply the policy in order, from the broadest rule to the narrowest.

        :param tx: An open transaction.
        :param context: The execution asking.
        :param operation: The exact operation.
        :returns: The decision.
        """
        if (reason := await self._denial(tx, context, operation)) is not None:
            return Authorization(decision=Decision.DENY, reason=reason)
        if operation.risk < RiskLevel.CONSEQUENTIAL and not operation.sensitive:
            return Authorization(decision=Decision.ALLOW, reason="within scope")
        return await self._use_confirmation(tx, context, operation)

    async def _denial(
        self, tx: Transaction, context: ExecutionContext, operation: Operation
    ) -> str | None:
        """Return why an operation is out of scope, or ``None``.

        :param tx: An open transaction.
        :param context: The execution asking.
        :param operation: The exact operation.
        :returns: A fixed reason that contains no user content.
        """
        if self._tripped or await self._latched(tx):
            return "emergency stop is active"
        if operation.risk is RiskLevel.PRIVILEGED:
            return "privileged operations are never allowed"
        try:
            task = await tx.get_task(context.task_id)
        except RecordNotFoundError:
            return "unknown task"
        if (task.status, task.active_attempt_id, task.revision) != (
            TaskStatus.RUNNING,
            context.attempt_id,
            context.revision,
        ):
            return "the execution is no longer current"
        grant = await self._grant_of(tx, task)
        if grant is None:
            return "the task has no grant"
        if (problem := self._grant_problem(grant, task)) is not None:
            return problem
        if operation.risk > grant.maximum_risk:
            return "the risk exceeds the grant"
        if operation.tool not in grant.allowed_tools:
            return "the tool is not granted"
        # Writable paths may also be read: a change needs the old content.
        if not _within(operation.reads, grant.readable_paths + grant.writable_paths):
            return "a path is outside the readable scope"
        if not _within(operation.writes, grant.writable_paths):
            return "a path is outside the writable scope"
        if not set(operation.domains) <= set(grant.allowed_domains):
            return "a domain is not granted"
        if await self._allowed_count(tx, task.id) >= task.budget.max_tool_calls:
            return "the tool call budget is used up"
        return None

    def _grant_problem(self, grant: Grant, task: Task) -> str | None:
        """Return why a grant cannot be used by a task, or ``None``."""
        if grant.task_id != task.id:
            return "the grant belongs to another task"
        if grant.revoked_at is not None:
            return "the grant was revoked"
        if grant.expires_at <= self._clock():
            return "the grant has expired"
        return None

    # ------------------------------------------------------------------
    # Confirmations
    # ------------------------------------------------------------------

    async def _use_confirmation(
        self, tx: Transaction, context: ExecutionContext, operation: Operation
    ) -> Authorization:
        """Consume an approval for exactly this operation, or ask for one.

        :param tx: An open transaction.
        :param context: The execution asking.
        :param operation: The exact operation.
        :returns: The decision.
        """
        digest = operation.digest(context)
        now = self._clock()
        for found in await self._open_confirmations(tx, "operation_hash", digest):
            if found.approved:
                await self._save(tx, found.evolve(consumed_at=now), still_open=False)
                return Authorization(
                    decision=Decision.ALLOW,
                    reason="approved by the user",
                    confirmation_id=found.id,
                )
            return Authorization(
                decision=Decision.CONFIRM,
                reason="waiting for the user's approval",
                confirmation_id=found.id,
            )
        confirmation = Confirmation(
            id=uuid4(),
            task_id=context.task_id,
            operation_hash=digest,
            summary=operation.summary,
            risk=operation.risk,
            required_channel=(
                Channel.TERMINAL if operation.sensitive else Channel.VOICE
            ),
            created_at=now,
            expires_at=now + timedelta(seconds=CONFIRMATION_SECONDS),
        )
        await tx.connection.execute(
            "INSERT INTO confirmations (id, task_id, operation_hash, open,"
            " record_json) VALUES (?, ?, ?, 1, ?)",
            (
                str(confirmation.id),
                str(confirmation.task_id),
                digest,
                confirmation.model_dump_json(),
            ),
        )
        return Authorization(
            decision=Decision.CONFIRM,
            reason="the user must approve this operation",
            confirmation_id=confirmation.id,
        )

    async def pending_confirmations(self) -> tuple[Confirmation, ...]:
        """Return confirmations the user can still answer, oldest first."""
        async with self._store.transaction("security", uuid4()) as tx:
            return tuple(
                found
                for found in await self._open_confirmations(tx)
                if found.approved is None
            )

    async def answer(
        self, confirmation_id: UUID, *, approved: bool, channel: Channel
    ) -> bool:
        """Record the user's answer to one pending confirmation.

        Call this only for an actual user response, never because a model says
        that the user agreed. A spoken approval is refused when several
        confirmations are pending, because it would be ambiguous.

        :param confirmation_id: The confirmation shown to the user.
        :param approved: The user's answer.
        :param channel: Where the answer came from.
        :returns: Whether the answer was accepted.
        """
        async with self._store.transaction("security", uuid4()) as tx:
            pending = [
                found
                for found in await self._open_confirmations(tx)
                if found.approved is None
            ]
            chosen = next((c for c in pending if c.id == confirmation_id), None)
            if chosen is None:
                return False
            by_voice = channel is Channel.VOICE
            if (
                approved
                and by_voice
                and (chosen.required_channel is Channel.TERMINAL or len(pending) > 1)
            ):
                return False
            await self._save(
                tx,
                chosen.evolve(approved=approved, answered_at=self._clock()),
                still_open=approved,
            )
            await self._audit(
                tx,
                "confirmation",
                Decision.ALLOW if approved else Decision.DENY,
                f"answered by {channel}",
                chosen.task_id,
                operation_hash=chosen.operation_hash,
            )
            return True

    async def _open_confirmations(
        self, tx: Transaction, column: str = "open", value: str | int = 1
    ) -> list[Confirmation]:
        """Return usable confirmations, closing those that have expired.

        :param tx: An open transaction.
        :param column: A fixed column name to filter on.
        :param value: The value it must have.
        :returns: Confirmations that are neither consumed nor expired.
        """
        query = {
            "open": "SELECT record_json FROM confirmations"
            " WHERE open = 1 AND open = ? ORDER BY rowid",
            "operation_hash": "SELECT record_json FROM confirmations"
            " WHERE open = 1 AND operation_hash = ? ORDER BY rowid",
        }[column]
        async with tx.connection.execute(query, (value,)) as cursor:
            rows = [str(row[0]) async for row in cursor]
        now = self._clock()
        found = [Confirmation.model_validate_json(row) for row in rows]
        expired = [str(item.id) for item in found if item.expires_at <= now]
        if expired:
            await tx.connection.execute(
                "UPDATE confirmations SET open = 0"
                " WHERE id IN (SELECT value FROM json_each(?))",
                (json.dumps(expired),),
            )
        return [item for item in found if item.expires_at > now]

    async def _save(
        self, tx: Transaction, confirmation: Confirmation, *, still_open: bool
    ) -> None:
        """Store a confirmation and whether it can still be answered or used."""
        await tx.connection.execute(
            "UPDATE confirmations SET open = ?, record_json = ? WHERE id = ?",
            (
                int(still_open),
                confirmation.model_dump_json(),
                str(confirmation.id),
            ),
        )

    # ------------------------------------------------------------------
    # Emergency latch
    # ------------------------------------------------------------------

    async def engage_emergency(self) -> None:
        """Deny every protected operation until a local reset.

        The latch holds in memory until it is stored, so it works even if
        storing fails. Once stored, the database decides, so that another
        process can reset it.

        :raises Exception: If the latch could not be stored. It still holds in
            this process until it restarts.
        """
        self._tripped = True
        await self._set_latch(engaged=True)
        self._tripped = False

    async def reset_emergency(self) -> None:
        """Allow operations again. Call only for an explicit local request."""
        await self._set_latch(engaged=False)
        self._tripped = False

    async def emergency_engaged(self, tx: Transaction | None = None) -> bool:
        """Return whether the latch is engaged, by this or another process.

        :param tx: An open transaction to read through, if there is one.
        :returns: ``True`` also when the latch cannot be read.
        """
        return await self.read_latch(tx) is not False

    async def read_latch(self, tx: Transaction | None = None) -> bool | None:
        """Return whether the latch is engaged, or ``None`` if nobody can tell.

        For deciding, "nobody can tell" counts as engaged. But it is not the same as
        somebody pressing the button, and must not press it.
        """
        if self._tripped:
            return True
        try:
            return await self._latched(tx or self._store)
        except Exception as error:
            _log.error("latch unreadable: %s", type(error).__name__)
            return None

    async def _latched(self, reader: Transaction | StateStore) -> bool:
        """Return the stored latch; a missing row counts as engaged."""
        async with reader.connection.execute(
            "SELECT engaged FROM emergency_latch WHERE id = 1"
        ) as cursor:
            row = await cursor.fetchone()
        return row is None or row[0] != 0

    async def _set_latch(self, *, engaged: bool) -> None:
        """Store the latch and audit the change."""
        async with self._store.transaction("security", uuid4()) as tx:
            await tx.connection.execute(
                "INSERT OR REPLACE INTO emergency_latch (id, engaged, changed_at)"
                " VALUES (1, ?, ?)",
                (int(engaged), self._clock().isoformat()),
            )
            if engaged:
                # Tear up every approval, answered or not. A "yes" from before the
                # panic is not a "yes" for after it.
                await tx.connection.execute(
                    "UPDATE confirmations SET open = 0 WHERE open = 1"
                )
            await self._audit(
                tx,
                "emergency.engaged" if engaged else "emergency.reset",
                Decision.DENY if engaged else Decision.ALLOW,
                "local request",
            )

    # ------------------------------------------------------------------
    # Audit
    # ------------------------------------------------------------------

    async def _audit(
        self,
        tx: Transaction,
        action: str,
        decision: Decision,
        reason: str,
        task_id: UUID | None = None,
        tool: str | None = None,
        operation_hash: str | None = None,
    ) -> None:
        """Record a decision. Paths, arguments and content are never stored."""
        await tx.connection.execute(
            "INSERT INTO audit_log (occurred_at, action, decision, reason, task_id,"
            " tool, operation_hash) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                self._clock().isoformat(),
                action,
                decision.value,
                reason,
                str(task_id) if task_id else None,
                tool,
                operation_hash,
            ),
        )

    async def _allowed_count(self, tx: Transaction, task_id: UUID) -> int:
        """Return how many operations a task has been allowed so far."""
        async with tx.connection.execute(
            "SELECT count(*) FROM audit_log"
            " WHERE task_id = ? AND decision = 'allow' AND action = 'operation'",
            (str(task_id),),
        ) as cursor:
            row = await cursor.fetchone()
        return int(row[0]) if row else 0

    async def _grant_of(self, tx: Transaction, task: Task) -> Grant | None:
        """Return the grant a task is linked to, if it exists."""
        async with tx.connection.execute(
            "SELECT record_json FROM permission_grants WHERE id = ?",
            (str(task.permission_grant_id),),
        ) as cursor:
            row = await cursor.fetchone()
        return Grant.model_validate_json(row[0]) if row else None
