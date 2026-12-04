"""The order window: spoken requests become real tasks, or a polite no.

Gemini fills in a form (a function name and some details). This file checks the form and
hands it to the orchestrator, which decides. Gemini never picks the folder, the program,
the limits or the permissions. Those are not on the form.

Requirements: R04, R05.3, R06, R12.1; property P13.
"""

import asyncio
import contextlib
from collections.abc import Awaitable, Callable, Mapping
from datetime import UTC, datetime
from pathlib import PurePosixPath
from typing import Any, Final
from uuid import UUID, uuid4, uuid5

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from voi.agents import steering
from voi.browser import by_hand, chrome, gate
from voi.context import screen
from voi.core import models
from voi.execution import file_map
from voi.memory import ledger, state_store
from voi.memory import notices as memory_notices
from voi.orchestration import orchestrator
from voi.runtime import review
from voi.voice import provider

__all__ = ["DECLARATIONS", "TaskTools"]

_ID: Final[dict[str, str]] = {
    "type": "string",
    "description": "The task_id exactly as list_tasks or delegate_to_claude gave it.",
}

_DIFFICULTY: Final[dict[str, Any]] = {
    "type": "string",
    "enum": ["simple", "normal", "hard"],
    "description": (
        "How much thinking the job needs, whatever kind of work it is. 'normal' if you"
        " are not sure. Voi chooses a model from it."
    ),
}
_IS_LONG: Final[dict[str, str]] = {
    "type": "boolean",
    "description": "True for many steps or a lot to read, not one quick answer.",
}
_HIDDEN: Final[dict[str, str]] = {
    "type": "boolean",
    "description": (
        "True only if a wrong result would be costly and nobody would notice it."
    ),
}
_WISH: Final[dict[str, Any]] = {
    "type": "string",
    "enum": ["cheapest", "strongest"],
    "description": (
        "Only if the user asked in so many words for the cheapest or the strongest AI."
    ),
}

