"""File access that cannot leave an authorised path.

Paths are opened with ``O_NOFOLLOW_ANY``, so macOS itself refuses a symbolic
link in *any* component. The check and the open are one kernel operation, and a
link swapped in at the last moment is refused too. The final component is then
opened relative to the directory that was verified.

Credential locations are always refused, even inside an authorised folder.

These functions do not authorise anything. Call them only after
:meth:`voi.security.engine.PermissionEngine.require` has allowed the same path.

.. warning::

   This protects Voi's own file tools. It does not restrict external programs.

:requirements: R07.1, R10.4, R13.3; property P06.
"""

import contextlib
import hashlib
import os
import secrets
import stat
import unicodedata
from collections.abc import Iterator
from fnmatch import fnmatchcase
from itertools import pairwise
from pathlib import PurePosixPath
from typing import Final

__all__ = [
    "MAX_FILE_BYTES",
    "FileAccessError",
    "FileChangedError",
    "content_hash",
    "delete_file",
    "is_protected",
    "list_directory",
    "read_file",
    "write_file",
]

MAX_FILE_BYTES: Final[int] = 5 * 1024 * 1024
"""Largest file that can be read or written."""

_MAX_ENTRIES: Final[int] = 10_000

_PROTECTED: Final[tuple[str, ...]] = (
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*.keychain",
    "*.keychain-db",
    "id_rsa*",
    "id_dsa*",
    "id_ecdsa*",
    "id_ed25519*",
    ".ssh",
    ".aws",
    ".azure",
    ".gnupg",
    ".kube",
    ".docker",
    ".git",
    ".netrc",
    ".npmrc",
    ".pypirc",
    ".git-credentials",
    "credentials",
    "credentials.*",
    "keychains",
    ".pgpass",
    ".gitconfig",
    ".envrc",
    ".profile",
    ".zshrc",
    ".zshenv",
    ".zprofile",
    ".zlogin",
    ".zlogout",
    ".bashrc",
    ".bash_profile",
    ".bash_login",
    ".bash_logout",
    "voi.sqlite3*",
)
"""Names refused anywhere in a path. ``.git`` is listed because its hooks run
code and its configuration can hold tokens. Shell start-up files run code every
time a terminal opens. ``voi.sqlite3`` holds Voi's permissions and its stop
button, so a task editing it could promote itself."""

_VOI_FOLDER: Final[tuple[str, str]] = ("application support", "voi")
"""Voi's own folder, as two neighbouring names. A project called Voi is fine."""

_ALLOWED: Final[frozenset[str]] = frozenset({".env.example"})


class FileAccessError(Exception):
    """A path may not be used. The message never contains file content."""


class FileChangedError(FileAccessError):
    """The file is not in the state the caller expected, so it was left alone."""


def content_hash(data: bytes) -> str:
    """Return the SHA-256 of ``data`` as 64 hexadecimal characters."""
    return hashlib.sha256(data).hexdigest()


def _plain_names(path: str) -> list[str]:
    """Return a path's names with the usual disguises removed.

    Upper case, lookalike letters and invisible characters all come off here,
    because the Mac's file system treats many of those spellings as equal.
    """
    return [
        unicodedata.normalize(
            "NFKC", "".join(c for c in part if unicodedata.category(c) != "Cf")
        ).casefold()
        for part in PurePosixPath(path).parts
    ]


def is_protected(path: str, *, allow_voi_folder: bool = False) -> bool:
    """Return whether any component of a path names a credential location.

    The comparison ignores case, Unicode compatibility forms and invisible
    characters, because the Mac's file system treats many of those as equal.

    :param path: A path.
    :param allow_voi_folder: Only for Voi's own settings code, never for a task.
        Voi's database and every credential name stay refused.
    :returns: ``True`` if it must never be used.
    """
    names = _plain_names(path)
    if not allow_voi_folder and _VOI_FOLDER in pairwise(names):
        return True
    return any(
        name not in _ALLOWED
        and any(fnmatchcase(name, pattern) for pattern in _PROTECTED)
        for name in names
    )


def _split(path: str, *, allow_voi_folder: bool = False) -> tuple[str, str]:
    """Return a path's directory and final name after checking its form.

    :param path: An absolute path.
    :returns: ``(directory, name)``.
    :raises FileAccessError: If it is not plain and absolute, or is protected.
    """
    parsed = PurePosixPath(path)
    if (
        not path.startswith("/")
        or path.startswith("//")
        or str(parsed) != path
        or ".." in parsed.parts
        or not parsed.name
        or any(unicodedata.category(char) == "Cc" for char in path)
    ):
        raise FileAccessError("the path must be absolute and in normal form")
    if is_protected(path, allow_voi_folder=allow_voi_folder):
        raise FileAccessError("the path is a protected location")
    return str(parsed.parent), parsed.name


@contextlib.contextmanager
def _directory(path: str) -> Iterator[int]:
    """Open a directory without following any symbolic link.

    :param path: An absolute directory path.
    :yields: Its descriptor, closed afterwards.
    :raises FileAccessError: If it is missing or a component is a link.
    """
    try:
        descriptor = os.open(
            path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW_ANY | os.O_CLOEXEC
        )
    except (OSError, ValueError):
        raise FileAccessError("the folder cannot be opened safely") from None
    try:
        yield descriptor
    finally:
        with contextlib.suppress(OSError):
            os.close(descriptor)


