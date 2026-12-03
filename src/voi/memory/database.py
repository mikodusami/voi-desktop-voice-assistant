"""SQLite connections and schema migrations.

Every connection uses WAL, enforced foreign keys, ``synchronous=FULL`` and a
5-second busy timeout (``docs/LLD.md`` section 9). Connections are in
autocommit mode, so a transaction exists only where code begins one.

:requirements: R11, R16; property P11.
"""

import asyncio
import os
import sqlite3
from collections.abc import Iterator
from importlib import resources
from pathlib import Path
from typing import Final

import aiosqlite

__all__ = [
    "SCHEMA_VERSION",
    "DatabaseError",
    "default_database_path",
    "migrate",
    "open_connection",
]

SCHEMA_VERSION: Final[int] = 5
"""The schema version this code reads and writes."""

_PRAGMAS: Final[tuple[str, ...]] = (
    "PRAGMA busy_timeout = 5000",
    "PRAGMA journal_mode = WAL",
    "PRAGMA foreign_keys = ON",
    "PRAGMA synchronous = FULL",
)


_BUSY_SECONDS: Final[float] = 5.0
"""How long startup waits for another program to let go of the database."""


class DatabaseError(Exception):
    """The database cannot be used. Startup must stop (fail closed)."""


def default_database_path(home: Path) -> Path:
    """Return the standard database location under ``home`` (comp9 section 13).

    :param home: The user's home directory.
    :returns: The path. Nothing is created.
    """
    return home / "Library" / "Application Support" / "Voi" / "voi.sqlite3"


async def open_connection(
    path: Path, *, read_only: bool = False
) -> aiosqlite.Connection:
    """Open and configure one connection.

    :param path: Database file, created if missing (unless ``read_only``).
    :param read_only: Open the file for reading only, and refuse writes on this
        connection. The file must exist already.
    :returns: The connection. The caller must close it.
    :raises DatabaseError: If the file cannot be opened or is not a database.

    :side effects: Creates missing parent directories with mode ``0700`` and a
        missing database file with mode ``0600``. SQLite gives its ``-wal`` and
        ``-shm`` files the same mode as the database.
    """
    connection: aiosqlite.Connection | None = None
    try:
        if read_only:
            os.close(os.open(path, os.O_RDONLY | os.O_CLOEXEC))
            connection = await aiosqlite.connect(
                _read_only_address(path),
                isolation_level=None,
                uri=True,
            )
        else:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            os.close(os.open(path, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600))
            connection = await aiosqlite.connect(path, isolation_level=None)
        for pragma in _PRAGMAS:
            await _execute_patiently(connection, pragma)
        if read_only:
            await connection.execute("PRAGMA query_only = ON")
    except (OSError, aiosqlite.Error) as error:
        if connection is not None:
            await connection.close()
        raise DatabaseError(f"cannot open database {path}") from error
    except BaseException:
        if connection is not None:
            await connection.close()
        raise
    return connection


def _read_only_address(path: Path) -> str:
    """Return the address that makes SQLite open a file for reading only."""
    return f"{Path(os.path.abspath(path)).as_uri()}?mode=ro"


async def _execute_patiently(connection: aiosqlite.Connection, sql: str) -> None:
    """Run a statement, retrying for five seconds while the database is busy.

    SQLite normally does this waiting itself (``busy_timeout``). Switching a brand
    new database to WAL is the exception: if two programs do it at once, the loser
    is thrown out on the spot. So we knock again, politely.
    """
    deadline = asyncio.get_running_loop().time() + _BUSY_SECONDS
    while True:
        try:
            await connection.execute(sql)
            return
        except aiosqlite.OperationalError as error:
            if (
                error.sqlite_errorcode != sqlite3.SQLITE_BUSY
                or asyncio.get_running_loop().time() >= deadline
            ):
                raise
        await asyncio.sleep(0.02)


async def migrate(connection: aiosqlite.Connection) -> None:
    """Bring the schema up to :data:`SCHEMA_VERSION`.

    Each migration and its version number commit together, so a failure leaves
    the previous version intact.

    :param connection: A writable connection with no open transaction.
    :raises DatabaseError: If a migration fails, or if the database was written
        by a newer Voi, which this code must not modify.
    """
    version = await _schema_version(connection)
    if version > SCHEMA_VERSION:
        raise DatabaseError(
            f"database schema {version} is newer than supported {SCHEMA_VERSION}"
        )
    for target in range(version + 1, SCHEMA_VERSION + 1):
        script = _migration_script(target)
        try:
            await connection.execute("BEGIN IMMEDIATE")
            # Look again now that nobody else can write: another Voi may have
            # beaten us to it while we were tying our shoelaces.
            if await _schema_version(connection) < target:
                for statement in _statements(script):
                    await connection.execute(statement)
                await connection.execute(f"PRAGMA user_version = {target}")
            await connection.execute("COMMIT")
        except aiosqlite.Error as error:
            if connection.in_transaction:
                await connection.rollback()
            raise DatabaseError(f"migration {target} failed") from error


def _statements(script: str) -> Iterator[str]:
    """Cut a script into single statements.

    ``executescript`` would be easier, but it commits whatever is open before it
    starts, which would throw away the lock we just took.
    """
    statement = ""
    for piece in script.split(";"):
        statement += f"{piece};"
        if sqlite3.complete_statement(statement):
            yield statement
            statement = ""
    if statement:
        # A leftover comment is harmless. Anything else is broken, and SQLite says so.
        yield statement


async def _schema_version(connection: aiosqlite.Connection) -> int:
    """Return the stored schema version, 0 for a new database.

    :param connection: An open connection.
    :returns: SQLite's ``user_version``.
    """
    async with connection.execute("PRAGMA user_version") as cursor:
        row = await cursor.fetchone()
    return int(row[0]) if row is not None else 0


def _migration_script(version: int) -> str:
    """Return the SQL that upgrades the schema to ``version``.

    :param version: Target schema version.
    :returns: The text of the single ``NNN_*.sql`` file for that version.
    :raises DatabaseError: If there is not exactly one such file.
    """
    folder = resources.files("voi.memory") / "migrations"
    prefix = f"{version:03d}_"
    matches = [item for item in folder.iterdir() if item.name.startswith(prefix)]
    if len(matches) != 1:
        raise DatabaseError(f"expected one migration file for version {version}")
    return matches[0].read_text(encoding="utf-8")
