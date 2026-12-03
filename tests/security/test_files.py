"""Adversarial tests for :mod:`voi.security.files` (R07.1, R10.4, P06)."""

import os
import stat
import threading
from pathlib import Path

import pytest

from voi.security import files
from voi.security.files import (
    FileAccessError,
    FileChangedError,
    content_hash,
    is_protected,
    list_directory,
    read_file,
    write_file,
)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """Return a real folder, reached without symbolic links."""
    return tmp_path.resolve()


def test_write_then_read(root: Path) -> None:
    """A new file is written whole and leaves no temporary file."""
    path = root / "a.txt"
    digest = write_file(str(path), b"one", expected=None)

    assert (read_file(str(path)), digest) == (b"one", content_hash(b"one"))
    path.chmod(0o750)
    write_file(str(path), b"two", expected=digest)
    assert path.read_bytes() == b"two"
    assert path.stat().st_mode & 0o777 == 0o750
    assert list_directory(str(root)) == ("a.txt",)


def test_write_never_overwrites_unexpected_content(root: Path) -> None:
    """Human edits, deletions and existing files are all respected."""
    path = root / "a.txt"
    path.write_bytes(b"human")

    for expected in (None, content_hash(b"old")):
        with pytest.raises(FileChangedError):
            write_file(str(path), b"voi", expected=expected)
    assert path.read_bytes() == b"human"
    with pytest.raises(FileChangedError, match="no longer exists"):
        write_file(str(root / "gone"), b"voi", expected=content_hash(b""))
    assert os.listdir(root) == ["a.txt"]


@pytest.mark.parametrize("where", ["file", "folder", "ancestor"])
def test_symbolic_links_are_never_followed(root: Path, where: str) -> None:
    """A link anywhere in the path is refused for reading, listing and writing."""
    outside = root / "outside"
    (outside / "sub").mkdir(parents=True)
    (outside / "secret").write_bytes(b"secret")
    (outside / "sub" / "secret").write_bytes(b"secret")
    inside = root / "inside"
    inside.mkdir()
    if where == "file":
        (inside / "link").symlink_to(outside / "secret")
        path = inside / "link"
    else:
        (inside / "link").symlink_to(outside)
        path = inside / "link" / ("secret" if where == "folder" else "sub/secret")

    with pytest.raises(FileAccessError):
        read_file(str(path))
    with pytest.raises(FileAccessError):
        write_file(str(path), b"x", expected=None)
    with pytest.raises(FileAccessError):
        write_file(str(path), b"x", expected=content_hash(b"secret"))
    if where != "file":
        with pytest.raises(FileAccessError):
            list_directory(str(path.parent))
    assert (outside / "secret").read_bytes() == b"secret"


def test_hard_link_to_outside_is_refused(root: Path) -> None:
    """A second name for a file elsewhere must not expose or change it."""
    (root / "secret").write_bytes(b"secret")
    os.link(root / "secret", root / "innocent")

    with pytest.raises(FileAccessError, match="hard link"):
        read_file(str(root / "innocent"))
    with pytest.raises(FileAccessError, match="hard link"):
        write_file(str(root / "innocent"), b"x", expected=content_hash(b"secret"))


def test_swapping_a_folder_for_a_link_never_leaks(root: Path) -> None:
    """An attacker swapping paths during thousands of reads gets nothing out."""
    (root / "outside").mkdir()
    (root / "outside" / "f").write_bytes(b"SECRET")
    (root / "real").mkdir()
    (root / "real" / "f").write_bytes(b"fine")
    (root / "link").symlink_to(root / "outside")
    target = root / "real"
    stop = threading.Event()

    def swap() -> None:
        """Exchange the folder and the link as fast as possible."""
        while not stop.is_set():
            os.rename(target, root / "parked")
            os.rename(root / "link", target)
            os.rename(target, root / "link")
            os.rename(root / "parked", target)

    attacker = threading.Thread(target=swap)
    attacker.start()
    seen: set[bytes] = set()
    try:
        for _ in range(5000):
            try:
                seen.add(read_file(str(target / "f")))
            except FileAccessError:
                continue
    finally:
        stop.set()
        attacker.join()
    assert seen <= {b"fine"}


@pytest.mark.parametrize(
    "name",
    [
        ".env",
        ".ENV",
        ".env.local",
        "server.pem",
        "Server.PEM",
        "id_rsa",
        "id_ed25519.pub",
        ".ssh",
        ".git",
        ".GIT",
        ".aws",
        "credentials.json",
        ".zshrc",
        ".bash_profile",
        ".envrc",
        ".gitconfig",
        ".pgpass",
        "voi.sqlite3",
        "VOI.sqlite3-wal",
        ".netrc",
        ".e\u200bnv",
        "\uff0eenv",
        ".\u017fsh",
    ],
    ids=ascii,
)
def test_credential_locations_are_refused(root: Path, name: str) -> None:
    """Protected names are refused as a file, as a folder and in listings."""
    assert is_protected(f"/project/{name}/deep/file")
    with pytest.raises(FileAccessError, match="protected"):
        read_file(str(root / name))
    with pytest.raises(FileAccessError, match="protected"):
        write_file(str(root / name / "x"), b"", expected=None)
    (root / name).touch()
    assert list_directory(str(root)) == ()


