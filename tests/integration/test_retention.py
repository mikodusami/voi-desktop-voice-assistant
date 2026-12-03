"""Forgetting jobs, and only those that are over (R11.4, R13.4)."""

from pathlib import Path
from uuid import UUID, uuid4

import pytest
from store_builders import CORRELATION, NOW, make_result, make_task, start

from voi.core import models
from voi.memory import ledger, notices, retention, state_store
from voi.security import engine

pytestmark = pytest.mark.asyncio

PRIVATE = "the-very-private-objective"


async def _finished(
    store: state_store.StateStore, report: Path | None
) -> tuple[models.Task, UUID]:
    """Create a finished job with everything that a job can leave behind."""
    permissions = engine.PermissionEngine(store)
    task, attempt = await start(store, title="Old", objective=PRIVATE * 50)
    grant = permissions.new_grant(task.id)
    artifacts: tuple[models.Artifact, ...] = ()
    if report is not None:
        artifacts = (
            models.Artifact(
                id=uuid4(),
                task_id=task.id,
                attempt_id=attempt.id,
                name="Report",
                path=str(report),
                media_type="text/markdown",
                created_at=NOW,
            ),
        )
    async with store.transaction("test", CORRELATION) as tx:
        await permissions.add_grant(tx, grant)
        await tx.record_result(make_result(attempt, artifacts=artifacts))
    book = ledger.Ledger(store, lambda: None)
    entry = await book.reserve("job", task.id, 1.0)
    await book.settle(entry, ("m",), 1, 0.5)
    await notices.Notices(store).add((await store.events_after(0, 100))[-1])
    return await store.get_task(task.id), attempt.id


async def _rows(store: state_store.StateStore, table: str) -> int:
    """Count the rows of a table."""
    question = f"SELECT count(*) FROM {table}"  # noqa: S608 (the tests name it)
    async with store.connection.execute(question) as rows:
        row = await rows.fetchone()
    assert row is not None
    return int(row[0])


def _bytes(folder: Path) -> bytes:
    """Return everything the database wrote to disk."""
    return b"".join(path.read_bytes() for path in folder.glob("voi.sqlite3*"))


async def test_nothing_of_a_job_is_left(
    store: state_store.StateStore, tmp_path: Path
) -> None:
    """Rows, reports and the bytes on disk. The money stays, without the job."""
    reports = tmp_path / "reports"
    reports.mkdir()
    (reports / "a.md").write_text("x")
    task, _ = await _finished(store, reports / "a.md")
    other, _ = await start(store, title="Other")
    assert PRIVATE.encode() in _bytes(tmp_path)

    done = await retention.forget(store, [task.id], reports)

    assert (done.jobs, done.left_behind) == (1, ())
    assert not (reports / "a.md").exists()
    for table in ("artifacts", "permission_grants", "notices"):
        assert await _rows(store, table) == 0
    assert [found.id for found in await store.list_tasks()] == [other.id]
    assert all(event.task_id == other.id for event in await store.events_after(0))
    assert PRIVATE.encode() not in _bytes(tmp_path)
    month = await ledger.Ledger(store, lambda: None, lambda: NOW).month()
    assert month.unknown == 0
    assert await _rows(store, "spending") == 1
    assert await _rows(store, "audit_log") > 0


async def test_all_or_nothing(store: state_store.StateStore, tmp_path: Path) -> None:
    """One job that is still running, or unknown, and nothing is deleted."""
    over, _ = await _finished(store, None)
    running, _ = await start(store)
    with pytest.raises(retention.RetentionError, match="still running"):
        await retention.forget(store, [over.id, running.id], tmp_path)
    with pytest.raises(state_store.RecordNotFoundError):
        await retention.forget(store, [over.id, uuid4()], tmp_path)
    assert len(await store.list_tasks()) == 2
    assert not retention.can_be_forgotten(make_task())


async def test_files_elsewhere_are_not_touched(
    store: state_store.StateStore, tmp_path: Path
) -> None:
    """A path in the database is data. Only Voi's own report folder is cleaned."""
    reports, outside = tmp_path / "reports", tmp_path / "mine.md"
    reports.mkdir()
    outside.write_text("mine")
    task, _ = await _finished(store, reports / ".." / "mine.md")
    done = await retention.forget(store, [task.id], reports)
    assert len(done.left_behind) == 1
    assert outside.read_text() == "mine"


async def test_results_and_remembered_answers_go_too(
    store: state_store.StateStore, tmp_path: Path
) -> None:
    """Files made for a job without a folder, and answers that name it.

    A link among the results is removed as a link. What it points at stays.
    """
    reports, results = tmp_path / "reports", tmp_path / "results"
    reports.mkdir()
    task, attempt_id = await _finished(store, None)
    made = results / str(attempt_id)
    made.mkdir(parents=True)
    (made / "summary.csv").write_text(PRIVATE)
    mine = tmp_path / "mine"
    mine.mkdir()
    (results / str(uuid4())).symlink_to(mine)
    async with store.transaction("test", uuid4()) as tx:
        for name, text in (("a", str(task.id)), ("b", "another job")):
            await tx.connection.execute(
                "INSERT INTO processed_commands VALUES (?, 'h', ?, 'now')",
                (name, f'{{"affected": ["{text}"]}}'),
            )

    done = await retention.forget(store, [task.id], reports)

    assert done.left_behind == ()
    assert not made.exists()
    assert mine.exists()
    assert await _rows(store, "processed_commands") == 1


async def test_a_reader_in_the_way_is_reported(
    store: state_store.StateStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When SQLite cannot empty its side file now, the answer says so."""

    async def busy() -> bool:
        """Be blocked by a reader."""
        return False

    monkeypatch.setattr(store, "shrink_log", busy)
    task, _ = await _finished(store, None)
    done = await retention.forget(store, [task.id], tmp_path)
    assert done.side_file_kept
    assert await state_store.StateStore.shrink_log(store) is True  # Nobody reads now.
