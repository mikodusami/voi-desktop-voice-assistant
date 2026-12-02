"""Switches the task engine on, with Claude as its only worker.

Like setting up a workshop: check the tools, open the doors, and at the end send
everyone home and make sure that they really went.

Requirements: R05, R09, R13.2, R14.2, R16.
"""

import asyncio
import os
import shutil
from collections.abc import AsyncIterator, Callable, Iterable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

from pydantic import SecretStr

from voi import config
from voi.agents import claude, sandbox
from voi.conversation import tools
from voi.execution import file_map
from voi.memory import state_store
from voi.orchestration import executor, orchestrator
from voi.runtime import supervisor
from voi.security import credentials, engine, files

__all__ = [
    "DelegationError",
    "Setup",
    "check_folder",
    "check_places",
    "delegation",
    "find_claude",
    "make_worker",
    "prepare",
]


class DelegationError(Exception):
    """Claude cannot be used. The message says why and is safe to show."""


def check_folder(folder: str) -> str:
    """Return a folder's real path if Claude may get a copy of it.

    Your whole home folder is refused, and so is anything above it. "Just look at
    everything I own" is not a project.
    """
    real = os.path.realpath(Path(folder).expanduser())
    if not os.path.isdir(real):
        raise DelegationError("the folder does not exist")
    if Path(os.path.realpath(Path.home())).is_relative_to(real):
        raise DelegationError("choose one project folder, not your whole home folder")
    if files.is_protected(real):
        raise DelegationError("the folder is a protected location")
    return real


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


@asynccontextmanager
async def delegation(
    store: state_store.StateStore,
    permissions: engine.PermissionEngine,
    settings: config.VoiSettings,
    worker: executor.TaskExecutor,
    places: file_map.FileMap,
    usual_folder: str | None = None,
) -> AsyncIterator[tools.TaskTools]:
    """Run the task engine for as long as the ``async with`` block lasts.

    At the start, work left by an earlier Voi is checked and never simply run again. At
    the end, everything is stopped, and what could not be proved to stop is recorded.

    ``places`` is the map that turns tickets into folders. ``usual_folder`` is used for
    a job that names none, if ``voi claude-on`` chose one.
    """
    limits = settings.agents.claude
    made = orchestrator.Orchestrator(
        store,
        {
            claude.EXECUTOR_ID: executor.ExecutorPolicy(
                worker,
                max_concurrent=limits.max_concurrent_sessions,
                attempt_timeout_seconds=limits.attempt_timeout_seconds,
            )
        },
        claude.EXECUTOR_ID,
        settings.orchestration,
        permissions,
    )
    await made.reconcile()
    guard = asyncio.create_task(made.watch_emergency())
    try:
        yield tools.TaskTools(store, made, places, usual_folder)
    finally:
        guard.cancel()
        await asyncio.gather(guard, return_exceptions=True)
        await made.shutdown()


def make_worker(
    store: state_store.StateStore,
    permissions: engine.PermissionEngine,
    settings: config.ClaudeAgentSettings,
    setup: Setup,
    reports: Path,
) -> claude.ClaudeExecutor:
    """Build the Claude executor with a real process supervisor."""
    return claude.ClaudeExecutor(
        supervisor.ProcessSupervisor(store),
        permissions,
        settings,
        setup.key,
        setup.program,
        reports,
    )
