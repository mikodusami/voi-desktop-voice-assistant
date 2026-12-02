"""Fixtures for tests that use a real SQLite file in a temporary directory."""

from collections.abc import AsyncIterator
from pathlib import Path

import pytest_asyncio
from store_builders import NOW

from voi.memory.state_store import StateStore


@pytest_asyncio.fixture
async def store(tmp_path: Path) -> AsyncIterator[StateStore]:
    """Yield an open store with a fixed clock."""
    opened = await StateStore.open(tmp_path / "voi.sqlite3", clock=lambda: NOW)
    yield opened
    await opened.close()
