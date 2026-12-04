"""Switches the task engine on and hires the workers that can work today.

Like setting up a workshop: check the tools, open the doors, and at the end send
everyone home and make sure that they really went.

Requirements: R05, R09, R13.2, R14.2, R16.
"""

import asyncio
import os
import shutil
from collections.abc import (
    AsyncIterator,
    Awaitable,
    Callable,
    Iterable,
    Mapping,
    Sequence,
)
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Final
from uuid import UUID

from pydantic import SecretStr

from voi import config
from voi.agents import claude, editor, handyman, sandbox, steering
from voi.browser import by_hand, worker
from voi.conversation import tools
from voi.execution import (
    changes,
    documents,
    file_map,
    google_api,
    pages_tools,
    research,
    steps,
    suite,
)
from voi.memory import ledger, state_store
from voi.memory import notices as memory_notices
from voi.orchestration import executor, orchestrator
from voi.runtime import asking, review, supervisor
from voi.security import credentials, engine, files
from voi.security import models as security_models

__all__ = [
    "DelegationError",
    "Setup",
    "check_folder",
    "check_places",
    "delegation",
    "find_claude",
    "grant_template",
    "make_policies",
    "prepare",
]


class DelegationError(Exception):
    """Claude cannot be used. The message says why and is safe to show."""


def check_folder(folder: str) -> str:
    """Return a folder's real path if Claude may get a copy of it.

    Your whole home folder is refused, and so is anything above it. "Just look at
    everything I own" is not a project.
    """
    real = files.true_path(str(Path(folder).expanduser()))
    if not os.path.isdir(real):
        raise DelegationError("the folder does not exist")
    if Path(files.true_path(str(Path.home()))).is_relative_to(real):
        raise DelegationError("choose one project folder, not your whole home folder")
    if files.is_protected(real) or _is_private(real):
        raise DelegationError("the folder is a protected location")
    return real


_SYSTEM_PLACES: Final[tuple[str, ...]] = (
    *("/System", "/Library", "/Applications", "/bin", "/sbin", "/dev", "/cores"),
    *("/usr/bin", "/usr/sbin", "/usr/lib", "/usr/libexec", "/usr/share"),
    *("/private/etc", "/private/var/db", "/private/var/root", "/private/var/log"),
)
"""Parts of macOS. No project lives there, and some of it is private."""


def _is_below(path: str, place: str) -> bool:
    """Whether a path is a place or inside it, ignoring case like the Mac does."""
    parts, above = (
        [files.plain_name(part) for part in Path(text).parts] for text in (path, place)
    )
    return parts[: len(above)] == above


def _is_private(real: str) -> bool:
    """Return whether a folder belongs to macOS or to an app's private data.

    ``~/Library`` is where Safari, Mail and Messages keep what you do. The one exception
    is ``Mobile Documents``, which is where iCloud Drive keeps ordinary files.
    """
    library = os.path.realpath(Path.home() / "Library")
    if _is_below(real, f"{library}/Mobile Documents"):
        return False
    return any(
        _is_below(real, place) or _is_below(place, real)
        for place in (library, *_SYSTEM_PLACES)
    )


def find_claude(which: Callable[[str], str | None] = shutil.which) -> str:
    """Return the real path of Claude Code, or say that it is missing."""
    found = which("claude")
    if found is None:
        raise DelegationError("Claude Code is not installed")
    if not os.access(sandbox.SANDBOX_EXEC, os.X_OK):
        raise DelegationError("this macOS has no sandbox-exec, so Claude stays off")
    return os.path.realpath(found)


@dataclass(frozen=True)
class Setup:
    """Everything Claude needs, already checked: its program and the key."""

    program: str
    key: SecretStr


def check_places(places: Iterable[str]) -> tuple[str, ...]:
    """Return the real paths of the places that may be looked in. Bad ones are dropped.

    A place can vanish, such as an unplugged disk. That is no reason not to start.
    """
    found: dict[str, None] = {}
    for place in places:
        try:
            found[check_folder(place)] = None
        except DelegationError:
            continue
    return tuple(found)


def prepare() -> Setup:
    """Check everything Claude needs before Voi promises anybody anything.

    Raises ``DelegationError`` or ``CredentialError``. Both messages are safe to show.
    """
    return Setup(
        program=find_claude(), key=credentials.read_credential("ANTHROPIC_API_KEY")
    )


