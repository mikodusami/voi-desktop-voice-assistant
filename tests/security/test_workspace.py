"""Attacks on the photocopier (:mod:`voi.agents.workspace`; R13.2, R13.3)."""

import asyncio
import os
from pathlib import Path

import pytest

from voi.agents import workspace
from voi.orchestration import executor
from voi.runtime import quota
from voi.security import files


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Return an empty project in a place without links."""
    made = tmp_path.resolve() / "project"
    made.mkdir()
    return made


@pytest.fixture
def copy(project: Path) -> Path:
    """Return the empty folder that receives the copy."""
    made = project.parent / "copy"
    made.mkdir()
    return made


def _names(folder: Path) -> list[str]:
    """Return every file in a folder, relative to it."""
    return sorted(str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file())


def test_code_is_copied_and_secrets_are_not(project: Path, copy: Path) -> None:
    """Everything useful arrives. Nothing private, linked or downloaded does."""
    (project / "src").mkdir()
    (project / "src" / "a.py").write_text("print('hi')")
    (project / "README.md").write_text("hello")
    for name in (".git", "node_modules", ".ssh", "src/.aws"):
        (project / name).mkdir()
        (project / name / "file").write_text("SECRET")
    for name in (".env", ".ENV.local", "server.pem", "src/id_rsa", "credentials.json"):
        (project / name).write_text("SECRET")
    outside = project.parent / "outside"
    outside.mkdir()
    (outside / "s").write_text("SECRET")
    (project / "file-link").symlink_to(outside / "s")
    (project / "folder-link").symlink_to(outside)
    os.link(outside / "s", project / "hard-link")
    os.mkfifo(project / "pipe")

    report = workspace.copy_folder(str(project), str(copy))

    assert _names(copy) == ["README.md", "src/a.py"]
    assert (copy / "src" / "a.py").read_text() == "print('hi')"
    assert (report.copied, report.left_out, report.size) == (2, 13, 16)


def test_case_does_not_hide_anything(project: Path, copy: Path) -> None:
    """``Node_Modules`` is the same folder to a Mac, so it is skipped too."""
    for name in ("Node_Modules", "VENV", ".Git"):
        (project / name).mkdir()
        (project / name / "x").touch()
    (project / "a").touch()
    report = workspace.copy_folder(str(project), str(copy))
    assert (_names(copy), report.left_out) == (["a"], 3)


def test_limits(project: Path, copy: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Too many files, too many bytes or too deep: refused, not half done."""
    (project / "a").write_text("12345")
    (project / "b").write_text("12345")
    (project / "deep" / "er").mkdir(parents=True)
    for name, value, words in (
        ("MAX_FILES", 1, "too big"),
        ("MAX_TOTAL_BYTES", 9, "too big"),
        ("_MAX_DEPTH", 1, "deeply"),
    ):
        target = copy / name
        target.mkdir()
        with monkeypatch.context() as patch:
            patch.setattr(workspace, name, value)
            with pytest.raises(workspace.WorkspaceError, match=words):
                workspace.copy_folder(str(project), str(target))


def test_folder_swapped_for_a_link(
    project: Path, copy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A folder that turns into a link after we looked at it leads nowhere."""
    outside = project.parent / "outside"
    outside.mkdir()
    (outside / "s").write_text("SECRET")
    (project / "sub").mkdir()
    real = files.scan_directory

    def swap(path: str) -> tuple[tuple[str, bool], ...]:
        """Report a folder, then replace it."""
        found = real(path)
        if path == str(project):
            (project / "sub").rmdir()
            (project / "sub").symlink_to(outside)
        return found

    monkeypatch.setattr(files, "scan_directory", swap)
    with pytest.raises(workspace.WorkspaceError):
        workspace.copy_folder(str(project), str(copy))
    assert _names(copy) == []


def test_missing_folder(project: Path, copy: Path) -> None:
    """A folder that is not there is explained, not a raw error."""
    with pytest.raises(workspace.WorkspaceError, match="cannot be copied"):
        workspace.copy_folder(str(project / "gone"), str(copy))


def test_a_big_folder_in_part(
    project: Path, copy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What is near the top comes first, and the report says that it is a part."""
    (project / "deep/deeper").mkdir(parents=True)
    (project / "deep/deeper/z").write_text("12345")
    for name in ("a", "b"):
        (project / name).write_text("12345")
    monkeypatch.setattr(workspace, "MAX_TOTAL_BYTES", 10)
    whole = copy.parent / "whole"
    whole.mkdir()
    with pytest.raises(workspace.WorkspaceError, match="too big"):
        workspace.copy_folder(str(project), str(whole))
    report = workspace.copy_folder(str(project), str(copy), in_part=True)
    assert (report.partial, report.copied, report.size) == (True, 2, 10)
    assert (copy / "a").exists()
    assert not (copy / "deep/deeper/z").exists()


def test_measure_roots_deduplicates_nested_roots_and_hardlinks(tmp_path: Path) -> None:
    """Nested roots are deduplicated, symlinks ignored, and hardlinks counted once."""
    root = tmp_path.resolve() / "room"
    sub = root / "work"
    sub.mkdir(parents=True)
    outside = tmp_path.resolve() / "outside"
    outside.mkdir()
    big = outside / "big"
    big.write_bytes(b"z" * (512 * 1024))
    (sub / "link").symlink_to(big)

    data = sub / "a.bin"
    data.write_bytes(b"a" * (32 * 1024))
    os.link(data, sub / "a-hardlink.bin")

    usage = quota.measure_roots((str(root), str(sub)))
    assert usage.exceeded is None
    assert usage.bytes_used >= 32 * 1024
    # Hardlink did not double-count 32 KiB, and symlink did not pull in 512 KiB.
    assert usage.bytes_used < 64 * 1024


@pytest.mark.asyncio
async def test_empty_room_quota_cancels_token_and_cleans_up() -> None:
    """Overflowing a room cancels the job, raises WorkspaceError and deletes it."""
    token = executor.CancellationToken()
    seen_room = ""
    with pytest.raises(workspace.WorkspaceError, match="size limit"):
        async with workspace.empty_room(
            cancellation=token, max_bytes=64 * 1024, poll_seconds=0.02
        ) as place:
            seen_room = place
            blob = Path(place) / "work" / "fill.bin"
            with blob.open("wb") as handle:
                handle.write(b"x" * (256 * 1024))
                handle.flush()
                os.fsync(handle.fileno())
            await asyncio.wait_for(token.wait(), timeout=2.0)

    assert token.is_cancelled
    assert seen_room and not os.access(seen_room, os.F_OK)


@pytest.mark.asyncio
async def test_room_quota_catches_inode_flood(project: Path) -> None:
    """Creating too many files inside a copied room cancels the token and raises."""
    (project / "a.txt").write_text("hi")
    token = executor.CancellationToken()
    with pytest.raises(workspace.WorkspaceError, match="file count limit"):
        async with workspace.room(
            str(project), cancellation=token, max_entries=20, poll_seconds=0.02
        ) as (place, _report):
            for index in range(40):
                (Path(place) / "home" / f"f{index}").touch()
            await asyncio.wait_for(token.wait(), timeout=2.0)

    assert token.is_cancelled
