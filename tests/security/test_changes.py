"""Proposed changes, and everything that can go wrong with them (R09, R10.4, R12.2)."""

import multiprocessing
import os
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from voi.execution import changes
from voi.security import files


class Project:
    """A project, the copy as it started, and the copy as Claude left it."""

    def __init__(self, base: Path) -> None:
        """Create a small project and both copies."""
        self.base = base.resolve()
        self.real, self.before, self.after = (
            self.base / name for name in ("real", "before", "after")
        )
        for place in (self.real, self.before, self.after):
            (place / "src").mkdir(parents=True)
            (place / "src/app.py").write_text("one\ntwo\n")
            (place / "old.py").write_text("old\n")
            (place / "same.py").write_text("same\n")
        self.store = changes.ChangeStore(self.base / "changes")

    def propose(self, **fields: object) -> changes.ChangeSet:
        """Compare the copies and store the result."""
        found, refused, contents = changes.compare(self.before, self.after)
        made = changes.ChangeSet(
            id=uuid4(),
            title="Fix",
            folder=str(self.real),
            files=found,
            refused=refused,
            created_at=datetime.now(UTC),
            **fields,  # type: ignore[arg-type]
        )
        self.store.save(made, contents)
        return made

    def edit(self) -> changes.ChangeSet:
        """Make one change of each kind and propose them."""
        (self.after / "src/app.py").write_text("one\nTWO\nthree\n")
        (self.after / "old.py").unlink()
        (self.after / "src/deep").mkdir()
        (self.after / "src/deep/new.py").write_text("new\n")
        return self.propose()

    def state(self, found: changes.ChangeSet) -> changes.ChangeState:
        """Return the stored state."""
        return self.store.get(found.id)[1]

    def tree(self) -> dict[str, str]:
        """Return the real project's files."""
        return {
            str(path.relative_to(self.real)): path.read_text()
            for path in sorted(self.real.rglob("*"))
            if path.is_file()
        }


@pytest.fixture
def project(tmp_path: Path) -> Project:
    """Return a project."""
    return Project(tmp_path)


def test_apply_and_undo(project: Project) -> None:
    """All three kinds of change go in together, and come out together."""
    start = project.tree()
    found = project.edit()
    assert [(c.path, c.kind.value, c.added, c.removed) for c in found.files] == [
        ("old.py", "deleted", 0, 1),
        ("src/app.py", "modified", 2, 1),
        ("src/deep/new.py", "added", 1, 0),
    ]
    assert project.tree() == start  # Proposing touches nothing.

    project.store.apply(found.id, found.digest)
    assert project.tree() == {
        "same.py": "same\n",
        "src/app.py": "one\nTWO\nthree\n",
        "src/deep/new.py": "new\n",
    }
    with pytest.raises(changes.ChangeError, match="already applied"):
        project.store.apply(found.id, found.digest)
    with pytest.raises(changes.ChangeError, match="already applied"):
        project.store.discard(found.id)

    project.store.undo(found.id)
    assert project.tree() == start
    with pytest.raises(changes.ChangeError, match="no undo"):
        project.store.undo(found.id)
    project.store.forget(found.id)
    assert project.store.recent() == ()


def _meddle_new(project: Project) -> None:
    """Create the file that the changes want to add."""
    (project.real / "src/deep").mkdir()
    (project.real / "src/deep/new.py").write_text("mine\n")


@pytest.mark.parametrize(
    "meddle",
    [
        lambda p: (p.real / "src/app.py").write_text("mine\n"),
        lambda p: (p.real / "src/app.py").unlink(),
        lambda p: (p.real / "old.py").write_text("mine\n"),
        _meddle_new,
    ],
    ids=["edited", "deleted", "edited-deleted", "already-there"],
)
def test_your_edits_win(project: Project, meddle: Callable[[Project], object]) -> None:
    """If you touched one of the files, none of them is changed (R10.4)."""
    found = project.edit()
    meddle(project)
    mine = project.tree()
    with pytest.raises(changes.ChangeError, match="nothing was touched"):
        project.store.apply(found.id, found.digest)
    assert project.tree() == mine
    assert project.state(found) is changes.ChangeState.WAITING