DECLARATIONS: Final[tuple[Mapping[str, Any], ...]] = (
    {
        "name": "delegate_to_claude",
        "description": (
            "Start one background job in which Claude reads and searches a copy of one"
            " folder, with any kind of files, and writes a report. It cannot change"
            " files, run anything or browse the web. Call it only when the user clearly"
            " asks for the work to be done, once per separate job."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "A few words."},
                "objective": {
                    "type": "string",
                    "description": "The whole job in the user's own terms.",
                },
                "folder_ticket": {
                    "type": "string",
                    "description": (
                        "The folder's ticket from find_files. Leave it out only if the"
                        " user has a usual folder and means that one."
                    ),
                },
                "difficulty": _DIFFICULTY,
                "is_long": _IS_LONG,
                "hidden_mistakes": _HIDDEN,
                "wish": _WISH,
            },
            "required": ["title", "objective"],
        },
    },
    {
        "name": "edit_files",
        "description": (
            "Start one background job in which Claude writes or changes plain text"
            " files in a COPY of one folder: code in any language, texts, notes, data."
            " Voi runs the tests if it knows how. The real folder stays as it is until"
            " the user approves the exact changes. You cannot approve them. Call it"
            " only when the user clearly asks for something to be written or changed."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "A few words."},
                "objective": {
                    "type": "string",
                    "description": "The whole job in the user's own terms.",
                },
                "folder_ticket": {
                    "type": "string",
                    "description": "The folder's ticket from find_files.",
                },
                "continue_task_id": {
                    "type": "string",
                    "description": (
                        "Only to build on the changes of an earlier edit_files job: its"
                        " task_id."
                    ),
                },
                "input_task_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "Optional task_ids of finished jobs (such as research_web or"
                        " browse_sites) whose saved reports should be placed in the"
                        " worker's room as read-only input files."
                    ),
                },
                "difficulty": _DIFFICULTY,
                "is_long": _IS_LONG,
                "hidden_mistakes": _HIDDEN,
                "wish": _WISH,
            },
            "required": ["title", "objective", "folder_ticket"],
        },
    },
    {
        "name": "show_changes",
        "description": (
            "Open the review window with the changes of one edit_files job, or the"
            " newest ones that wait, and get a summary. It applies nothing. Only the"
            " user can, with the window's buttons or by saying 'apply it' to the Mac."
        ),
        "parameters": {"type": "object", "properties": {"task_id": _ID}},
    },
    {
        "name": "run_tests",
        "description": (
            "Run one code project's own tests in the background, on a copy without"
            " network or secret files. Call it only when the user asks for it."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "folder_ticket": {
                    "type": "string",
                    "description": "The project folder's ticket from find_files.",
                }
            },
            "required": ["folder_ticket"],
        },
    },
    {
        "name": "research_web",
        "description": (
            "Research one question on the web with Google in the background and save a"
            " report with its sources. Call it only when the user asks for it."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "A few words."},
                "question": {
                    "type": "string",
                    "description": "The whole question, without private details.",
                },
            },
            "required": ["title", "question"],
        },
    },
    {
        "name": "do_work",
        "description": (
            "Start one background job of any kind that no other function fits: make or"
            " convert files, work through data, write and run programs, build things,"
            " study documents. Claude does it in a locked room, with a copy of one"
            " folder"
            " or none, the programs on this Mac, and no internet except questions to"
            " Google."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "A few words."},
                "objective": {
                    "type": "string",
                    "description": (
                        "The whole job in the user's own terms, and what they want"
                        " to get."
                    ),
                },
                "folder_ticket": {
                    "type": "string",
                    "description": (
                        "The ticket of the one folder it is about, from find_files."
                        " Leave"
                        " it out if none is needed."
                    ),
                },
                "input_task_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "Optional task_ids of finished jobs (such as research_web or"
                        " browse_sites) whose saved reports should be placed in the"
                        " worker's room as read-only input files."
                    ),
                },
                "difficulty": _DIFFICULTY,
                "is_long": _IS_LONG,
                "hidden_mistakes": _HIDDEN,
                "wish": _WISH,
            },
            "required": ["title", "objective"],
        },
    },
    {
        "name": "propose_test_command",
        "description": (
            "Propose how one project is tested, such as 'make test', if run_tests"
            " does not"
            " know. The user sees it on the screen and decides. It is remembered and"
            " only"
            " ever runs in the locked room."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "folder_ticket": {"type": "string"},
                "command": {"type": "string"},
            },
            "required": ["folder_ticket", "command"],
        },
    },
    {
        "name": "browse_sites",
        "description": (
            "Start one background job in Voi's own separate browser, on websites"
            " that the"
            " user named or that clearly follow from the request. It reads pages, also"
            " where the user signed in there by hand, and asks the user on the screen"
            " before typing or pressing anything. For a general question, use"
            " research_web instead."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "A few words."},
                "objective": {
                    "type": "string",
                    "description": "The whole job in the user's own terms.",
                },
                "sites": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Plain names such as example.com. As few as"
                    " possible.",
                },
                "difficulty": _DIFFICULTY,
                "wish": _WISH,
            },
            "required": ["title", "objective", "sites"],
        },
    },
    {
        "name": "open_browser_window",
        "description": (
            "Open Voi's separate browser on the screen for the user: to sign in to a"
            " site"
            " by hand, or to watch or take over a running browser job, which pauses."
            " Call it only when the user asks."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "site": {"type": "string", "description": "Or leave it out."}
            },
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
            "Add a correction to one unfinished or failed task. A running job that"
            " can listen gets it at once and keeps going ('delivered'); others stop"
            " and start again with it. A change can narrow or redirect a job, never"
            " add websites, folders or permissions: for those, start a new job."
            " check_task says whether a change was used."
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
"""Every form there is. ``TaskTools.declarations`` offers only what works today."""

_NEEDS: Final[Mapping[str, str]] = {
    "delegate_to_claude": "claude",
    "edit_files": "claude_edit",
    "run_tests": "tests",
    "show_changes": "claude_edit",
    "propose_test_command": "tests",
    "do_work": "worker",
    "research_web": "research",
    "browse_sites": "browser",
    "open_browser_window": "browser",
}
"""Which worker a form needs. The others need none."""


_EDITS: Final[frozenset[str]] = frozenset({"claude_edit", "worker"})
"""Workers whose results can be changes that wait for the user."""

_RESULT: Final[Mapping[str, str]] = {
    "claude": "report_from_claude_unverified",
    "claude_edit": "facts_from_voi_then_claudes_own_words",
    "tests": "verdict_from_the_exit_code_then_output",
    "research": "answer_from_the_web_unverified",
    "browser": "report_from_the_browser_unverified",
    "worker": "facts_from_voi_then_claudes_own_words",
}
"""What a result is called, so that nobody mistakes an opinion for a fact."""


class _Form(BaseModel):
    """A form with no room for extra wishes."""

    model_config = ConfigDict(extra="forbid")


class _Work(_Form):
    """What a job demands. Nothing here names a model or an amount of money."""

    difficulty: models.Difficulty = models.Difficulty.NORMAL
    is_long: bool = False
    hidden_mistakes: bool = False
    wish: models.Wish | None = None

    @property
    def needs(self) -> models.Needs:
        """Return it in the form that the task keeps."""
        return models.Needs(
            difficulty=self.difficulty,
            is_long=self.is_long,
            hidden_mistakes=self.hidden_mistakes,
            wish=self.wish,
        )


class _Delegate(_Work):
    """The details of a new job."""

    title: models.Title
    objective: models.Text
    folder_ticket: str | None = Field(default=None, max_length=50)
    input_task_ids: list[UUID] = Field(default_factory=list, max_length=5)


class _Edit(_Work):
    """The details of a new editing job."""

    title: models.Title
    objective: models.Text
    folder_ticket: str = Field(max_length=50)
    continue_task_id: UUID | None = None
    input_task_ids: list[UUID] = Field(default_factory=list, max_length=5)


class _Show(_Form):
    """Which changes to show."""

    task_id: UUID | None = None


class _Tests(_Form):
    """Which project to test."""

    folder_ticket: str = Field(max_length=50)


class _Question(_Form):
    """What to look up."""

    title: models.Title
    question: models.Text


class _Propose(_Form):
    """Which project, and how it is tested."""

    folder_ticket: str = Field(max_length=50)
    command: str = Field(min_length=1, max_length=500)


class _Browse(_Work):
    """The details of a browser job."""

    title: models.Title
    objective: models.Text
    sites: list[str] = Field(min_length=1, max_length=10)


class _Window(_Form):
    """Which site to show, if any."""

    site: str = Field(default="", max_length=300)


class _Which(_Form):
    """Which task is meant."""

    task_id: UUID


class _Change(_Which):
    """Which task is meant, and the correction."""

    instruction: models.Text


async def _nothing() -> models.TaskContext | None:
    """Remember nothing, when there is no app that could see."""
    return None


class TaskTools:
    """Handles the forms. One per Voi process."""

    def __init__(
        self,
        store: state_store.StateStore,
        engine: orchestrator.Orchestrator,
        places: file_map.FileMap,
        usual_folder: str | None = None,
        workers: frozenset[str] = frozenset(_NEEDS.values()),
        desk: review.Reviewer | None = None,
        book: ledger.Ledger | None = None,
        hands: by_hand.BrowserDesk | None = None,
        propose: Callable[[str, str], None] | None = None,
        notices: memory_notices.Notices | None = None,
        wheel: steering.SteeringDesk | None = None,
    ) -> None:
        """Remember the database, for facts, the orchestrator, for decisions, the map,
        the desk where changes wait for the user, and the household book.

        ``wheel`` reaches running jobs that listen, so a change needs no restart.
        """
        self._wheel = wheel
        self._desk = desk
        self._book = book
        self._hands = hands
        self._propose = propose
        self._notices = notices
        self._store = store
        self._engine = engine
        self._places = places
        self._usual = usual_folder
        self._run = uuid4()
        self.workers = workers
        self.remember: Callable[[], Awaitable[models.TaskContext | None]] = _nothing
        self.declarations = tuple(
            tool
            for tool in DECLARATIONS
            if _NEEDS.get(tool["name"]) in {None, *workers}
        )
        self.names = frozenset(tool["name"] for tool in self.declarations)

    async def handle(self, call: provider.ToolCall) -> Mapping[str, Any]:
        """Do what one form asks, or explain what is wrong with it."""
        try:
            match call.name if call.name in self.names else "":
                case "run_tests":
                    wanted = _Tests.model_validate(call.arguments)
                    return await self._test(call, wanted.folder_ticket)
                case "research_web":
                    asked = _Question.model_validate(call.arguments)
                    return await self._send(
                        call,
                        models.CreateTask(
                            title=asked.title,
                            objective=asked.question,
                            preferred_executor="research",
                        ),
                    )
                case "do_work":
                    return await self._work(
                        call, _Delegate.model_validate(call.arguments)
                    )
                case "propose_test_command" if self._propose is not None:
                    proposal = _Propose.model_validate(call.arguments)
                    entry = self._places.redeem(proposal.folder_ticket)
                    if entry is None or not entry.is_folder:
                        return {"error": "Find the project with find_files first."}
                    if not proposal.command.isprintable():
                        # What the user sees must be exactly what would be remembered.
                        return {"error": "The command has invisible characters in it."}
                    if not (command := proposal.command.strip()):
                        # An empty command would "pass" every time.
                        return {"error": "The command is empty."}
                    self._propose(entry.path, command)
                    return {
                        "ok": "The proposal is on the user's screen. Once they allow"
                        " it,"
                        " call run_tests."
                    }
                case "browse_sites":
                    return await self._browse(
                        call, _Browse.model_validate(call.arguments)
                    )
                case "open_browser_window" if self._hands is not None:
                    wanted_window = _Window.model_validate(call.arguments)
                    return {"ok": await self._hands.open(wanted_window.site)}
                case "delegate_to_claude":
                    job = _Delegate.model_validate(call.arguments)
                    return await self._delegate(call, job)
                case "edit_files":
                    edit = _Edit.model_validate(call.arguments)
                    return await self._edit(call, edit)
                case "show_changes" if self._desk is not None:
                    shown = _Show.model_validate(call.arguments)
                    which_one = None
                    if shown.task_id is not None:
                        which_one = await self._changes_of(shown.task_id)
                        if which_one is None:
                            return {"error": "That job has no changes."}
                    return await self._desk.open(which_one)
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
                    if await self._steer(change.task_id, change.instruction):
                        return {
                            "accepted": True,
                            "task_id": str(change.task_id),
                            "status": models.TaskStatus.RUNNING.value,
                            "delivered": "while it runs",
                        }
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
        except (gate.SiteError, chrome.ChromeError) as error:
            return {"error": f"Nothing was started: {error}."}

    async def open_browser(self) -> str:
        """Open Voi's browser for the user's menu, and say what happened."""
        if self._hands is None:
            return "Voi's browser needs Google Chrome, and Claude switched on."
        try:
            return await self._hands.open()
        except chrome.ChromeError as error:
            return f"That did not work: {error}."

    async def stop_job(self, task_id: UUID | None) -> orchestrator.CommandResult:
        """Cancel one job, or all of them with ``None``. For the user's own terminal."""
        payload: models.CommandPayload = (
            models.CancelAllTasks()
            if task_id is None
            else models.CancelTask(task_id=task_id)
        )
        return await self._engine.handle(
            models.Command(
                id=uuid4(),
                correlation_id=self._run,
                source=models.CommandSource.CLI,
                payload=payload,
                created_at=datetime.now(UTC),
            )
        )

    async def _delegate(
        self, call: provider.ToolCall, job: _Delegate
    ) -> Mapping[str, Any]:
        """Turn the ticket into a folder and ask for the job.

        The answer names the folder, so that Voi can say which one it used.
        """
        folder = self._usual
        if job.folder_ticket is not None:
            entry = self._places.redeem(job.folder_ticket)
            folder = entry.path if entry is not None and entry.is_folder else None
        if folder is None:
            return {
                "error": "Nothing was started. Find the folder with find_files first,"
                " and ask the user if it is not clear which one is meant."
            }
        answer = await self._send(
            call,
            models.CreateTask(
                title=job.title,
                objective=job.objective,
                folder=folder,
                context=await self.remember(),
                needs=job.needs,
                preferred_executor="claude",
            ),
        )
        return {**answer, "folder": PurePosixPath(folder).name}

    async def _edit(self, call: provider.ToolCall, job: _Edit) -> Mapping[str, Any]:
        """Ask for an editing job on the folder behind the ticket."""
        entry = self._places.redeem(job.folder_ticket)
        if entry is None or not entry.is_folder:
            return {
                "error": "Nothing was started. Find the project with find_files first."
            }
        earlier = None
        if job.continue_task_id is not None:
            earlier = await self._changes_of(job.continue_task_id)
            if earlier is None:
                return {"error": "Nothing was started. That job has no changes."}
        inputs, problem = await self._resolve_inputs(job.input_task_ids)
        if problem is not None:
            return {"error": problem}
        answer = await self._send(
            call,
            models.CreateTask(
                title=job.title,
                objective=job.objective,
                folder=entry.path,
                context=await self.remember(),
                continues=earlier,
                needs=job.needs,
                input_tasks=inputs,
                preferred_executor="claude_edit",
            ),
        )
        return {**answer, "folder": PurePosixPath(entry.path).name}

    async def _work(self, call: provider.ToolCall, job: _Delegate) -> Mapping[str, Any]:
        """Ask for a job of any kind, with the folder behind the ticket or with none."""
        folder = None
        if job.folder_ticket is not None:
            entry = self._places.redeem(job.folder_ticket)
            if entry is None or not entry.is_folder:
                return {
                    "error": "Nothing was started. Find the folder with find_files"
                    " first."
                }
            folder = entry.path
        inputs, problem = await self._resolve_inputs(job.input_task_ids)
        if problem is not None:
            return {"error": problem}
        answer = await self._send(
            call,
            models.CreateTask(
                title=job.title,
                objective=job.objective,
                folder=folder,
                context=await self.remember(),
                needs=job.needs,
                input_tasks=inputs,
                preferred_executor="worker",
            ),
        )
        if folder is None:
            return answer
        return {**answer, "folder": PurePosixPath(folder).name}

    async def _resolve_inputs(
        self, task_ids: list[UUID]
    ) -> tuple[tuple[UUID, ...], str | None]:
        """Verify that every referenced input task exists and has finished."""
        unique = tuple(dict.fromkeys(task_ids))
        for task_id in unique:
            try:
                source = await self._store.get_task(task_id)
            except state_store.RecordNotFoundError:
                return (), (
                    "Nothing was started. One of the input_task_ids does not exist."
                )
            if source.status is not models.TaskStatus.COMPLETED:
                return (), (
                    f"Nothing was started. '{source.title}' is {source.status.value},"
                    " not completed yet."
                )
        return unique, None

    async def _browse(self, call: provider.ToolCall, job: _Browse) -> Mapping[str, Any]:
        """Check the sites' names and ask for a browser job on exactly those."""
        sites = tuple(dict.fromkeys(gate.clean_site(site) for site in job.sites))
        answer = await self._send(
            call,
            models.CreateTask(
                title=job.title,
                objective=job.objective,
                sites=sites,
                needs=job.needs,
                preferred_executor="browser",
            ),
        )
        return {**answer, "sites": list(sites)}

    async def _changes_of(self, task_id: UUID) -> UUID | None:
        """Return the newest change set of a job. It has the ID of its attempt."""
        if self._desk is None:
            return None
        for attempt in reversed(await self._store.list_attempts(task_id)):
            if await self._desk.state_of(attempt.id) is not None:
                return attempt.id
        return None

    async def _test(self, call: provider.ToolCall, ticket: str) -> Mapping[str, Any]:
        """Ask for a test run. Voi writes the whole job, the model only picks the
        folder.
        """
        entry = self._places.redeem(ticket)
        if entry is None or not entry.is_folder:
            return {
                "error": "Nothing was started. Find the project with find_files first."
            }
        name = PurePosixPath(entry.path).name
        answer = await self._send(
            call,
            models.CreateTask(
                title=f"Tests of {name}"[:200],
                objective="Run the project's own tests.",
                folder=entry.path,
                preferred_executor="tests",
            ),
        )
        return {**answer, "folder": name}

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

    async def _document_changed(self, context: models.TaskContext) -> bool:
        """Whether a job's document changed, if Voi may still look at it at all."""
        if context.document is None or not (
            await asyncio.to_thread(self._places.covers, context.document)
        ):
            return False
        return await asyncio.to_thread(screen.has_changed, context)

    async def _steer(self, task_id: UUID, words: str) -> bool:
        """Give a change to a running job that listens. Return whether it went in.

        Anything else, such as a job that is queued, or one whose worker cannot listen,
        is changed the old way: stopped and started again with the change.
        """
        if self._wheel is None:
            return False
        task = await self._store.get_task(task_id)
        if task.status is not models.TaskStatus.RUNNING:
            return False
        try:
            return await self._wheel.steer(task_id, words)
        except ValueError:
            # Too long or odd for a live change; the restart has its own checks.
            return False

    async def _check(self, task_id: UUID) -> Mapping[str, Any]:
        """Read one task's facts from the database. No guessing.

        Only the current revision's result is given, because an answer to the old
        question is the wrong answer.
        """
        task = await self._store.get_task(task_id)
        answer: dict[str, Any] = {"title": task.title, "status": task.status.value}
        if task.context is not None and await self._document_changed(task.context):
            answer["note"] = (
                "The document that was open when this job began has changed since."
            )
        changes = [] if self._wheel is None else self._wheel.changes_of(task_id)
        if changes:
            answer["changes_while_running"] = [
                {
                    "said": change.words,
                    "used": {None: "not yet", True: "yes", False: "no, too late"}[
                        change.used
                    ],
                }
                for change in changes
            ]
        spent = None if self._book is None else await self._book.of_task(task_id)
        if spent is not None:
            answer["model"] = ", ".join(spent.models) or "none yet"
            answer["estimated_cost_usd"] = (
                "not known" if spent.cost is None else round(spent.cost, 4)
            )
        attempts = await self._store.list_attempts(task_id)
        if not attempts or attempts[-1].task_revision != task.revision:
            return answer
        result = attempts[-1].result
        if result is None:
            return answer
        if result.success and task.status is models.TaskStatus.COMPLETED:
            answer[_RESULT.get(task.executor_id or "", "result")] = result.summary
            answer["report_is_saved"] = bool(result.artifacts)
            if self._desk is not None and task.executor_id in _EDITS:
                state = await self._desk.state_of(attempts[-1].id)
                answer["the_changes_are"] = state or "none"
        elif not result.success:
            answer["problem"] = result.error
        if self._notices is not None and task.status in {
            models.TaskStatus.COMPLETED,
            models.TaskStatus.FAILED,
            models.TaskStatus.INTERRUPTED,
        }:
            with contextlib.suppress(Exception):
                await self._notices.tick(task_id)
                others = [
                    other
                    for other in await self._notices.untold()
                    if other.id != task_id
                    and other.status
                    in {
                        models.TaskStatus.COMPLETED,
                        models.TaskStatus.FAILED,
                        models.TaskStatus.INTERRUPTED,
                    }
                ]
                if others:
                    answer["other_finished_tasks_not_yet_reported"] = [
                        {
                            "task_id": str(other.id),
                            "title": other.title,
                            "status": other.status.value,
                        }
                        for other in others[:5]
                    ]
        return answer
