"""Proposed changes to your files: worked out, kept, applied and undone by Voi itself.

Claude works on a copy. Afterwards Voi compares the copy with how it started and writes
down every difference. What Claude *says* it did is a nice story; this file is the
inventory.

Nothing here happens to your project until ``apply`` is called with the exact
fingerprint of the changes that somebody approved. Then:

- every file is checked first. If one is not as Claude found it, you edited it
  meanwhile, and nothing is touched;
- if a write fails halfway, what was done is put back;
- the old contents are kept, so ``undo`` can restore them, unless you edited them since.

.. note::

   macOS cannot replace several files in one step. If the Mac dies in the middle, the
   change set says ``applying`` afterwards, and ``undo`` sorts it out file by file.

Requirements: R09.2, R09.3, R10.4, R12.2, R13.3; properties P05 and P14.
"""

import collections
import contextlib
import difflib
import fcntl
import hashlib
import json
import os
import re
import shutil
import stat
import unicodedata
from collections.abc import Iterator, Sequence
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path, PurePosixPath
from typing import Annotated, Final
from uuid import UUID

from pydantic import Field, ValidationError

from voi.core import models
from voi.security import files

__all__ = [
    "ChangeError",
    "ChangeSet",
    "ChangeState",
    "ChangeStore",
    "FileChange",
    "Kind",
    "compare",
    "diff_of",
    "facts_about",
    "visible",
    "warnings_about",
]

_MAX_FILES: Final[int] = 500
_MAX_BYTES: Final[int] = 50 * 1024 * 1024
_MAX_DIFF: Final[int] = 400_000

_RISKY: Final[frozenset[str]] = frozenset(
    {
        "package.json",
        "makefile",
        "justfile",
        "dockerfile",
        "pyproject.toml",
        "setup.py",
        "conftest.py",
        "build.gradle",
        "podfile",
        "rakefile",
        "gemfile",
        "cargo.toml",
        "build.rs",
        "build.zig",
        "build.gradle.kts",
        "settings.gradle",
        "settings.gradle.kts",
        "gradlew",
        "mvnw",
        "pom.xml",
        "cmakelists.txt",
        "meson.build",
        "package.swift",
        "gnumakefile",
        "containerfile",
        "taskfile.yml",
        "mix.exs",
        "deno.json",
        "deno.jsonc",
        "composer.json",
        "setup.cfg",
        "tox.ini",
        "noxfile.py",
        "pytest.ini",
        "sitecustomize.py",
        "usercustomize.py",
        ".pre-commit-config.yaml",
        ".gitattributes",
        ".gitmodules",
        ".envrc",
        ".mise.toml",
        "mise.toml",
        ".tool-versions",
        ".pythonrc",
        ".pythonstartup",
        ".yarnrc",
        ".yarnrc.yml",
        ".pnpmfile.cjs",
        ".babelrc",
        ".npmrc",
        ".bazelrc",
        "go.mod",
        "go.work",
        "build",
        "build.bazel",
        "workspace",
        "workspace.bazel",
        "module.bazel",
        "pipfile",
        "flake.nix",
        "shell.nix",
        "default.nix",
        # Orders for AI helpers. The next one would follow them without asking.
        "agents.md",
        "claude.md",
        "gemini.md",
        ".cursorrules",
        ".windsurfrules",
    }
)
_RISKY_FOLDERS: Final[frozenset[str]] = frozenset(
    {
        ".github",
        ".gitlab",
        ".circleci",
        ".husky",
        ".vscode",
        ".idea",
        ".devcontainer",
        ".zed",
        ".mise",
        ".cargo",
        ".claude",
        ".cursor",
    }
)
_RISKY_ENDINGS: Final[tuple[str, ...]] = (
    ".sh",
    ".bash",
    ".zsh",
    ".fish",
    ".command",
    ".plist",
    ".yml",
    ".yaml",
    ".pth",
    ".mk",
    ".cmake",
    ".gemspec",
    ".podspec",
    ".pbxproj",
    # Lists of exactly what to download. The next install runs what they name.
    ".lock",
    ".lockb",
    "-lock.json",
    ".sum",
)
_RISKY_CONFIG: Final[re.Pattern[str]] = re.compile(
    r"[\w.-]+\.(config|conf|setup)\.[cm]?[jt]sx?|\.[\w-]+rc\.[cm]?[jt]s"
    r"|(requirements|constraints)[\w.-]*\.(txt|in)"
)
"""Such as ``vite.config.ts``, ``jest.setup.js``, ``.eslintrc.cjs`` and
``requirements-dev.txt``. Tools run or install them when they start. There are endlessly
many, so this goes by the shape of the name."""
_TEST_FOLDERS: Final[frozenset[str]] = frozenset(
    {"test", "tests", "__tests__", "spec", "specs", "e2e", "__snapshots__", "testdata"}
)
_TEST_NAME: Final[re.Pattern[str]] = re.compile(
    r"(tests?|specs?)|(test|spec)[_-].*|.*[_.-](tests?|spec)|.*[a-z0-9](Tests?|Spec|IT)"
)
"""A name up to its first or second dot, such as ``tests``, ``test_cart``,
``cart.test``, ``cart_spec``, ``CartTest`` or ``CartIT``."""
_LONGEST: Final[int] = 1024
_MOST_DIFF_LINES: Final[int] = 20_000
"""Above this, lines are counted the quick way. A careful diff of a big generated file
full of repeated lines can take minutes."""


