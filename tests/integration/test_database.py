"""Tests for :mod:`voi.memory.database` (R11, R16, property P11)."""

import asyncio
import sqlite3
import stat
from pathlib import Path
from typing import Any

import aiosqlite
import pytest

from voi.memory import database
from voi.memory.database import (
    SCHEMA_VERSION,
    DatabaseError,
    migrate,
    open_connection,
)

pytestmark = pytest.mark.asyncio


async def _scalar(connection: aiosqlite.Connection, sql: str) -> object:
    """Return the first column of the first row."""
    async with connection.execute(sql) as cursor:
        row = await cursor.fetchone()
    assert row is not None
    return row[0]


async def test_connection_settings_and_permissions(tmp_path: Path) -> None:
    """Durability settings are on, and only the user can read the files."""
    path = tmp_path / "Voi" / "voi.sqlite3"
    connection = await open_connection(path)
    try:
        await migrate(connection)
        assert await _scalar(connection, "PRAGMA journal_mode") == "wal"
        assert await _scalar(connection, "PRAGMA foreign_keys") == 1
        assert await _scalar(connection, "PRAGMA synchronous") == 2
        assert await _scalar(connection, "PRAGMA busy_timeout") == 5000
        modes = {
            item.name: stat.S_IMODE(item.stat().st_mode)
            for item in path.parent.iterdir()
        }
    finally:
        await connection.close()

    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert "voi.sqlite3-wal" in modes
    assert set(modes.values()) == {0o600}


async def test_read_only_connection_refuses_writes(tmp_path: Path) -> None:
    """The reader can never change state, and never creates a database either."""
    with pytest.raises(DatabaseError):
        await open_connection(tmp_path / "db", read_only=True)
    assert not (tmp_path / "db").exists()
    await (await open_connection(tmp_path / "db")).close()
    connection = await open_connection(tmp_path / "db", read_only=True)
    try:
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            await connection.execute("CREATE TABLE t (x)")
    finally:
        await connection.close()


async def test_migrate_is_idempotent(tmp_path: Path) -> None:
    """Migrating an up-to-date database does nothing."""
    connection = await open_connection(tmp_path / "db")
    try:
        await migrate(connection)
        await migrate(connection)
        assert await _scalar(connection, "PRAGMA user_version") == SCHEMA_VERSION
    finally:
        await connection.close()