def grant_template(
    places: Sequence[str], policies: Mapping[str, executor.ExecutorPolicy]
) -> security_models.GrantTemplate:
    """Return the most any task can get: all allowances together, and the places.

    No task gets that much. Each is cut down to its executor's allowance and its folder.
    """
    needs = [policy.allowance for policy in policies.values() if policy.allowance]
    return security_models.GrantTemplate(
        allowed_tools=tuple(tool for need in needs for tool in need.tools),
        allowed_domains=tuple({name for need in needs for name in need.domains}),
        readable_paths=tuple(places),
        any_site=any(need.any_site for need in needs),
        maximum_risk=max(
            (need.risk for need in needs), default=security_models.RiskLevel.READ_ONLY
        ),
    )


def make_policies(
    store: state_store.StateStore,
    ask: Callable[[], engine.PermissionEngine],
    settings: config.VoiSettings,
    helper: Setup | None,
    google_key: SecretStr,
    has_places: bool,
    report_folder: Path,
    book: ledger.Ledger,
    desk: review.Reviewer | None = None,
    changed: changes.ChangeStore | None = None,
    board: steps.StepBoard | None = None,
    asks: asking.ApprovalDesk | None = None,
    hands: by_hand.BrowserDesk | None = None,
    choose: Callable[[str], suite.Plan] = suite.plan_for,
    pages: Callable[[], pages_tools.PagesLine | None] = lambda: None,
    screen: Callable[[], worker.Screen | None] = lambda: None,
    wheel: steering.SteeringDesk | None = None,
    google: Callable[[], google_api.Google | None] = lambda: None,
) -> dict[str, executor.ExecutorPolicy]:
    """Hire the workers that can work today.

    Research needs only Google. Tests and Claude need places to look in, and Claude also
    needs its program and key. An editing Claude also needs ``changed``, where changes
    are kept, and ``desk``, where the user approves them. Both kinds of Claude share one
    limit.

    The browser needs Claude's program and key, ``asks`` to ask about steps, and
    ``hands`` to give the browser to the user.

    ``board`` is where they pin their steps for the live map.

    ``pages`` returns the Voi app while it runs, so that jobs can write into Pages.
    ``screen`` returns it too, so that the browser's window can go beside yours.
    ``wheel`` is where changes you make reach running Claude jobs; share it with the
    voice tools (``delegation``). ``google`` returns your Google account once you have
    signed in, for Docs and Gmail.

    ``ask`` returns the permission engine. The engine needs the workers' allowances
    first, and the workers need the engine, so they get a way to find it later.
    """
    policies = {
        research.EXECUTOR_ID: executor.ExecutorPolicy(
            research.Researcher(
                ask,
                report_folder,
                research.GoogleSearch(google_key, settings.research.model),
                book,
                settings.models,
                settings.research.model,
                board,
            ),
            attempt_timeout_seconds=200,
            allowance=research.ALLOWANCE,
        )
    }
    processes = supervisor.ProcessSupervisor(store)
    loader = _report_loader(store, report_folder)
    if helper is not None and asks is not None and hands is not None:
        limits = settings.agents.claude
        policies[worker.EXECUTOR_ID] = executor.ExecutorPolicy(
            worker.BrowserWorker(
                processes,
                ask,
                limits,
                helper.key,
                helper.program,
                report_folder,
                book=book,
                board=board,
                rungs=settings.models.ladder,
                desk=asks,
                hands=hands,
                warned=settings.browser.warned,
                helpers=dict(
                    (line.split()[0], line.split()[1:])
                    for line in settings.browser.helpers
                ),
                screen=screen,
                steering=wheel,
            ),
            # One profile, one browser.
            max_concurrent=1,
            max_tool_calls=300,
            attempt_timeout_seconds=2 * limits.attempt_timeout_seconds + 120,
            allowance=worker.ALLOWANCE,
        )
    if helper is not None and desk is not None and changed is not None:
        limits = settings.agents.claude
        search = research.GoogleSearch(google_key, settings.research.model)
        policies[handyman.EXECUTOR_ID] = executor.ExecutorPolicy(
            handyman.Handyman(
                processes,
                ask,
                limits,
                helper.key,
                helper.program,
                report_folder,
                store=changed,
                settle=desk.settle,
                choose=choose,
                book=book,
                board=board,
                rungs=settings.models.ladder,
                reader=documents.Reader(processes),
                search=search,
                prices=settings.models,
                search_model=settings.research.model,
                results=report_folder.parent / "results",
                pages=pages,
                google=google,
                asks=asks,
                load_input=loader,
                steering=wheel,
            ),
            max_concurrent=limits.max_concurrent_sessions,
            attempt_timeout_seconds=2 * (limits.attempt_timeout_seconds + 1240),
            allowance=handyman.ALLOWANCE,
            counts_as=claude.EXECUTOR_ID,
            max_tool_calls=300,
        )
    if not has_places:
        return policies
    policies[suite.EXECUTOR_ID] = executor.ExecutorPolicy(
        suite.SuiteRunner(processes, ask, report_folder, choose, board),
        attempt_timeout_seconds=620,
        allowance=suite.ALLOWANCE,
    )
    if helper is not None:
        limits = settings.agents.claude
        policies[claude.EXECUTOR_ID] = executor.ExecutorPolicy(
            claude.ClaudeExecutor(
                processes,
                ask,
                limits,
                helper.key,
                helper.program,
                report_folder,
                book=book,
                board=board,
                rungs=settings.models.ladder,
                load_input=loader,
                steering=wheel,
            ),
            max_concurrent=limits.max_concurrent_sessions,
            # Twice, because a better model may get a second try.
            attempt_timeout_seconds=2 * limits.attempt_timeout_seconds,
            allowance=claude.ALLOWANCE,
        )
        if desk is not None and changed is not None:
            policies[editor.EXECUTOR_ID] = executor.ExecutorPolicy(
                editor.ClaudeEditor(
                    processes,
                    ask,
                    limits,
                    helper.key,
                    helper.program,
                    report_folder,
                    store=changed,
                    settle=desk.settle,
                    choose=choose,
                    book=book,
                    board=board,
                    rungs=settings.models.ladder,
                    load_input=loader,
                    steering=wheel,
                ),
                max_concurrent=limits.max_concurrent_sessions,
                # Claude, the tests of what it made and of what was there. Twice.
                attempt_timeout_seconds=2 * (limits.attempt_timeout_seconds + 1240),
                allowance=editor.ALLOWANCE,
                counts_as=claude.EXECUTOR_ID,
            )
    return policies