class ChangeError(Exception):
    """The changes cannot be used. The message is safe to show."""


class Kind(StrEnum):
    """What happened to a file."""

    ADDED = "added"
    MODIFIED = "modified"
    DELETED = "deleted"


class ChangeState(StrEnum):
    """Where a change set is in its life."""

    WAITING = "waiting"
    APPLYING = "applying"
    APPLIED = "applied"
    UNDONE = "undone"
    DISCARDED = "discarded"


Hash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class FileChange(models.Record):
    """One file's change. A missing hash means that the file does not exist then.

    ``runs`` marks files that make something run by themselves, such as build scripts.
    """

    path: Annotated[str, Field(min_length=1, max_length=_LONGEST)]
    kind: Kind
    old: Hash | None = None
    new: Hash | None = None
    added: int = 0
    removed: int = 0
    runs: bool = False


class ChangeSet(models.Record):
    """Everything one job wants to change in one folder.

    - ``refused``: things Voi will not apply, such as links and protected names.
    - ``tests``: Voi's own verdict on the changed copy, and whether it was a clear pass.
    """

    id: UUID
    title: str
    folder: models.Folder
    files: tuple[FileChange, ...]
    refused: tuple[str, ...] = ()
    tests: str = "The tests were not run."
    tests_passed: bool = False
    created_at: datetime

    @property
    def digest(self) -> str:
        """The fingerprint that an approval must name. It covers every byte."""
        content = self.model_dump_json().encode()
        return hashlib.sha256(content).hexdigest()

    @property
    def is_calm(self) -> bool:
        """Whether a standing approval may apply it: tested, complete, nothing odd."""
        odd = self.refused or any(change.runs for change in self.files)
        # New tests run by themselves next time, and nobody has read them yet.
        tests = any(_is_test(change.path) for change in self.files)
        return self.tests_passed and not odd and not tests

    @property
    def changes_tests(self) -> bool:
        """Whether existing tests were edited or deleted.

        Green tests prove little if the one who had to pass them also wrote the marks.
        Adding new tests is fine here, but they still wait for a person (``is_calm``).
        """
        return any(
            change.kind is not Kind.ADDED and _is_test(change.path)
            for change in self.files
        )


def _is_risky(path: str) -> bool:
    """Return whether changing a file can make something run without being asked."""
    parts = [part.casefold() for part in PurePosixPath(path).parts]
    return (
        parts[-1] in _RISKY
        or parts[-1].endswith(_RISKY_ENDINGS)
        or _RISKY_CONFIG.fullmatch(parts[-1]) is not None
        or not _RISKY_FOLDERS.isdisjoint(parts[:-1])
    )


def _is_test(path: str) -> bool:
    """Return whether a file looks like a test or a recorded test result."""
    pure = PurePosixPath(path)
    parts = [part.casefold() for part in pure.parts]
    stem = pure.name.split(".")[0]
    return (
        not _TEST_FOLDERS.isdisjoint(parts)
        or _TEST_NAME.fullmatch(stem) is not None
        or _TEST_NAME.fullmatch(".".join(pure.name.split(".")[:2])) is not None
    )


def warnings_about(found: ChangeSet) -> tuple[str, ...]:
    """Return what deserves a second look, one short sentence each."""
    parts = []
    if found.changes_tests:
        parts.append("Careful: existing tests were changed or deleted.")
    if any(change.runs for change in found.files):
        parts.append("Careful: files that make something run were changed.")
    if found.refused:
        names = ", ".join(found.refused[:5])
        parts.append(f"{len(found.refused)} refused, never applied: {names}")
    return tuple(parts)


