"""Voi is killed in the middle of a job, without a chance to say goodbye (R16.2)."""

import asyncio
import signal
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from voi import config
from voi.core import models
from voi.memory import state_store
from voi.orchestration import executor, orchestrator
from voi.runtime import process_identity, supervisor
from voi.security import engine

_VICTIM = """
import asyncio, sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4
from voi import config
from voi.core import models
from voi.memory import state_store
from voi.orchestration import executor, orchestrator
from voi.runtime import supervisor
from voi.security import engine, models as security

class Sleeper:
    def __init__(self, store):
        self.processes = supervisor.ProcessSupervisor(store)

    async def execute(self, task, attempt, cancellation):
        context = security.ExecutionContext(
            task_id=task.id, attempt_id=attempt.id, revision=attempt.task_revision)
        await self.processes.run(
            supervisor.CommandTemplate(
                name="sleep", executable="/bin/sleep", arguments=("60",)),
            sys.argv[2], context, cancellation)

    async def interrupt(self, attempt_id):
        return await self.processes.stop_attempt(attempt_id)

async def main():
    store = await state_store.StateStore.open(Path(sys.argv[1]))
    made = orchestrator.Orchestrator(
        store, {"s": executor.ExecutorPolicy(Sleeper(store))}, "s",
        config.OrchestrationSettings(), engine.PermissionEngine(store))
    await made.handle(models.Command(
        id=uuid4(), correlation_id=uuid4(), source=models.CommandSource.CLI,
        payload=models.CreateTask(title="Sleep", objective="x"),
        created_at=datetime.now(UTC)))
    while True:
        async with store.connection.execute(
            "SELECT json_extract(record_json, '$.pid') FROM managed_processes"
        ) as rows:
            row = await rows.fetchone()
        if row:
            print(row[0], flush=True)
            break
        await asyncio.sleep(0.01)
    await asyncio.sleep(60)

asyncio.run(main())
"""


class Inspector:
    """Stops leftovers, and notes if anybody asks it to work."""

    def __init__(self, store: state_store.StateStore) -> None:
        """Nothing executed yet."""
        self.processes = supervisor.ProcessSupervisor(store)
        self.executed = 0

    async def execute(self, *_parts: object) -> models.ExecutionResult:
        """Count, and fail."""
        self.executed += 1
        raise RuntimeError

    async def interrupt(self, attempt_id: object) -> bool:
        """Stop what the dead Voi left running."""
        return await self.processes.stop_attempt(attempt_id)  # type: ignore[arg-type]


def _real(path: Path) -> Path:
    """Return a path without links."""
    return path.resolve()


@pytest.mark.asyncio
async def test_killed_voi_leaves_no_orphan_and_replays_nothing(tmp_path: Path) -> None:
    """The next Voi finds the process, stops it, says "interrupted" and runs nothing."""
    path, work = tmp_path / "voi.sqlite3", str(_real(tmp_path))
    victim = subprocess.Popen(  # noqa: ASYNC220, S603
        [sys.executable, "-c", textwrap.dedent(_VICTIM), str(path), work],
        stdout=subprocess.PIPE,
    )
    assert victim.stdout is not None
    orphan = int(await asyncio.to_thread(victim.stdout.readline))
    victim.send_signal(signal.SIGKILL)
    await asyncio.to_thread(victim.wait)
    victim.stdout.close()
    assert process_identity.process_start(orphan) is not None

    store = await state_store.StateStore.open(path)
    try:
        inspector = Inspector(store)
        fresh = orchestrator.Orchestrator(
            store,
            {"s": executor.ExecutorPolicy(inspector)},
            "s",
            config.OrchestrationSettings(),
            engine.PermissionEngine(store),
        )
        (task,) = await store.list_tasks()
        assert task.status is models.TaskStatus.RUNNING  # What the dead one believed.
        await fresh.reconcile()
        (task,) = await store.list_tasks()
        assert (task.status, task.active_attempt_id) == (
            models.TaskStatus.INTERRUPTED,
            None,
        )
        assert process_identity.process_start(orphan) is None
        assert inspector.executed == 0
        await fresh.shutdown()
    finally:
        await store.close()
