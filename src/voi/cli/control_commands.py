"""Looking after Voi from the terminal.

- ``status``, ``stop``, ``mute``, ``unmute``: ask the Voi that is running.
- ``tasks``, ``task``, ``cancel``, ``cancel-all``: jobs, also while Voi is off.
- ``news``: what ended that you may not have heard about.
- ``forget``: delete finished jobs and everything about them.
- ``logs``, ``settings`` and ``permissions``: what happened, what is set, who may what.

Looking needs no running Voi, because the facts are in the database.

Requirements: R05.3, R06.1, R11.2, R11.4, R14, R15.3; ADR-45.
"""

import asyncio
import subprocess
import sys
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any, Final
from uuid import UUID, uuid4

import typer

from voi import config
from voi.core import models
from voi.execution import changes
from voi.ipc import control
from voi.memory import database, notices, retention, state_store
from voi.orchestration import orchestrator
from voi.runtime import instance, logs
from voi.runtime import wake as runtime_wake
from voi.security import engine
from voi.security import models as security_models

__all__ = ["register", "start_detached"]

_START_SECONDS: Final[float] = 20.0
_MOST: Final[int] = 100_000


class _NotDoneError(Exception):
    """A command cannot be carried out. The message is safe to show."""


def _run[T](work: Callable[[state_store.StateStore], Awaitable[T]]) -> T:
    """Do something with the database. Trouble is explained and gives exit code 1."""

    async def run() -> T:
        """Open, work, close."""
        store = await state_store.StateStore.open(
            database.default_database_path(Path.home())
        )
        try:
            return await work(store)
        finally:
            await store.close()

    try:
        return asyncio.run(run())
    except (
        _NotDoneError,
        changes.ChangeError,
        control.ControlError,
        database.DatabaseError,
        retention.RetentionError,
    ) as error:
        typer.echo(f"Not done: {error}")
        raise typer.Exit(code=1) from None


def _ask(
    question: str, *, starting: bool = False, **details: Any
) -> dict[str, Any] | None:
    """Ask the running Voi. ``None`` means that none is running.

    No side door is not proof of that: it can fail to open, or be deleted. So the lock
    that every running Voi holds is checked too, and a Voi that holds it but cannot be
    asked is reported as such. While Voi is ``starting``, that is no news, and neither
    is a side door that does not answer yet: both are ``None``.
    """
    try:
        answer = asyncio.run(
            control.ask(control.socket_path(Path.home()), question, **details)
        )
    except control.ControlError as error:
        if starting:
            return None
        typer.echo(f"Not done: {error}")
        raise typer.Exit(code=1) from None
    if answer is None and not starting and instance.is_running(Path.home()):
        typer.echo(
            "Voi is running, but it cannot be asked. It may be starting or ending,"
        )
        typer.echo(
            "or its side door is missing. Try again in a moment. If that does not"
        )
        typer.echo("help: voi emergency-stop, then quit Voi in Activity Monitor.")
        raise typer.Exit(code=1)
    return answer


def _visible(text: str) -> str:
    """Return one line in which nothing can steer the terminal."""
    return changes.visible(" ".join(text.split()))


def _when(moment: datetime) -> str:
    """Return a time in the user's own time zone."""
    return moment.astimezone().strftime("%Y-%m-%d %H:%M")