def facts_about(found: ChangeSet, *, applied: bool = False) -> str:
    """Describe changes in Voi's own words. The first sentence can be read aloud."""
    if not found.files:
        return "Claude changed nothing."
    count = len(found.files)
    files_word = "file" if count == 1 else "files"
    verdict = found.tests.rstrip(".").partition(".")[0]
    verdict = verdict[:1].lower() + verdict[1:]
    added = sum(change.added for change in found.files)
    removed = sum(change.removed for change in found.files)
    parts = [
        f"{count} {files_word} changed{' and applied' if applied else ''}, and"
        f" {verdict}.",
        f"{added} lines added, {removed} removed.",
        *warnings_about(found),
    ]
    return " ".join(parts)


def visible(text: str) -> str:
    """Make invisible and direction-changing characters visible.

    Some characters make code look different from what it does. In a review they show up
    as ``<U+202E>`` instead of playing tricks.
    """
    return "".join(
        char
        if char in "\n\t" or unicodedata.category(char) not in {"Cc", "Cf", "Co", "Cn"}
        else f"<U+{ord(char):04X}>"
        for char in text
    )


def _scan(root: Path) -> tuple[dict[str, int], list[str]]:
    """Return the size of every ordinary file below a folder, and what is refused.

    Nothing is read here. Sizes are only a first look; ``compare`` reads the files.
    """
    found: dict[str, int] = {}
    refused: list[str] = []
    total = 0

    def unreadable(error: OSError) -> None:
        """Name a folder that cannot be looked into, such as one nested too deep."""
        refused.append(os.path.relpath(str(error.filename), root))

    for folder, names, leaves in os.walk(root, onerror=unreadable):
        for name in [*names, *leaves]:
            path = Path(folder) / name
            relative = str(path.relative_to(root))
            try:
                status = path.lstat()
            except OSError:
                refused.append(relative)
                continue
            if stat.S_ISDIR(status.st_mode):
                continue
            if not stat.S_ISREG(status.st_mode):
                refused.append(relative)
                continue
            if status.st_nlink != 1 or status.st_size > files.MAX_FILE_BYTES:
                refused.append(relative)
                continue
            found[relative] = status.st_size
            total += status.st_size
            if total > 4 * _MAX_BYTES:
                raise ChangeError("the copy has grown too big")
    return found, refused


def _respelled(old: dict[str, int], new: dict[str, int]) -> dict[str, str]:
    """Return files that were only renamed by case, new name to old name.

    The Mac's disk takes ``README.md`` and ``readme.md`` for one file. Deleting one and
    adding the other would then fail, or worse, so such a file keeps its old name and
    its new content. The new spelling is reported as not applied.
    """
    gone = collections.Counter(path.casefold() for path in old.keys() - new.keys())
    came = collections.Counter(path.casefold() for path in new.keys() - old.keys())
    old_by_fold = {path.casefold(): path for path in old.keys() - new.keys()}
    return {
        path: old_by_fold[path.casefold()]
        for path in new.keys() - old.keys()
        if gone[path.casefold()] == 1 and came[path.casefold()] == 1
    }


def _read(root: Path, path: str, sizes: dict[str, int]) -> bytes | None:
    """Return a file's content, or ``None`` if there is no such file."""
    return files.read_file(f"{root}/{path}") if path in sizes else None


def _lines(old: bytes | None, new: bytes | None) -> tuple[int, int]:
    """Return how many lines were added and removed. Binary files count as nothing.

    Big files are counted the quick way: lines that appear more often now are added,
    lines that appear less often are removed. Lines that only moved do not count then.
    """
    try:
        before = (old or b"").decode("utf-8").splitlines()
        after = (new or b"").decode("utf-8").splitlines()
    except UnicodeDecodeError:
        return 0, 0
    if len(before) + len(after) > _MOST_DIFF_LINES:
        was, now = collections.Counter(before), collections.Counter(after)
        return sum((now - was).values()), sum((was - now).values())
    added = removed = 0
    for line in difflib.unified_diff(before, after, lineterm="", n=0):
        added += line.startswith("+") and not line.startswith("+++")
        removed += line.startswith("-") and not line.startswith("---")
    return added, removed