def _read_at(directory: int, name: str) -> tuple[bytes, int]:
    """Read a regular file inside an open directory.

    :param directory: The directory's descriptor.
    :param name: A single file name.
    :returns: The content and permission bits.
    :raises FileNotFoundError: If there is no such entry.
    :raises FileAccessError: If it is not an ordinary file with one name, or is
        too large.
    """
    try:
        descriptor = os.open(
            name,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
            dir_fd=directory,
        )
    except FileNotFoundError:
        raise
    except OSError:
        raise FileAccessError("the file cannot be opened safely") from None
    try:
        # Checked before Python wraps it: wrapping a folder fails and leaks it.
        status = os.fstat(descriptor)
        if not stat.S_ISREG(status.st_mode):
            raise FileAccessError("the path is not a regular file")
        if status.st_nlink != 1:
            # A second name may belong to a file outside the authorised folder.
            raise FileAccessError("the file has more than one name (hard link)")
        with os.fdopen(descriptor, "rb", closefd=False) as file:
            data = file.read(MAX_FILE_BYTES + 1)
    except OSError:
        raise FileAccessError("the file could not be read") from None
    finally:
        # Everything has been read by now, so a grumpy close changes nothing.
        with contextlib.suppress(OSError):
            os.close(descriptor)
    if len(data) > MAX_FILE_BYTES:
        raise FileAccessError("the file is too large")
    return data, stat.S_IMODE(status.st_mode)


def read_file(path: str, *, allow_voi_folder: bool = False) -> bytes:
    """Read one file.

    :param path: An absolute, authorised path.
    :param allow_voi_folder: See :func:`is_protected`.
    :returns: Its content, at most :data:`MAX_FILE_BYTES`.
    :raises FileAccessError: If it is missing or cannot be used safely.
    """
    folder, name = _split(path, allow_voi_folder=allow_voi_folder)
    with _directory(folder) as directory:
        try:
            return _read_at(directory, name)[0]
        except FileNotFoundError:
            raise FileAccessError("the file does not exist") from None


def list_directory(path: str) -> tuple[str, ...]:
    """Return the unprotected names in a directory, sorted.

    :param path: An absolute, authorised directory.
    :returns: At most 10,000 names.
    :raises FileAccessError: If it cannot be used safely.
    """
    _split(path)
    with _directory(path) as directory, os.scandir(directory) as entries:
        names: list[str] = []
        for entry in entries:
            if len(names) >= _MAX_ENTRIES:
                break
            if not is_protected(entry.name):
                names.append(entry.name)
    return tuple(sorted(names))


def write_file(
    path: str, data: bytes, *, expected: str | None, allow_voi_folder: bool = False
) -> str:
    """Write a whole file atomically, unless it changed since it was read.

    The data goes to a temporary file in the same folder, which then takes the
    final name in one step. A reader sees the old or the new content, never a
    mixture.

    .. note::

       For an existing file there is a very short moment between comparing the
       old content and replacing it. macOS offers no compare-and-replace.

    :param path: An absolute, authorised path in an existing folder.
    :param data: The complete new content.
    :param expected: :func:`content_hash` of the current content, or ``None``
        if the file must not exist yet.
    :param allow_voi_folder: See :func:`is_protected`.
    :returns: :func:`content_hash` of ``data``.
    :raises FileChangedError: If the file is not as expected.
    :raises FileAccessError: If it cannot be used safely.
    """
    if len(data) > MAX_FILE_BYTES:
        raise FileAccessError("the content is too large")
    folder, name = _split(path, allow_voi_folder=allow_voi_folder)
    with _directory(folder) as directory:
        mode = 0o644
        if expected is not None:
            try:
                current, mode = _read_at(directory, name)
            except FileNotFoundError:
                raise FileChangedError("the file no longer exists") from None
            if content_hash(current) != expected:
                raise FileChangedError("the file has changed")
        temporary = f".voi-{secrets.token_hex(8)}.tmp"
        try:
            descriptor = os.open(
                temporary,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                0o600,
                dir_fd=directory,
            )
        except OSError:
            # Nothing was created, so there is nothing of ours to clean up.
            raise FileAccessError("the file could not be written") from None
        try:
            with os.fdopen(descriptor, "wb") as file:
                file.write(data)
                file.flush()
                os.fchmod(descriptor, mode & 0o777)
                os.fsync(descriptor)
            if expected is None:
                # Linking fails if the name exists, so nothing is overwritten.
                os.link(
                    temporary,
                    name,
                    src_dir_fd=directory,
                    dst_dir_fd=directory,
                    follow_symlinks=False,
                )
            else:
                os.replace(temporary, name, src_dir_fd=directory, dst_dir_fd=directory)
        except FileExistsError:
            raise FileChangedError("the file already exists") from None
        except OSError:
            raise FileAccessError("the file could not be written") from None
        finally:
            try:
                os.unlink(temporary, dir_fd=directory)
            except FileNotFoundError:
                pass  # The usual case: it took the final name.
            except OSError:
                raise FileAccessError(
                    "a temporary file could not be removed; check the folder"
                ) from None
    return content_hash(data)


def delete_file(path: str, *, expected: str) -> None:
    """Delete one file, if it still has exactly the expected content.

    The same rules as for writing: no links on the way, no protected names. The same
    tiny gap too: macOS offers no compare-and-delete.

    Raises ``FileChangedError`` if it is not as expected, and ``FileAccessError`` if it
    cannot be used safely.
    """
    folder, name = _split(path)
    with _directory(folder) as directory:
        try:
            current, _ = _read_at(directory, name)
        except FileNotFoundError:
            raise FileChangedError("the file no longer exists") from None
        if content_hash(current) != expected:
            raise FileChangedError("the file has changed")
        try:
            os.unlink(name, dir_fd=directory)
        except OSError:
            raise FileAccessError("the file could not be deleted") from None
