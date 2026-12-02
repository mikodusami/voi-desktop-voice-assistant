"""Tests for :mod:`voi.memory.database` (R11, R16, property P11)."""

import asyncio
import sqlite3
import stat
from pathlib import Path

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
    """The reader can never change state."""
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