def compare(
    before: Path, after: Path
) -> tuple[tuple[FileChange, ...], tuple[str, ...], dict[str, bytes]]:
    """Return the changes between two copies, what is refused, and all contents by hash.

    Both copies are read completely, two files at a time, and only what differs is kept.
    Dates are not trusted: whoever edits a file can also turn back its clock.

    Raises ``ChangeError`` if there are far too many or too big changes.
    """
    old, unreadable = _scan(before)
    if unreadable:
        # Otherwise old files would look new, and the list would be wrong.
        raise ChangeError("the untouched copy cannot be read")
    new, refused = _scan(after)
    respelled = _respelled(old, new)
    for spelled, was in respelled.items():
        refused.append(f"{visible(spelled)} (only a new spelling of {visible(was)})")
    spelled_as = {was: spelled for spelled, was in respelled.items()}
    kept = 0
    changes: list[FileChange] = []
    contents: dict[str, bytes] = {}
    unusable = set(refused)
    for path in sorted(old.keys() | new.keys()):
        if path in respelled or (path not in new and path in unusable):
            continue
        try:
            first = _read(before, path, old)
        except files.FileAccessError:
            raise ChangeError("the untouched copy cannot be read") from None
        try:
            second = _read(after, spelled_as.get(path, path), new)
        except files.FileAccessError:
            refused.append(visible(path))
            continue
        if first == second:
            continue
        if files.is_protected(path) or visible(path) != path:
            refused.append(visible(path))
            continue
        if len(path) > _LONGEST:
            refused.append(f"{visible(path)[:200]}... (the path is too long)")
            continue
        hashes: list[str | None] = []
        for data in (first, second):
            name = None if data is None else files.content_hash(data)
            hashes.append(name)
            if name is not None and data is not None and name not in contents:
                contents[name] = data
                kept += len(data)
        if len(changes) >= _MAX_FILES or kept > _MAX_BYTES:
            raise ChangeError("there are too many changes to review")
        added, removed = _lines(first, second)
        changes.append(
            FileChange(
                path=path,
                kind=Kind.ADDED
                if first is None
                else Kind.DELETED
                if second is None
                else Kind.MODIFIED,
                old=hashes[0],
                new=hashes[1],
                added=added,
                removed=removed,
                runs=_is_risky(path),
            )
        )
    return tuple(changes), tuple(sorted(set(refused))), contents


