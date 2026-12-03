"""Money in the terminal (R14.3, R19.4, R19.5)."""

import asyncio
from pathlib import Path
from typing import Any

import pytest
from typer import testing

from voi import config
from voi.cli import app as app_module
from voi.cli import money_commands, settings_file
from voi.memory import database, ledger, state_store
from voi.security import files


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
    for rubbish in ("lots", "nan", "inf", "1e99", "100001"):
        refused = _run("spending-limit", rubbish)
        assert (refused.exit_code, "give an amount" in refused.output) == (2, True)
    assert _run("spending-limit", "--", "-5").exit_code == 2
    assert money_commands.monthly_limit() == 7.5
    assert _run("spending-limit", "off", answer="n\n").exit_code == 1
    assert money_commands.monthly_limit() == 7.5
    assert _run("spending-limit", "off", answer="y\n").exit_code == 0
    assert money_commands.monthly_limit() is None
    assert _run("spending-limit", "0").exit_code == 0
    assert money_commands.monthly_limit() == 0.0


def test_the_limit_is_saved_in_one_step(monkeypatch: pytest.MonkeyPatch) -> None:
    """With the limit off, a new amount and "on" arrive together or not at all."""
    _run("spending-limit", "off", answer="y\n")
    writes: list[str] = []
    real = files.write_file

    def write(path: str, *args: Any, **options: Any) -> str:
        """Count."""
        writes.append(path)
        return real(path, *args, **options)

    monkeypatch.setattr(settings_file, "write_file", write)
    assert _run("spending-limit", "30").exit_code == 0
    assert len(writes) == 1
    assert money_commands.monthly_limit() == 30.0


def test_an_unchanged_file_is_not_read_again(monkeypatch: pytest.MonkeyPatch) -> None:
    """The panel asks often. Every edit is still noticed, by Voi or by hand."""
    _run("spending-limit", "30")
    reads: list[Path] = []
    real = config.load_settings

    def load(path: Path) -> config.VoiSettings:
        """Count."""
        reads.append(path)
        return real(path)

    monkeypatch.setattr(config, "load_settings", load)
    assert [money_commands.monthly_limit() for _ in range(5)] == [30.0] * 5
    assert len(reads) <= 1
    path = config.default_config_path(Path.home())
    path.write_text(path.read_text().replace("30.0", "31.0"))
    assert money_commands.monthly_limit() == 31.0
    path.write_text("[broken")
    for _ in range(2):
        with pytest.raises(config.ConfigError):
            money_commands.monthly_limit()
    path.unlink()
    assert money_commands.monthly_limit() == 20.0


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