@pytest.mark.parametrize("name", ["environment.py", ".env.example", "keyboard", "git"])
def test_ordinary_names_are_not_protected(name: str) -> None:
    """Similar but harmless names still work."""
    assert not is_protected(f"/project/{name}")


@pytest.mark.parametrize(
    "path",
    ["", "a", "/", "//a", "/a/../b", "/a/", "/a/./b", "/a\nb", "/a\0b"],
    ids=repr,
)
def test_unusual_paths_are_refused(path: str) -> None:
    """Anything but a plain absolute path is refused."""
    for call in (read_file, list_directory):
        with pytest.raises(FileAccessError):
            call(path)


def test_special_and_missing_files_are_refused(root: Path) -> None:
    """Pipes do not block, folders are not files, and absence is reported."""
    os.mkfifo(root / "pipe")
    (root / "folder").mkdir()
    for name in ("pipe", "folder", "missing", "missing/deep"):
        with pytest.raises(FileAccessError):
            read_file(str(root / name))


def test_size_limits(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Content over the limit is neither read nor written."""
    monkeypatch.setattr(files, "MAX_FILE_BYTES", 4)
    (root / "big").write_bytes(b"12345")
    with pytest.raises(FileAccessError, match="too large"):
        read_file(str(root / "big"))
    with pytest.raises(FileAccessError, match="too large"):
        write_file(str(root / "new"), b"12345", expected=None)
    write_file(str(root / "new"), b"1234", expected=None)


def test_failed_write_changes_nothing(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If the last step fails, the old file stays and no debris is left."""
    path = root / "a.txt"
    path.write_bytes(b"old")

    def broken(*_args: object, **_kwargs: object) -> None:
        """Fail as a full disk would."""
        raise OSError("disk")

    monkeypatch.setattr(os, "replace", broken)
    with pytest.raises(FileAccessError, match="could not be written"):
        write_file(str(path), b"new", expected=content_hash(b"old"))
    assert path.read_bytes() == b"old"
    assert os.listdir(root) == ["a.txt"]


@pytest.mark.parametrize("folder", ["Voi", "VOI", "v\u200boi"], ids=ascii)
def test_tasks_cannot_touch_voi_itself(root: Path, folder: str) -> None:
    """Voi's own folder is off limits; a project that is called Voi is fine."""
    own = root / "Application Support" / folder
    own.mkdir(parents=True)
    (own / "config.toml").write_bytes(b"old")

    for call in (read_file, list_directory):
        with pytest.raises(FileAccessError, match="protected"):
            call(str(own / "config.toml"))
    with pytest.raises(FileAccessError, match="protected"):
        list_directory(str(own))
    with pytest.raises(FileAccessError, match="protected"):
        write_file(str(own / "config.toml"), b"x", expected=content_hash(b"old"))
    assert (own / "config.toml").read_bytes() == b"old"
    assert not is_protected("/Projects/Voi/config.toml")


def test_settings_exception_is_narrow(root: Path) -> None:
    """Voi's settings code may enter its folder, but not its database or secrets."""
    own = root / "Application Support" / "Voi"
    own.mkdir(parents=True)
    path = str(own / "config.toml")

    write_file(path, b"a", expected=None, allow_voi_folder=True)
    assert read_file(path, allow_voi_folder=True) == b"a"
    for name in ("voi.sqlite3", ".env"):
        with pytest.raises(FileAccessError, match="protected"):
            write_file(str(own / name), b"", expected=None, allow_voi_folder=True)


def test_temporary_name_clash_leaves_the_other_file_alone(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If somebody already owns that name, it is not ours to delete."""
    monkeypatch.setattr("voi.security.files.secrets.token_hex", lambda _n: "same")
    (root / ".voi-same.tmp").write_bytes(b"not ours")

    with pytest.raises(FileAccessError, match="could not be written") as raised:
        write_file(str(root / "a.txt"), b"x", expected=None)

    assert not isinstance(raised.value, FileChangedError)
    assert (root / ".voi-same.tmp").read_bytes() == b"not ours"
    assert not (root / "a.txt").exists()


def test_failed_clean_up_is_a_voi_error(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A temporary file that will not go away is reported, not leaked raw."""

    def broken(*_args: object, **_kwargs: object) -> None:
        """Fail as a broken disk would."""
        raise PermissionError("disk")

    monkeypatch.setattr(os, "unlink", broken)
    with pytest.raises(FileAccessError, match="temporary"):
        write_file(str(root / "a.txt"), b"x", expected=None)


def test_failed_close_does_not_lose_the_content(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """We have already read everything, so a grumpy close changes nothing."""
    (root / "a.txt").write_bytes(b"fine")
    real = os.close

    def grumpy(descriptor: int) -> None:
        """Close, then complain about it."""
        real(descriptor)
        raise OSError("disk")

    with monkeypatch.context() as patch:
        patch.setattr(os, "close", grumpy)
        assert read_file(str(root / "a.txt")) == b"fine"


def test_copies_are_private_twins(root: Path) -> None:
    """Same content, private permissions, and neither notices changes to the other."""
    source = root / "a"
    source.write_bytes(b"x" * 100_000)
    source.chmod(0o444)
    os.chflags(source, stat.UF_IMMUTABLE)
    try:
        assert files.copy_file(str(source), str(root / "b")) == 100_000
    finally:
        os.chflags(source, 0)
    copied = (root / "b").stat()
    assert (stat.S_IMODE(copied.st_mode), copied.st_flags) == (0o600, 0)
    (root / "b").write_bytes(b"new")
    assert source.read_bytes() == b"x" * 100_000
    with pytest.raises(files.FileAccessError):
        files.copy_file(str(source), str(root / "b"))


def test_copying_without_clones(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Another disk cannot clone, so the content is copied the ordinary way."""
    monkeypatch.setattr(files, "_clone", lambda *_: False)
    (root / "a").write_bytes(b"hello")
    assert files.copy_file(str(root / "a"), str(root / "b")) == 5
    assert (root / "b").read_bytes() == b"hello"
    assert stat.S_IMODE((root / "b").stat().st_mode) == 0o600
    with pytest.raises(files.FileAccessError, match="could not be written"):
        files.copy_file(str(root / "a"), str(root / "b"))
    monkeypatch.setattr(files, "MAX_FILE_BYTES", 4)
    with pytest.raises(files.FileAccessError, match="too large"):
        files.copy_file(str(root / "a"), str(root / "c"))


def test_copying_refuses_what_reading_refuses(root: Path) -> None:
    """Links, hard links, secrets, folders and things that are not there."""
    (root / "real").write_text("SECRET")
    (root / "link").symlink_to(root / "real")
    (root / "twin").write_text("x")
    os.link(root / "twin", root / "twin2")
    (root / ".env").write_text("SECRET")
    (root / "sub").mkdir()
    for name in ("link", "twin", ".env", "sub", "gone"):
        with pytest.raises(files.FileAccessError):
            files.copy_file(str(root / name), str(root / "new"))
        assert not (root / "new").exists()


def test_new_files_follow_the_umask(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Somebody who keeps new files private gets private files from Voi too."""
    for mask, mode in ((0o077, 0o600), (0o022, 0o644)):
        monkeypatch.setattr(files, "_UMASK", mask)
        files.write_file(str(root / f"{mask}"), b"", expected=None)
        assert stat.S_IMODE((root / f"{mask}").stat().st_mode) == mode


def test_scanning_tells_folders_from_links(root: Path) -> None:
    """A link to a folder is not a folder, and secrets are counted, not hidden."""
    (root / "sub").mkdir()
    (root / "link").symlink_to(root / "sub")
    (root / ".env").touch()
    found = files.scan_directory(str(root))
    assert found == ((".env", False), ("link", False), ("sub", True))
    with pytest.raises(files.FileAccessError):
        files.scan_directory(str(root / "link"))


def test_the_true_spelling(root: Path) -> None:
    """A Mac's disk ignores case. The true spelling is the one on the disk."""
    (root / "Project").mkdir()
    (root / "Project" / "Notes.md").write_text("x")
    (root / "link").symlink_to(root / "Project")
    real = os.path.realpath(root)
    for spelled in (f"{real}/project", f"{real.upper()}/PROJECT", f"{real}/link"):
        assert files.true_path(spelled) == f"{real}/Project"
    assert files.true_path(f"{real}/project/notes.MD") == f"{real}/Project/Notes.md"
    assert files.true_path(f"{real}/gone/Away") == f"{real}/gone/Away"


def test_a_folder_that_cannot_be_read_is_said(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Listing a folder the Mac will not show is a refusal, not a crash."""
    (root / "a").touch()

    def refuse(_where: object) -> None:
        """Be a folder without permission to read."""
        raise PermissionError("no")

    monkeypatch.setattr(os, "scandir", refuse)
    with pytest.raises(files.FileAccessError, match="could not be read"):
        files.list_directory(str(root))