def test_undo_respects_later_edits(project: Project) -> None:
    """What you wrote after applying is not thrown away by an undo."""
    found = project.edit()
    project.store.apply(found.id, found.digest)
    (project.real / "src/app.py").write_text("my later work\n")
    mine = project.tree()
    with pytest.raises(changes.ChangeError, match="edited since"):
        project.store.undo(found.id)
    assert project.tree() == mine


def test_approval_is_for_exactly_these_changes(project: Project) -> None:
    """A wrong fingerprint, a tampered list and swapped contents are all refused."""
    found = project.edit()
    start = project.tree()
    with pytest.raises(changes.ChangeError, match="not the changes"):
        project.store.apply(found.id, "0" * 64)
    place = project.base / "changes" / str(found.id)
    good = (place / "changes.json").read_text()
    (place / "changes.json").write_text(good.replace("same", "x").replace("Fix", "Fax"))
    with pytest.raises(changes.ChangeError, match="not the changes"):
        project.store.apply(found.id, found.digest)
    (place / "changes.json").write_text(good)
    new = next(c.new for c in found.files if c.path == "src/app.py")
    (place / str(new)).write_text("evil\n")
    with pytest.raises(changes.ChangeError, match="damaged"):
        project.store.apply(found.id, found.digest)
    (place / str(new)).unlink()
    with pytest.raises(changes.ChangeError, match="missing"):
        project.store.apply(found.id, found.digest)
    with pytest.raises(changes.ChangeError, match="no such"):
        project.store.apply(uuid4(), found.digest)
    assert project.tree() == start


@pytest.mark.parametrize("step", [1, 2, 3])
@pytest.mark.parametrize("function", ["write_file", "delete_file"])
def test_failure_halfway_is_rolled_back(
    project: Project, monkeypatch: pytest.MonkeyPatch, step: int, function: str
) -> None:
    """Whichever write or delete fails, the project ends up as it began."""
    found = project.edit()
    start = project.tree()
    real, calls = getattr(files, function), 0

    def failing(*args: object, **options: object) -> object:
        """Fail once, at the chosen call."""
        nonlocal calls
        calls += 1
        if calls == step:
            raise files.FileAccessError("disk full")
        return real(*args, **options)

    monkeypatch.setattr(files, function, failing)
    try:
        project.store.apply(found.id, found.digest)
    except changes.ChangeError as error:
        assert "nothing was applied" in str(error)
        assert project.tree() == start
        assert project.state(found) is changes.ChangeState.WAITING
    else:
        assert calls < step