def _read_report(report_folder: Path, artifact_path: str) -> str | None:
    """Read one saved report if it lies inside ``report_folder`` without links."""
    base = Path(os.path.realpath(report_folder))
    real = Path(os.path.realpath(artifact_path))
    if not real.is_relative_to(base) or not real.is_file():
        return None
    try:
        return real.read_text(encoding="utf-8", errors="replace")[: 2 * 1024 * 1024]
    except OSError:
        return None


def _report_loader(
    store: state_store.StateStore, report_folder: Path
) -> Callable[[UUID], Awaitable[tuple[str, str] | None]]:
    """Return a loader that fetches a completed task's saved report or summary."""

    async def load(task_id: UUID) -> tuple[str, str] | None:
        try:
            task = await store.get_task(task_id)
            attempts = await store.list_attempts(task_id)
        except state_store.RecordNotFoundError:
            return None
        for attempt in reversed(attempts):
            result = attempt.result
            if result is None or not result.success:
                continue
            for artifact in result.artifacts:
                text = await asyncio.to_thread(
                    _read_report, report_folder, artifact.path
                )
                if text is not None:
                    return (task.title, text)
            if result.summary:
                return (task.title, f"# {task.title}\n\n{result.summary}\n")
        return None

    return load


@asynccontextmanager
async def delegation(
    store: state_store.StateStore,
    permissions: engine.PermissionEngine,
    settings: config.VoiSettings,
    policies: Mapping[str, executor.ExecutorPolicy],
    places: file_map.FileMap,
    usual_folder: str | None = None,
    desk: review.Reviewer | None = None,
    book: ledger.Ledger | None = None,
    hands: by_hand.BrowserDesk | None = None,
    propose: Callable[[str, str], None] | None = None,
    notices: memory_notices.Notices | None = None,
    wheel: steering.SteeringDesk | None = None,
) -> AsyncIterator[tools.TaskTools]:
    """Run the task engine for as long as the ``async with`` block lasts.

    At the start, work left by an earlier Voi is checked and never simply run again. At
    the end, everything is stopped, and what could not be proved to stop is recorded.

    ``places`` is the map that turns tickets into folders. ``usual_folder`` is used for
    a job that names none, if ``voi claude-on`` chose one.
    """
    made = orchestrator.Orchestrator(
        store, policies, next(iter(policies)), settings.orchestration, permissions
    )
    await made.reconcile()
    guard = asyncio.create_task(made.watch_emergency())
    try:
        yield tools.TaskTools(
            store,
            made,
            places,
            usual_folder,
            frozenset(policies),
            desk,
            book,
            hands,
            propose,
            notices,
            wheel,
        )
    finally:
        guard.cancel()
        await asyncio.gather(guard, return_exceptions=True)
        await made.shutdown()
        if desk is not None:
            await desk.finish()