class ChangeStore:
    """Keeps change sets in a private folder, and is the only code that applies them.

    The terminal and a running Voi may both use it, so each action holds a file lock.
    """

    def __init__(self, root: Path) -> None:
        """Remember the folder. It is created when first needed."""
        self._root = root

    @contextlib.contextmanager
    def _locked(self) -> Iterator[None]:
        """Let nobody else touch any change set meanwhile."""
        self._root.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor = os.open(
            self._root / "lock", os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600
        )
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX)
            yield
        finally:
            os.close(descriptor)

    def save(self, change_set: ChangeSet, contents: dict[str, bytes]) -> None:
        """Store a new change set with the contents it needs. It can only be new."""
        with self._locked():
            place = self._root / str(change_set.id)
            place.mkdir(mode=0o700)
            for name, data in contents.items():
                _write_private(place / name, data)
            _write_private(
                place / "changes.json", change_set.model_dump_json().encode()
            )
            self._set_state(change_set.id, ChangeState.WAITING)

    def get(self, change_id: UUID) -> tuple[ChangeSet, ChangeState]:
        """Return a change set and its state. Raises ``ChangeError`` if unusable."""
        place = self._root / str(change_id)
        try:
            found = ChangeSet.model_validate_json((place / "changes.json").read_bytes())
            state = ChangeState(json.loads((place / "state.json").read_text())["state"])
        except (OSError, ValueError, KeyError, TypeError, ValidationError):
            raise ChangeError("there are no such changes") from None
        return found, state

    def matching(self, start: str) -> tuple[ChangeSet, ...]:
        """Return the change sets whose ID starts like this. Only those are opened."""
        found = []
        with contextlib.suppress(OSError):
            for place in self._root.iterdir():
                if place.name.startswith(start):
                    with contextlib.suppress(ValueError, ChangeError):
                        found.append(self.get(UUID(place.name))[0])
        return tuple(found)

    def recent(
        self, limit: int | None = 20
    ) -> tuple[tuple[ChangeSet, ChangeState], ...]:
        """Return the newest change sets first, or all. Broken ones are skipped."""
        found = []
        with contextlib.suppress(OSError):
            for place in self._root.iterdir():
                with contextlib.suppress(ValueError, ChangeError):
                    found.append(self.get(UUID(place.name)))
        found.sort(key=lambda item: item[0].created_at, reverse=True)
        return tuple(found[:limit])

    def content(self, change_id: UUID, name: str | None) -> bytes | None:
        """Return stored content by its hash, checked against that hash."""
        if name is None:
            return None
        try:
            data = (self._root / str(change_id) / name).read_bytes()
        except OSError:
            raise ChangeError("a stored file is missing") from None
        if files.content_hash(data) != name:
            raise ChangeError("a stored file is damaged")
        return data

    def apply(self, change_id: UUID, digest: str) -> ChangeSet:
        """Carry out exactly the approved changes, or nothing.

        The caller has asked the permission engine. Raises ``ChangeError`` if the
        fingerprint is wrong, the set was already used, or a file is not as it was.
        """
        with self._locked():
            found, state = self.get(change_id)
            if found.digest != digest:
                raise ChangeError("these are not the changes that were approved")
            if state is not ChangeState.WAITING:
                raise ChangeError(f"these changes are already {state}")
            if not found.files:
                raise ChangeError("there is nothing to apply")
            for change in found.files:
                self._expect(found, change, change.old, "has changed since")
                self.content(change_id, change.new)
            self._set_state(change_id, ChangeState.APPLYING)
            done: list[FileChange] = []
            try:
                for change in found.files:
                    done.append(change)
                    self._put(found, change, change.old, change.new)
            except (files.FileAccessError, ChangeError, OSError) as error:
                if self._put_back(found, done):
                    raise ChangeError(
                        f"nothing was applied, because {change.path} failed: {error}"
                    ) from None
                raise ChangeError(
                    f"{change.path} failed: {error}. Some files were changed and could"
                    " not be put back. voi undo can finish putting them back."
                ) from None
            self._set_state(change_id, ChangeState.APPLIED)
            return found

    def undo(self, change_id: UUID) -> ChangeSet:
        """Restore the old files. Raises ``ChangeError`` if one was edited since."""
        with self._locked():
            found, state = self.get(change_id)
            if state not in {ChangeState.APPLIED, ChangeState.APPLYING}:
                raise ChangeError(f"these changes are {state}, so there is no undo")
            todo = []
            for change in found.files:
                now = self._hash_now(found, change)
                if now == change.old:
                    continue  # Never got that far, or already put back.
                if now != change.new:
                    raise ChangeError(f"{change.path} was edited since, so it stays")
                self.content(change_id, change.old)
                todo.append(change)
            self._set_state(change_id, ChangeState.APPLYING)
            for change in reversed(todo):
                try:
                    self._put(found, change, change.new, change.old)
                except (files.FileAccessError, OSError) as error:
                    raise ChangeError(
                        f"undo stopped at {change.path}: {error}. Try it again."
                    ) from None
            self._set_state(change_id, ChangeState.UNDONE)
            return found

    def discard(self, change_id: UUID) -> None:
        """Throw away waiting changes. Your project never knew about them."""
        with self._locked():
            _, state = self.get(change_id)
            if state is not ChangeState.WAITING:
                raise ChangeError(f"these changes are already {state}")
            self._set_state(change_id, ChangeState.DISCARDED)

    def overlay(
        self, change_id: UUID, work: Path, *, partial: bool = False
    ) -> tuple[str, ...]:
        """Put earlier proposed changes into a fresh copy, for a job that continues.

        Files that differ from what those changes were based on are left as they are,
        and their names are returned. The rules for paths are the same as in the real
        folder: nothing outside the copy, no links and no protected names.

        In a ``partial`` copy, a missing file may simply not have been copied. So a
        deletion there cannot count as done, and is returned as left out too.
        """
        found, _ = self.get(change_id)
        copy = found.evolve(folder=str(work))
        skipped = []
        for change in found.files:
            now = self._hash_now(copy, change)
            if partial and now is None and change.old is not None:
                skipped.append(change.path)
                continue
            if now == change.new:
                continue  # Already applied.
            if now != change.old:
                skipped.append(change.path)
                continue
            try:
                self._put(copy, change, change.old, change.new)
            except files.FileAccessError as error:
                raise ChangeError(f"{change.path} cannot be used: {error}") from None
        return tuple(skipped)

    # ------------------------------------------------------------------
    # Single files
    # ------------------------------------------------------------------

    @staticmethod
    def _target(found: ChangeSet, change: FileChange) -> str:
        """Return a file's full path, refusing one that does not stay in the folder."""
        relative = PurePosixPath(change.path)
        if relative.is_absolute() or ".." in relative.parts:
            raise ChangeError("a path leaves the folder")
        if files.is_protected(str(relative)):
            raise ChangeError("a path is a protected location")
        return f"{found.folder}/{relative}"

    def _hash_now(self, found: ChangeSet, change: FileChange) -> str | None:
        """Return a file's present hash, or ``None`` if it does not exist."""
        path = self._target(found, change)
        if not os.path.lexists(path):
            return None
        try:
            return files.content_hash(files.read_file(path))
        except files.FileAccessError as error:
            raise ChangeError(f"{change.path} cannot be used: {error}") from None

    def _expect(
        self, found: ChangeSet, change: FileChange, wanted: str | None, words: str
    ) -> None:
        """Raise unless a file is exactly as it should be."""
        if self._hash_now(found, change) != wanted:
            raise ChangeError(f"{change.path} {words}, so nothing was touched")

    def _put(
        self, found: ChangeSet, change: FileChange, old: str | None, new: str | None
    ) -> None:
        """Turn one file from ``old`` into ``new``, if it still is ``old``."""
        path = self._target(found, change)
        data = self.content(found.id, new)
        if data is None:
            if old is not None:
                files.delete_file(path, expected=old)
            return
        _make_folders(found.folder, change.path)
        files.write_file(path, data, expected=old)

    def _put_back(self, found: ChangeSet, done: Sequence[FileChange]) -> bool:
        """Undo a half-finished apply, and return whether every file is as before.

        If not, the set stays ``applying``, so that ``undo`` can finish the job.
        """
        for change in reversed(done):
            with contextlib.suppress(files.FileAccessError, ChangeError, OSError):
                if self._hash_now(found, change) == change.new != change.old:
                    self._put(found, change, change.new, change.old)
        with contextlib.suppress(ChangeError, OSError):
            if all(self._hash_now(found, c) == c.old for c in found.files):
                self._set_state(found.id, ChangeState.WAITING)
                return True
        return False

    def _set_state(self, change_id: UUID, state: ChangeState) -> None:
        """Store the state in one step, so that it is never half written."""
        place = self._root / str(change_id)
        data = json.dumps({"state": state, "at": datetime.now(UTC).isoformat()})
        fresh = place / "state.new"
        with contextlib.suppress(FileNotFoundError):
            fresh.unlink()
        _write_private(fresh, data.encode())
        os.replace(fresh, place / "state.json")

    def forget(self, change_id: UUID) -> None:
        """Delete a change set that is finished with, including the old contents."""
        with self._locked():
            _, state = self.get(change_id)
            if state in {ChangeState.WAITING, ChangeState.APPLYING}:
                raise ChangeError(f"these changes are still {state}")
            shutil.rmtree(self._root / str(change_id))