def test_a_failed_rollback_is_not_called_nothing(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If putting back fails too, the answer says so, and undo can finish it."""
    found = project.edit()
    start = project.tree()
    real, calls = files.write_file, 0

    def failing(*args: Any, **options: Any) -> object:
        """Write the first file, then fail every time, also when putting back."""
        nonlocal calls
        calls += 1
        if calls > 1:
            raise files.FileAccessError("disk full")
        return real(*args, **options)

    monkeypatch.setattr(files, "write_file", failing)
    with pytest.raises(changes.ChangeError) as caught:
        project.store.apply(found.id, found.digest)
    assert "nothing was applied" not in str(caught.value)
    assert "voi undo" in str(caught.value)
    assert project.state(found) is changes.ChangeState.APPLYING
    monkeypatch.setattr(files, "write_file", real)
    project.store.undo(found.id)
    assert project.tree() == start


def _apply_and_die(root: Path, folder: Path, survive: int) -> None:
    """Apply in another process that is killed after some writes."""
    store = changes.ChangeStore(root)
    (found, _state), *_ = store.recent()
    real, calls = changes.ChangeStore._put, 0

    def put(*args: object) -> None:
        """Die before one of the writes."""
        nonlocal calls
        if calls == survive:
            os._exit(9)
        calls += 1
        real(*args)  # type: ignore[arg-type]

    changes.ChangeStore._put = put  # type: ignore[assignment, method-assign]
    store.apply(found.id, found.digest)


@pytest.mark.parametrize("survive", [0, 1, 2])
def test_crash_halfway_can_be_undone(project: Project, survive: int) -> None:
    """The Mac dies in the middle. Afterwards that is known, and undo repairs it."""
    start = project.tree()
    found = project.edit()
    dying = multiprocessing.get_context("spawn").Process(
        target=_apply_and_die, args=(project.base / "changes", project.real, survive)
    )
    dying.start()
    dying.join(30)
    assert dying.exitcode == 9
    assert project.state(found) is changes.ChangeState.APPLYING
    project.store.undo(found.id)
    assert project.tree() == start


def test_tricks_in_the_copy_are_refused(project: Project) -> None:
    """Links, pipes, secrets, Git hooks and invisible names never reach the project."""
    (project.base / "secret").write_text("SECRET")
    after = project.after
    (after / "link").symlink_to(project.base / "secret")
    (after / "linkdir").symlink_to(project.base)
    os.mkfifo(after / "pipe")
    os.link(project.base / "secret", after / "hard")
    (after / ".env").write_text("x")
    (after / ".git/hooks").mkdir(parents=True)
    (after / ".git/hooks/pre-commit").write_text("x")
    (after / "a\u202epy.txt").write_text("x")
    (after / "same.py").unlink()
    (after / "same.py").symlink_to(project.base / "secret")
    found = project.propose()
    assert found.files == ()
    assert set(found.refused) == {
        ".env",
        ".git/hooks/pre-commit",
        "a<U+202E>py.txt",
        "hard",
        "link",
        "linkdir",
        "pipe",
        "same.py",
    }
    assert not found.is_calm
    with pytest.raises(changes.ChangeError, match="nothing to apply"):
        project.store.apply(found.id, found.digest)


def test_links_in_the_project_are_not_followed(project: Project) -> None:
    """A folder that became a link after the copy leads nowhere."""
    found = project.edit()
    outside = project.base / "outside"
    (project.real / "src").rename(outside)
    (project.real / "src").symlink_to(outside)
    with pytest.raises(changes.ChangeError):
        project.store.apply(found.id, found.digest)
    assert (outside / "app.py").read_text() == "one\ntwo\n"
    assert not (outside / "deep").exists()


def test_paths_cannot_leave_the_folder(project: Project) -> None:
    """Even a forged list with its own matching fingerprint stays inside."""
    data = b"evil"
    for path in ("../evil.py", "/tmp/evil.py", "src/../../evil.py"):  # noqa: S108
        change = changes.FileChange(
            path=path, kind=changes.Kind.ADDED, new=files.content_hash(data)
        )
        forged = changes.ChangeSet(
            id=uuid4(),
            title="x",
            folder=str(project.real),
            files=(change,),
            created_at=datetime.now(UTC),
        )
        project.store.save(forged, {files.content_hash(data): data})
        with pytest.raises(changes.ChangeError, match="leaves the folder"):
            project.store.apply(forged.id, forged.digest)
    assert not (project.base / "evil.py").exists()


_RUNNING = (
    *("setup.cfg", "tox.ini", "noxfile.py", "pytest.ini", "sitecustomize.py", "x.pth"),
    *("vite.config.ts", "jest.config.js", "vitest.config.mts", "webpack.config.cjs"),
    *("eslint.config.mjs", "jest.setup.js", ".eslintrc.cjs", "sub/next.config.js"),
    *("CMakeLists.txt", "Package.swift", ".mise.toml", ".gitmodules", "Taskfile.yml"),
    *(".devcontainer/devcontainer.json", ".idea/workspace.xml", ".cargo/config.toml"),
    *("requirements.txt", "requirements-dev.txt", "constraints.in", "go.mod", "go.sum"),
    *(
        "uv.lock",
        "Cargo.lock",
        "package-lock.json",
        "bun.lockb",
        "BUILD.bazel",
        "BUILD",
    ),
    *("AGENTS.md", "sub/CLAUDE.md", ".cursorrules", "flake.nix"),
)


@pytest.mark.parametrize(
    ("path", "runs"),
    [
        ("package.json", True),
        ("sub/Makefile", True),
        (".github/workflows/x.txt", True),
        ("go.sh", True),
        *((name, True) for name in _RUNNING),
        ("src/app.py", False),
        ("docs/readme.md", False),
        ("src/config.ts", False),
        ("src/setup-guide.md", False),
    ],
)
def test_files_that_run_things_are_flagged(
    project: Project, path: str, runs: bool
) -> None:
    """They need your eyes, so a standing approval does not cover them."""
    (project.after / path).parent.mkdir(parents=True, exist_ok=True)
    (project.after / path).write_text("x")
    found = project.propose(tests_passed=True)
    assert found.files[0].runs is runs
    assert found.is_calm is not runs


@pytest.mark.parametrize(
    ("path", "kind", "calm"),
    [
        ("tests/test_a.py", "edit", False),
        ("tests/test_a.py", "delete", False),
        ("src/app.spec.ts", "edit", False),
        ("tests/test_new.py", "add", False),
        ("src/latest.py", "edit", True),
        ("e2e/checkout.ts", "edit", False),
        ("src/CartTest.java", "edit", False),
        ("src/CartIT.java", "edit", False),
        ("src/CartTests.swift", "edit", False),
        ("spec/cart_spec.rb", "edit", False),
        ("src/cart_spec.rb", "edit", False),
        ("src/cart-test.js", "edit", False),
        ("src/tests.py", "edit", False),
        ("src/Contest.java", "edit", True),
        ("src/manifest.py", "edit", True),
        ("src/Submit.kt", "edit", True),
    ],
)
def test_weakened_tests_are_never_calm(
    project: Project, path: str, kind: str, calm: bool
) -> None:
    """Whoever had to pass the tests must not be the one who rewrote them."""
    for place in (project.before, project.after):
        (place / path).parent.mkdir(exist_ok=True)
        if kind != "add":
            (place / path).write_text("assert 1")
    if kind == "delete":
        (project.after / path).unlink()
    else:
        (project.after / path).write_text("pass")
    found = project.propose(tests_passed=True, tests="The tests passed.")
    assert found.is_calm is calm
    facts = changes.facts_about(found)
    assert facts.startswith("1 file changed, and the tests passed.")
    assert ("existing tests" in facts) is (not calm and kind != "add")


def test_untested_changes_are_never_calm(project: Project) -> None:
    """No green tests, no automatic apply."""
    assert not project.edit().is_calm


def test_limits(project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    """Nobody can review a thousand files, so nobody is asked to."""
    for number in range(3):
        (project.after / f"{number}.py").write_text("x")
    with monkeypatch.context() as patch:
        patch.setattr(changes, "_MAX_FILES", 2)
        with pytest.raises(changes.ChangeError, match="too many"):
            changes.compare(project.before, project.after)
    monkeypatch.setattr(changes, "_MAX_BYTES", 1)
    with pytest.raises(changes.ChangeError, match="too"):
        changes.compare(project.before, project.after)


def test_diff_shows_tricks_and_admits_cuts(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Characters that hide or reverse code are shown as what they are."""
    (project.after / "src/app.py").write_text("one\nadmin\u202e = True\x1b[8m\n")
    (project.after / "pic.bin").write_bytes(b"\xff\x00")
    found = project.propose()
    text, complete = changes.diff_of(project.store, found)
    assert "+admin<U+202E> = True<U+001B>[8m" in text
    assert "-two" in text
    assert "(not text)" in text
    assert complete
    monkeypatch.setattr(changes, "_MAX_DIFF", 60)
    assert changes.diff_of(project.store, found)[1] is False


def test_continuing_from_earlier_changes(project: Project, tmp_path: Path) -> None:
    """The next job starts where the last one stopped, except where you moved on."""
    found = project.edit()
    fresh = tmp_path / "fresh"
    (fresh / "src").mkdir(parents=True)
    (fresh / "src/app.py").write_text("mine\n")
    (fresh / "old.py").write_text("old\n")
    assert project.store.overlay(found.id, fresh) == ("src/app.py",)
    assert (fresh / "src/app.py").read_text() == "mine\n"
    assert not (fresh / "old.py").exists()
    assert (fresh / "src/deep/new.py").read_text() == "new\n"
    part = tmp_path / "part"
    (part / "src").mkdir(parents=True)
    (part / "src/app.py").write_text("one\ntwo\n")
    # old.py was not copied. Its deletion cannot count as done.
    assert project.store.overlay(found.id, part, partial=True) == ("old.py",)
    assert (part / "src/app.py").read_text() == "one\nTWO\nthree\n"


def test_continuing_follows_the_same_path_rules(
    project: Project, tmp_path: Path
) -> None:
    """A forged list cannot leave the copy, touch secrets or walk through a link."""
    fresh, outside = tmp_path.resolve() / "fresh", tmp_path.resolve() / "outside"
    fresh.mkdir()
    outside.mkdir()
    (fresh / "link").symlink_to(outside)
    data = b"evil"
    for path in ("../evil", "/tmp/evil", "link/evil", ".git/hooks/x"):  # noqa: S108
        change = changes.FileChange(
            path=path, kind=changes.Kind.ADDED, new=files.content_hash(data)
        )
        forged = changes.ChangeSet(
            id=uuid4(),
            title="x",
            folder=str(project.real),
            files=(change,),
            created_at=datetime.now(UTC),
        )
        project.store.save(forged, {files.content_hash(data): data})
        with pytest.raises(changes.ChangeError):
            project.store.overlay(forged.id, fresh)
        if path != "link/evil":  # In the real folder there is no such link.
            with pytest.raises(changes.ChangeError):
                project.store.apply(forged.id, forged.digest)
    assert os.listdir(outside) == []
    assert sorted(os.listdir(fresh)) == ["link"]


def test_turned_back_clocks_fool_nobody(project: Project) -> None:
    """Same size and same date, but other content: that is a change."""
    path = project.after / "same.py"
    before = path.stat()
    path.write_text("SAME\n")
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert [change.path for change in project.propose().files] == ["same.py"]


def test_finding_by_the_start_of_an_id(project: Project) -> None:
    """Only the matching change sets are opened."""
    one, two = project.edit(), project.propose()
    assert project.store.matching(str(one.id)[:12]) == (one,)
    assert set(project.store.matching("")) == {one, two}
    assert project.store.matching("zzz") == ()
    assert len(project.store.recent(None)) == 2


def test_store_is_private_and_discarding_is_final(project: Project) -> None:
    """Old contents are nobody else's business."""
    found = project.edit()
    place = project.base / "changes" / str(found.id)
    assert place.stat().st_mode & 0o777 == 0o700
    assert {p.stat().st_mode & 0o777 for p in place.iterdir()} == {0o600}
    with pytest.raises(changes.ChangeError, match="still waiting"):
        project.store.forget(found.id)
    project.store.discard(found.id)
    with pytest.raises(changes.ChangeError, match="already discarded"):
        project.store.apply(found.id, found.digest)
    (project.base / "changes" / "junk").mkdir()
    assert len(project.store.recent()) == 1


@settings(max_examples=40, deadline=None)
@given(
    start=st.dictionaries(
        st.sampled_from(["a", "b", "d/c"]), st.binary(max_size=5), max_size=3
    ),
    end=st.dictionaries(
        st.sampled_from(["a", "b", "d/c", "d/e"]), st.binary(max_size=5), max_size=4
    ),
)
def test_any_change_applies_and_undoes_exactly(
    tmp_path_factory: pytest.TempPathFactory,
    start: dict[str, bytes],
    end: dict[str, bytes],
) -> None:
    """Whatever the difference, apply makes the end state and undo the start state."""
    base = tmp_path_factory.mktemp("any").resolve()
    for name, tree in (("real", start), ("before", start), ("after", end)):
        (base / name).mkdir()
        for path, data in tree.items():
            (base / name / path).parent.mkdir(exist_ok=True)
            (base / name / path).write_bytes(data)
    found, refused, contents = changes.compare(base / "before", base / "after")
    assert refused == ()
    if not found:
        assert start == end
        return
    made = changes.ChangeSet(
        id=uuid4(),
        title="x",
        folder=str(base / "real"),
        files=found,
        created_at=datetime.now(UTC),
    )
    store = changes.ChangeStore(base / "changes")
    store.save(made, contents)

    def present() -> dict[str, bytes]:
        """Return the real files."""
        root = base / "real"
        return {
            str(p.relative_to(root)): p.read_bytes()
            for p in root.rglob("*")
            if p.is_file()
        }

    store.apply(made.id, made.digest)
    assert present() == end
    store.undo(made.id)
    assert present() == start


def test_an_unreadable_untouched_copy_stops_everything(project: Project) -> None:
    """Otherwise every old file would be listed as brand new."""
    (project.before / "link").symlink_to("/etc/hosts")
    with pytest.raises(changes.ChangeError, match="untouched copy"):
        changes.compare(project.before, project.after)


def test_a_new_spelling_keeps_the_old_name(project: Project) -> None:
    """The Mac takes README.md and readme.md for one file. The content still changes."""
    (project.before / "README.md").write_text("old\n")
    (project.real / "README.md").write_text("old\n")
    (project.after / "README.md").unlink(missing_ok=True)
    (project.after / "readme.md").write_text("new\n")
    found = project.propose(tests_passed=True)
    assert [(c.path, c.kind.value) for c in found.files] == [("README.md", "modified")]
    assert found.refused == ("readme.md (only a new spelling of README.md)",)
    assert not found.is_calm
    project.store.apply(found.id, found.digest)
    assert sorted(os.listdir(project.real)) == ["README.md", "old.py", "same.py", "src"]
    assert (project.real / "README.md").read_text() == "new\n"
    project.store.undo(found.id)
    assert (project.real / "README.md").read_text() == "old\n"


def test_a_path_too_long_to_keep_is_refused(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Refused by name, not by a crash."""
    (project.after / "src/a-long-name.py").write_text("x")
    monkeypatch.setattr(changes, "_LONGEST", 10)
    found, refused, _contents = changes.compare(project.before, project.after)
    assert found == ()
    assert refused == ("src/a-long-name.py... (the path is too long)",)


def test_folders_nested_too_deep_are_named(project: Project) -> None:
    """The Mac cannot reach them by their whole path, but a program can make them."""
    folder = os.open(project.after, os.O_RDONLY)
    try:
        for _ in range(9):
            os.mkdir("d" * 120, dir_fd=folder)
            inner = os.open("d" * 120, os.O_RDONLY, dir_fd=folder)
            os.close(folder)
            folder = inner
        os.close(os.open("x.py", os.O_WRONLY | os.O_CREAT, 0o600, dir_fd=folder))
    finally:
        os.close(folder)
    found, refused, _contents = changes.compare(project.before, project.after)
    assert found == ()
    assert len(refused) == 1
    assert refused[0].startswith("d" * 120)


def test_big_files_are_counted_quickly(monkeypatch: pytest.MonkeyPatch) -> None:
    """The quick count agrees with the careful one where nothing moved, and with
    repeated lines it is exactly right."""
    plain = b"".join(b"line %d\n" % number for number in range(30))
    edited = plain.replace(b"line 3\n", b"three\n") + b"tail\n"
    careful = changes._lines(plain, edited)
    repeated = b"".join(b"%d\n" % (number % 7) for number in range(60))
    monkeypatch.setattr(changes, "_MOST_DIFF_LINES", 10)
    assert changes._lines(plain, edited) == careful == (2, 1)
    assert changes._lines(repeated, repeated.replace(b"3\n", b"x\n", 2)) == (2, 2)
    assert changes._lines(b"\xff", b"x") == (0, 0)
