"""The order window: spoken requests become real tasks, or a polite no.

Gemini fills in a form (a function name and some details). This file checks the form and
hands it to the orchestrator, which decides. Gemini never picks the folder, the program,
the limits or the permissions. Those are not on the form.

Requirements: R04, R05.3, R06, R12.1; property P13.
"""

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, Final
from uuid import UUID, uuid4, uuid5

from pydantic import BaseModel, ConfigDict, ValidationError

from voi.core import models
from voi.memory import state_store
from voi.orchestration import orchestrator
from voi.voice import provider

__all__ = ["DECLARATIONS", "TaskTools"]

_ID: Final[dict[str, str]] = {
    "type": "string",
    "description": "The task_id exactly as list_tasks or delegate_to_claude gave it.",
}

DECLARATIONS: Final[tuple[Mapping[str, Any], ...]] = (
    {
        "name": "delegate_to_claude",
        "description": (
            "Start one background job in which Claude reads and searches a copy of the"
            " user's chosen code folder and writes a report. It cannot change files,"
            " run anything or browse the web. Call it only when the user clearly asks"
            " for the work to be done, once per separate job."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "A few words."},
                "objective": {
                    "type": "string",
                    "description": "The whole job in the user's own terms.",
                },
            },
            "required": ["title", "objective"],
        },
    },
    {
        "name": "check_task",
        "description": "Get one task's real status and, if it has ended, its result.",
        "parameters": {
            "type": "object",
            "properties": {"task_id": _ID},
            "required": ["task_id"],
        },
    },
    {
        "name": "cancel_task",
        "description": (
            "Ask one task to stop. 'cancelling' means that it has not stopped yet."
        ),
        "parameters": {
            "type": "object",
            "properties": {"task_id": _ID},
            "required": ["task_id"],
        },
    },
    {
        "name": "change_task",
        "description": (
            "Add a correction to one unfinished or failed task. A running job stops and"
            " starts again with the correction."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "task_id": _ID,
                "instruction": {"type": "string", "description": "What to change."},
            },
            "required": ["task_id", "instruction"],
        },
    },
)
"""The forms Gemini may fill in when Claude is switched on."""


class _Form(BaseModel):
    """A form with no room for extra wishes."""

    model_config = ConfigDict(extra="forbid")


class _Delegate(_Form):
    """The details of a new job."""

    title: models.Title
    objective: models.Text


class _Which(_Form):
    """Which task is meant."""

    task_id: UUID


class _Change(_Which):
    """Which task is meant, and the correction."""

    instruction: models.Text


class TaskTools:
    """Handles the forms. One per Voi process."""

    def __init__(
        self, store: state_store.StateStore, engine: orchestrator.Orchestrator
    ) -> None:
        """Remember the database, for facts, and the orchestrator, for decisions."""
        self._store = store
        self._engine = engine
        self._run = uuid4()
        self.names = frozenset(tool["name"] for tool in DECLARATIONS)

    async def handle(self, call: provider.ToolCall) -> Mapping[str, Any]:
        """Do what one form asks, or explain what is wrong with it."""
        try:
            match call.name:
                case "delegate_to_claude":
                    job = _Delegate.model_validate(call.arguments)
                    return await self._send(
                        call,
                        models.CreateTask(title=job.title, objective=job.objective),
                    )
                case "check_task":
                    which = _Which.model_validate(call.arguments)
                    return await self._check(which.task_id)
                case "cancel_task":
                    which = _Which.model_validate(call.arguments)
                    return await self._send(
                        call, models.CancelTask(task_id=which.task_id)
                    )
                case "change_task":
                    change = _Change.model_validate(call.arguments)
                    return await self._send(
                        call,
                        models.ModifyTask(
                            task_id=change.task_id, instruction=change.instruction
                        ),
                    )
                case _:
                    return {"error": "There is no such function."}
        except ValidationError:
            return {"error": "The details are missing or unusable. Nothing was done."}
        except state_store.RecordNotFoundError:
            return {"error": "There is no such task. Use list_tasks."}

    async def _send(
        self, call: provider.ToolCall, payload: models.CommandPayload
    ) -> Mapping[str, Any]:
        """Hand a command to the orchestrator and report what it decided.

        The command's ID comes from the call's ID, so a call that is delivered twice is
        still one command (P04).
        """
        result = await self._engine.handle(
            models.Command(
                id=uuid5(self._run, call.id),
                correlation_id=self._run,
                source=models.CommandSource.VOICE,
                payload=payload,
                created_at=datetime.now(UTC),
            )
        )
        answer: dict[str, Any] = {"accepted": result.accepted}
        if result.task_id is not None:
            answer["task_id"] = str(result.task_id)
        if result.status is not None:
            answer["status"] = result.status.value
        if result.reason is not None:
            answer["reason"] = result.reason
        return answer

    async def _check(self, task_id: UUID) -> Mapping[str, Any]:
        """Read one task's facts from the database. No guessing.

        Only the current revision's result is given, because an answer to the old
        question is the wrong answer.
        """
        task = await self._store.get_task(task_id)
        answer: dict[str, Any] = {"title": task.title, "status": task.status.value}
        attempts = await self._store.list_attempts(task_id)
        if not attempts or attempts[-1].task_revision != task.revision:
            return answer
        result = attempts[-1].result
        if result is None:
            return answer
        if result.success and task.status is models.TaskStatus.COMPLETED:
            answer["report_from_claude_unverified"] = result.summary
            answer["report_is_saved"] = bool(result.artifacts)
        elif not result.success:
            answer["problem"] = result.error
        return answer
