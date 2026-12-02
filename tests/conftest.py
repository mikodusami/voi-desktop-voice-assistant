"""Settings that apply to every test."""

import os
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
import pytest_asyncio
from store_builders import NOW

from voi.memory.state_store import StateStore


def pytest_runtest_setup(item: pytest.Item) -> None:
    """Keep the wallet shut.

    A marker filter once let a paid test slip through. This does not care about filters:
    no ``VOI_SPEND_MONEY=yes``, no paid test.
    """
    if item.get_closest_marker("real_provider") and (
        os.environ.get("VOI_SPEND_MONEY") != "yes"
    ):
        pytest.skip("this test costs money; the developer must approve it first")


@pytest.fixture(autouse=True)
def _isolated_home(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Give every test an empty home folder, so the real one is never touched."""
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(home))
    assert Path.home() == home


@pytest_asyncio.fixture
async def store(tmp_path: Path) -> AsyncIterator[StateStore]:
    """Yield an open store with a fixed clock."""
    opened = await StateStore.open(tmp_path / "voi.sqlite3", clock=lambda: NOW)
    yield opened
    await opened.close()
