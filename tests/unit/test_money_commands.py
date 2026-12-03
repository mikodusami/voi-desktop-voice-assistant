"""Money in the terminal (R14.3, R19.4, R19.5)."""

import asyncio
from pathlib import Path

import pytest
from typer import testing

from voi import config
from voi.cli import app as app_module
from voi.cli import money_commands
from voi.memory import database, ledger, state_store


@pytest.fixture(autouse=True)
def _home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Give every test its own home folder."""
    monkeypatch.setenv("HOME", str(tmp_path.resolve()))


def _run(*words: str, answer: str = "") -> testing.Result:
    """Type a command."""
    return testing.CliRunner().invoke(app_module.app, list(words), input=answer)


def test_changing_the_limit() -> None:
    """Twenty dollars at first, then whatever the user says."""
    assert money_commands.monthly_limit() == 20.0
    assert _run("spending-limit", "$7.5").exit_code == 0
    assert money_commands.monthly_limit() == 7.5
    for rubbish in ("lots", "nan", "1e99"):
        assert _run("spending-limit", rubbish).exit_code != 0
    assert money_commands.monthly_limit() == 7.5
    assert _run("spending-limit", "off", answer="n\n").exit_code == 1
    assert money_commands.monthly_limit() == 7.5
    assert _run("spending-limit", "off", answer="y\n").exit_code == 0
    assert money_commands.monthly_limit() is None
    assert _run("spending-limit", "0").exit_code == 0
    assert money_commands.monthly_limit() == 0.0


def test_showing_the_costs() -> None:
    """An estimate, called an estimate."""

    async def spend() -> None:
        """Write two entries."""
        store = await state_store.StateStore.open(
            database.default_database_path(Path.home())
        )
        book = ledger.Ledger(store, lambda: None)
        await book.record("conversation", ("v",), 5, 1.25)
        await book.reserve("job", None, 1.0)
        await store.close()

    asyncio.run(spend())
    shown = _run("costs").output
    assert "about $1.25" in shown
    assert "Also counted: $1.00" in shown
    assert "Left for background jobs: $17.75" in shown
    assert "estimates" in shown
    _run("spending-limit", "off", answer="y\n")
    assert "no monthly limit" in _run("costs").output


def test_broken_settings_are_said() -> None:
    """Nothing is guessed."""
    path = config.default_config_path(Path.home())
    path.parent.mkdir(parents=True)
    path.write_text("[broken")
    assert _run("costs").exit_code == 1
    assert _run("spending-limit", "5").exit_code == 1