async def test_failed_migration_leaves_nothing_behind(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A migration that fails halfway rolls back its tables and version."""
    monkeypatch.setattr(
        database, "_migration_script", lambda _v: "CREATE TABLE a (x); BROKEN;"
    )
    connection = await open_connection(tmp_path / "db")
    try:
        with pytest.raises(DatabaseError, match="migration 1 failed"):
            await migrate(connection)
        assert not connection.in_transaction
        assert await _scalar(connection, "PRAGMA user_version") == 0
        assert await _scalar(connection, "SELECT count(*) FROM sqlite_schema") == 0
    finally:
        await connection.close()


async def test_two_starting_programs_do_not_trip_over_each_other(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Another Voi upgrades the database just after we looked at its version."""
    first = await open_connection(tmp_path / "db")
    second = await open_connection(tmp_path / "db")
    real = database._schema_version
    looks = 0

    async def stale(connection: aiosqlite.Connection) -> int:
        """Answer 0 once, as if we looked before the other program finished."""
        nonlocal looks
        looks += 1
        return 0 if looks == 1 else await real(connection)

    try:
        await migrate(first)
        monkeypatch.setattr(database, "_schema_version", stale)
        await migrate(second)
        assert not second.in_transaction
        assert await _scalar(second, "PRAGMA user_version") == SCHEMA_VERSION
    finally:
        await first.close()
        await second.close()


@pytest.mark.parametrize(
    ("code", "patience", "survives"),
    [
        (sqlite3.SQLITE_BUSY, 5.0, True),
        (sqlite3.SQLITE_BUSY, 0.0, False),
        (sqlite3.SQLITE_FULL, 5.0, False),
    ],
    ids=["busy", "busy-forever", "other-error"],
)
async def test_startup_waits_for_a_busy_database_only(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    code: int,
    patience: float,
    survives: bool,
) -> None:
    """Busy is worth another knock. A full disk is not."""
    real = aiosqlite.Connection.execute
    refusals = 0

    def execute(connection: aiosqlite.Connection, sql: str, *args: Any) -> Any:
        """Refuse the WAL switch once, as SQLite does."""
        nonlocal refusals
        if "journal_mode" in sql and not refusals:
            refusals += 1
            error = sqlite3.OperationalError("refused")
            error.sqlite_errorcode = code
            raise error
        return real(connection, sql, *args)

    monkeypatch.setattr(database, "_BUSY_SECONDS", patience)
    monkeypatch.setattr(aiosqlite.Connection, "execute", execute)
    if survives:
        connection = await open_connection(tmp_path / "db")
        assert await _scalar(connection, "PRAGMA journal_mode") == "wal"
        await connection.close()
    else:
        with pytest.raises(DatabaseError, match="cannot open"):
            await open_connection(tmp_path / "db")
    assert refusals == 1


async def test_newer_schema_is_refused(tmp_path: Path) -> None:
    """An older Voi must not modify a newer database."""
    connection = await open_connection(tmp_path / "db")
    try:
        await connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
        with pytest.raises(DatabaseError, match="newer"):
            await migrate(connection)
    finally:
        await connection.close()


async def test_missing_migration_file_is_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A packaging mistake stops startup instead of skipping a version."""
    monkeypatch.setattr(database, "SCHEMA_VERSION", 999)
    connection = await open_connection(tmp_path / "db")
    try:
        with pytest.raises(DatabaseError, match="expected one migration file"):
            await migrate(connection)
    finally:
        await connection.close()


async def test_cancelled_open_closes_the_connection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cancelling startup does not leave a connection thread running."""
    closed: list[aiosqlite.Connection] = []
    real_close = aiosqlite.Connection.close

    async def close(connection: aiosqlite.Connection) -> None:
        """Record the close, then perform it."""
        closed.append(connection)
        await real_close(connection)

    def cancelled(*_args: object) -> None:
        """Behave as if the caller was cancelled during the first PRAGMA."""
        raise asyncio.CancelledError

    monkeypatch.setattr(aiosqlite.Connection, "close", close)
    monkeypatch.setattr(aiosqlite.Connection, "execute", cancelled)

    with pytest.raises(asyncio.CancelledError):
        await open_connection(tmp_path / "db")
    assert len(closed) == 1


@pytest.mark.parametrize("kind", ["corrupt", "directory", "parent-is-file"])
async def test_unusable_path_fails_closed(tmp_path: Path, kind: str) -> None:
    """A path that cannot be a database raises ``DatabaseError``."""
    path = tmp_path / "db"
    if kind == "directory":
        path.mkdir()
    else:
        path.write_bytes(b"not a database" * 100)
    if kind == "parent-is-file":
        path = path / "voi.sqlite3"

    with pytest.raises(DatabaseError, match="cannot open"):
        await open_connection(path)


async def test_frequent_questions_use_an_index(tmp_path: Path) -> None:
    """No reading whole tables and no sorting, however long the history gets."""
    connection = await open_connection(tmp_path / "db")
    try:
        await migrate(connection)
        for question in (
            "SELECT record_json FROM tasks ORDER BY created_at DESC, id LIMIT 5",
            "SELECT record_json FROM tasks WHERE active_attempt_id IS NOT NULL"
            " ORDER BY created_at, rowid",
            "SELECT record_json FROM tasks"
            " WHERE status NOT IN ('failed', 'completed', 'cancelled')"
            " ORDER BY created_at, rowid",
            "SELECT record_json FROM confirmations"
            " WHERE open = 1 AND open = ? ORDER BY rowid",
            "UPDATE confirmations SET open = 0 WHERE open = 1 AND task_id = ?",
            "SELECT count(*) FROM audit_log"
            " WHERE task_id = ? AND decision = 'allow' AND action = 'operation'",
            "SELECT sum(coalesce(cost, reserved)) FROM spending WHERE month = ?",
            "SELECT models, cost FROM spending WHERE task_id = ? ORDER BY started_at",
        ):
            async with connection.execute(
                f"EXPLAIN QUERY PLAN {question}", ("x",) * question.count("?")
            ) as rows:
                plan = " ".join([str(row[3]) async for row in rows])
            assert "INDEX" in plan, question
            assert "TEMP B-TREE" not in plan, question
    finally:
        await connection.close()