def start_detached() -> None:
    """Start a Voi that outlives this terminal window, and wait until it answers."""
    if not runtime_wake.is_built():
        typer.echo(
            "In the background, Voi lives in the menu bar, and that needs its app."
        )
        typer.echo("Build it once with: sh scripts/build_companion.sh")
        typer.echo("Or stay in this window: voi start --foreground")
        raise typer.Exit(code=1)
    child = subprocess.Popen(
        [sys.executable, "-m", "voi", "start", "--detached"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    deadline = time.monotonic() + _START_SECONDS
    while time.monotonic() < deadline:
        if child.poll() is not None:
            typer.echo("Voi did not start. This shows why: voi start --foreground")
            raise typer.Exit(code=1)
        if _ask("status", starting=True) is not None:
            typer.echo("Voi is running. Use its icon in the menu bar, or: voi stop")
            return
        time.sleep(0.2)
    # It may still be starting, so it is left alone, and the way to end it is said.
    typer.echo("Voi has not answered yet. It may still be starting. Try: voi status")
    typer.echo("To end it: voi stop")
    raise typer.Exit(code=1)


def status() -> None:
    """Show whether Voi is running and what it is doing."""
    now = _ask("status")

    async def look(
        store: state_store.StateStore,
    ) -> tuple[tuple[models.Task, ...], bool, int]:
        """Read the facts that do not need a running Voi."""
        stopped = await engine.PermissionEngine(store).emergency_engaged()
        untold = await notices.Notices(store).untold()
        return await store.list_unfinished(), stopped, len(untold)

    unfinished, stopped, untold = _run(look)
    if now is None:
        typer.echo("Voi is not running.")
    else:
        state = "in a conversation" if now.get("talking") else "ready"
        if now.get("waiting_for_phrase"):
            state = "waiting for the wake phrase"
        typer.echo(f"Voi is running: {state}{', muted' if now.get('muted') else ''}.")
        if not now.get("app"):
            typer.echo("The Swift app is not connected.")
    if stopped:
        typer.echo("EMERGENCY STOP is active. Reset: voi emergency-reset")
    for kind in models.TaskStatus:
        count = sum(task.status is kind for task in unfinished)
        if count:
            typer.echo(f"  {kind.value}: {count}")
    if untold:
        typer.echo(f"News you may not have heard: {untold}. See: voi news")


def stop() -> None:
    """End a running Voi. Its jobs are stopped and their state is kept."""
    if _ask("stop") is None:
        typer.echo("Voi is not running.")
        return
    deadline = time.monotonic() + _START_SECONDS
    while time.monotonic() < deadline:
        if not instance.is_running(Path.home()):
            typer.echo("Voi has ended.")
            return
        time.sleep(0.1)
    typer.echo("Voi is still ending its work. Check with: voi status")
    raise typer.Exit(code=1)


def _mute(question: str) -> None:
    """Mute or unmute, and say how it really is now."""
    answer = _ask(question)
    if answer is None:
        typer.echo("Voi is not running, so its microphone is closed.")
        return
    typer.echo("Muted." if answer.get("muted") else "Not muted.")
    if not answer.get("ok"):
        raise typer.Exit(code=1)


def mute() -> None:
    """Close Voi's microphone."""
    _mute("mute")


def unmute() -> None:
    """Open Voi's microphone again."""
    _mute("unmute")


def tasks(
    everything: Annotated[
        bool, typer.Option("--all", help="Not only the newest twenty.")
    ] = False,
) -> None:
    """List Voi's jobs, newest first."""
    found = _run(lambda store: store.list_tasks(limit=_MOST if everything else 20))
    for task in found:
        typer.echo(
            f"{str(task.id)[:8]}  {task.status.value:11}  {_when(task.created_at)}"
            f"  {_visible(task.title)}"
        )
    if not found:
        typer.echo("No jobs.")


async def _find(store: state_store.StateStore, start: str) -> models.Task:
    """Return the one job whose ID starts like this."""
    start = start.strip().lower()
    if not start:
        raise _NotDoneError("give the start of a job's ID; see: voi tasks")
    found = [
        task
        for task in await store.list_tasks(limit=_MOST)
        if str(task.id).startswith(start)
    ]
    if len(found) != 1:
        raise _NotDoneError("the ID fits no job, or more than one")
    return found[0]


def task(which: Annotated[str, typer.Argument(help="The start of the ID.")]) -> None:
    """Show everything about one job."""

    async def look(store: state_store.StateStore) -> None:
        """Print the job, its attempts and its reports."""
        found = await _find(store, which)
        typer.echo(f"{_visible(found.title)}  ({found.status.value})")
        typer.echo(f"ID: {found.id}")
        typer.echo(f"Asked: {_visible(found.objective)}")
        for wish in found.constraints:
            typer.echo(f"  and: {_visible(wish)}")
        if found.folder:
            typer.echo(f"Folder: {_visible(found.folder)}")
        for attempt in await store.list_attempts(found.id):
            typer.echo(
                f"Attempt {attempt.attempt_number}: {attempt.status.value},"
                f" started {_when(attempt.started_at)}"
            )
            if attempt.result is not None:
                typer.echo(f"  {changes.visible(attempt.result.summary)}")
                for effect in attempt.result.side_effects:
                    typer.echo(f"  Effect: {_visible(effect)}")
        for item in await store.list_artifacts(found.id):
            typer.echo(f"{_visible(item.name)}: {_visible(item.path)}")

    _run(look)


async def _cancel_offline(
    store: state_store.StateStore, task_id: UUID | None
) -> orchestrator.CommandResult:
    """Cancel without a running Voi. Nothing runs then, but jobs may be waiting."""
    async with store.transaction("cli", uuid4()) as tx:
        if task_id is None:
            return await orchestrator.cancel_unfinished(tx)
        return await orchestrator.cancel_task(tx, await tx.get_task(task_id))


def _cancel(task_id: UUID | None) -> None:
    """Cancel one job or all, through the running Voi if there is one."""
    details: dict[str, Any] = {} if task_id is None else {"task": str(task_id)}
    answer = _ask("cancel_all" if task_id is None else "cancel", **details)
    if answer is None:

        async def offline(store: state_store.StateStore) -> dict[str, Any]:
            """Hold the lock, so that no Voi starts in the middle."""
            try:
                with instance.only_one(Path.home()):
                    result = await _cancel_offline(store, task_id)
            except instance.AlreadyRunningError:
                raise _NotDoneError(
                    "Voi is just starting or ending; try again"
                ) from None
            return {
                "ok": result.accepted,
                "reason": result.reason,
                "status": result.status.value if result.status else None,
                "affected": len(result.affected),
            }

        answer = _run(offline)
    if not answer.get("ok"):
        typer.echo(f"Not done: {answer.get('reason') or answer.get('error')}")
        raise typer.Exit(code=1)
    if task_id is None:
        typer.echo(f"Cancelled or being cancelled: {answer.get('affected', 0)}")
    else:
        typer.echo(f"The job is {answer.get('status')}.")


def cancel(which: Annotated[str, typer.Argument(help="The start of the ID.")]) -> None:
    """Cancel one job."""
    _cancel(_run(lambda store: _find(store, which)).id)


def cancel_all() -> None:
    """Cancel every job that is not over."""
    _cancel(None)


def news(
    keep: Annotated[
        bool, typer.Option("--keep", help="Show it again next time.")
    ] = False,
) -> None:
    """Show what ended that you may not have heard about."""

    async def tell(store: state_store.StateStore) -> None:
        """Print the list and tick it."""
        listed = notices.Notices(store)
        untold = await listed.untold()
        for item in untold:
            typer.echo(
                f"{str(item.id)[:8]}  {item.status.value:11}  {_visible(item.title)}"
            )
            if not keep:
                await listed.tick(item.id)
        if not untold:
            typer.echo("Nothing new.")

    _run(tell)


def forget(
    which: Annotated[str | None, typer.Argument(help="The start of one ID.")] = None,
    older_than: Annotated[
        int | None, typer.Option("--older-than", min=0, help="Days.")
    ] = None,
    everything: Annotated[
        bool, typer.Option("--all", help="All finished jobs.")
    ] = False,
) -> None:
    """Delete finished jobs, their reports and the kept copies of changed files."""
    if [which is not None, older_than is not None, everything].count(True) != 1:
        typer.echo("Say exactly one: an ID, --older-than DAYS, or --all.")
        raise typer.Exit(code=2)
    root = database.default_database_path(Path.home()).parent
    kept = changes.ChangeStore(root / "changes")

    async def choose(store: state_store.StateStore) -> tuple[models.Task, ...]:
        """Return the jobs that are meant and can go."""
        if which is not None:
            return (await _find(store, which),)
        found = [
            item
            for item in await store.list_tasks(limit=_MOST)
            if retention.can_be_forgotten(item)
        ]
        if older_than is not None:
            edge = datetime.now(UTC) - timedelta(days=older_than)
            found = [item for item in found if item.updated_at < edge]
        return tuple(found)

    chosen = _run(choose)
    if not chosen:
        typer.echo("There is nothing to forget.")
        return
    for item in chosen[:10]:
        typer.echo(f"  {str(item.id)[:8]}  {_visible(item.title)}")
    if len(chosen) > 10:
        typer.echo(f"  and {len(chosen) - 10} more")
    typer.echo("Their reports go too, and the old file contents that voi undo needs.")
    typer.echo("Backups such as Time Machine, and what Google and Anthropic keep, are")
    typer.echo("out of Voi's reach. Amounts stay in the costs, without the job.")
    typer.confirm("Delete this for good?", abort=True)

    async def delete(store: state_store.StateStore) -> retention.Forgotten:
        """Check the changes first, then delete everything."""
        sets = [
            attempt.id
            for item in chosen
            for attempt in await store.list_attempts(item.id)
            if _state_of(kept, attempt.id) is not None
        ]
        for change_id in sets:
            if _state_of(kept, change_id) in _UNDECIDED:
                raise _NotDoneError(
                    f"changes {str(change_id)[:8]} are not decided yet; apply or"
                    " discard them first"
                )
        # The saved changes go first. If that fails, the jobs are still listed and
        # can be forgotten again; the other way round, their files would stay behind
        # with nothing left that points at them.
        for change_id in sets:
            kept.forget(change_id)
        return await retention.forget(
            store, [item.id for item in chosen], root / "reports"
        )

    done = _run(delete)
    typer.echo(f"Forgotten: {done.jobs}")
    for path in done.left_behind:
        typer.echo(f"This file could not be deleted: {_visible(path)}")
    if done.side_file_kept:
        typer.echo(
            "SQLite still holds a copy in its side file. It goes when Voi stops."
        )
    if done.left_behind:
        raise typer.Exit(code=1)


_UNDECIDED: Final[frozenset[changes.ChangeState]] = frozenset(
    {changes.ChangeState.WAITING, changes.ChangeState.APPLYING}
)


def _state_of(kept: changes.ChangeStore, change_id: UUID) -> changes.ChangeState | None:
    """Return the state of an attempt's change set, if it has one."""
    try:
        return kept.get(change_id)[1]
    except changes.ChangeError:
        return None


def show_logs(
    lines: Annotated[int, typer.Option("--lines", "-n", min=1, max=10_000)] = 50,
) -> None:
    """Show Voi's newest warnings and errors. They hold no words, keys or files."""
    found = logs.last_lines(Path.home(), lines)
    for line in found:
        typer.echo(changes.visible(line))
    if not found:
        typer.echo("The log is empty.")


def show_settings() -> None:
    """Show where the settings are and what applies now. There are no keys in them."""
    path = config.default_config_path(Path.home())
    typer.echo(f"File: {path}{'' if path.exists() else ' (missing, so all defaults)'}")
    try:
        settings = config.load_settings(path)
    except config.ConfigError as error:
        typer.echo(f"It cannot be used: {error}")
        raise typer.Exit(code=1) from None
    typer.echo(changes.visible(settings.model_dump_json(indent=2)))


def permissions() -> None:
    """Show what each unfinished job may do, and until when."""

    async def look(store: state_store.StateStore) -> None:
        """Print the grants that can still be used."""
        shown = 0
        for item in await store.list_unfinished():
            async with store.connection.execute(
                "SELECT record_json FROM permission_grants WHERE id = ?",
                (str(item.permission_grant_id),),
            ) as rows:
                row = await rows.fetchone()
            if row is None:
                continue
            grant = security_models.Grant.model_validate_json(str(row[0]))
            if grant.revoked_at is not None or grant.expires_at <= datetime.now(UTC):
                continue
            shown += 1
            typer.echo(f"{str(item.id)[:8]}  {_visible(item.title)}")
            typer.echo(
                f"  until {_when(grant.expires_at)}: {', '.join(grant.allowed_tools)}"
            )
            for label, values in (
                ("reads", grant.readable_paths),
                ("writes", grant.writable_paths),
                ("talks to", grant.allowed_domains),
            ):
                if values:
                    typer.echo(f"  {label} {_visible(', '.join(values))}")
        if not shown:
            typer.echo("No job has any permission now.")

    _run(look)


def register(app: typer.Typer) -> None:
    """Add these commands to Voi's front door."""
    for command in (status, stop, mute, unmute, tasks, task, cancel, news, forget):
        app.command()(command)
    app.command("cancel-all")(cancel_all)
    app.command("logs")(show_logs)
    app.command("settings")(show_settings)
    app.command()(permissions)