def _write_private(path: Path, data: bytes) -> None:
    """Write a new file for this user only and make sure that it is on the disk."""
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())


def _make_folders(root: str, relative: str) -> None:
    """Create the folders that a new file needs, without walking through any link."""
    place = root
    for part in PurePosixPath(relative).parts[:-1]:
        place = f"{place}/{part}"
        with contextlib.suppress(FileExistsError):
            os.mkdir(place, 0o755)
        if not stat.S_ISDIR(os.lstat(place).st_mode):
            raise ChangeError(f"{relative} would go through a link or a file")


def diff_of(store: ChangeStore, found: ChangeSet) -> tuple[str, bool]:
    """Return the changes as text for people, and whether all of it fits."""
    parts: list[str] = []
    size = 0
    for change in found.files:
        try:
            old, new = (
                (store.content(found.id, name) or b"").decode("utf-8").splitlines()
                for name in (change.old, change.new)
            )
            body = "\n".join(list(difflib.unified_diff(old, new, lineterm="", n=3))[2:])
        except UnicodeDecodeError:
            body = "(not text)"
        text = f"=== {change.path} ({change.kind}) ===\n{visible(body)}\n"
        size += len(text)
        if size > _MAX_DIFF:
            return "\n".join(parts), False
        parts.append(text)
    return "\n".join(parts), True
