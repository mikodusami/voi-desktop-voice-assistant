"""Tests for :mod:`voi.runtime.wake` without starting the real app."""

import platform
from pathlib import Path

import pytest

from voi.runtime import wake


def test_finding_the_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """It must be built, and macOS must be new enough."""
    monkeypatch.setattr(platform, "mac_ver", lambda: ("26.1", ("", "", ""), ""))
    with pytest.raises(wake.WakeError, match="not built"):
        wake.find_app(tmp_path)
    program = tmp_path / "macos/build/Voi.app/Contents/MacOS/Voi"
    program.parent.mkdir(parents=True)
    program.touch()
    assert wake.find_app(tmp_path) == tmp_path / "macos/build/Voi.app"
    for old in ("15.4", ""):
        monkeypatch.setattr(platform, "mac_ver", lambda old=old: (old, (), ""))
        with pytest.raises(wake.WakeError, match="macOS 26"):
            wake.find_app(tmp_path)


@pytest.mark.asyncio
async def test_starting_the_app(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It starts in the background, and a failure is explained."""
    notes = tmp_path / "notes"
    program = tmp_path / "open"
    program.write_text(f'#!/bin/sh\necho "$@" > "{notes}"\n')
    program.chmod(0o755)
    monkeypatch.setattr(wake, "_OPEN", str(program))
    await wake.start_app(Path("/Voi.app"), Path("/voi.sock"))
    assert notes.read_text() == "-g -n /Voi.app --args --socket /voi.sock\n"
    for broken in ("/usr/bin/false", str(tmp_path / "gone")):
        monkeypatch.setattr(wake, "_OPEN", broken)
        with pytest.raises(wake.WakeError, match="could not be started"):
            await wake.start_app(Path("/Voi.app"), Path("/voi.sock"))


def test_socket_lives_in_the_private_folder() -> None:
    """Tasks cannot reach it there (D-047)."""
    assert wake.socket_path(Path("/Users/x")).parent.name == "Voi"
