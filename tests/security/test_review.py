"""The signature desk (R09.2, R09.3, R10.4, R12.2, R14.2; P05, P14)."""

import asyncio
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from fake_voice import eventually

from voi.execution import changes
from voi.ipc import protocol
from voi.memory import state_store
from voi.runtime import review
from voi.security import engine
from voi.security import models as security_models

pytestmark = pytest.mark.asyncio

SPOKEN = (2.0, 1.0)
BUTTON = security_models.Approval.BUTTON


class Desk:
    """A desk with one project, one window and a pair of ears."""

    def __init__(self, store: state_store.StateStore, base: Path) -> None:
        """Set the table."""
        self.base = base.resolve()
        self.project = self.base / "project"
        self.project.mkdir()
        (self.project / "app.py").write_text("old\n")
        self.permissions = engine.PermissionEngine(store)
        self.changes = changes.ChangeStore(self.base / "changes")
        self.arranged: set[str] = set()
        self.printed: list[str] = []
        self.shown: list[tuple[dict[str, Any], str]] = []
        self.present = True
        self.quiet = True
        self.reviewer = review.Reviewer(
            self.changes,
            lambda: self.permissions,
            (str(self.project),),
            arranged=lambda: self.arranged,
            arrange=self.arrange,
            show=self.printed.append,
        )
        self.reviewer.window = self
        self.reviewer.was_quiet = lambda _began, _ended: self.quiet

    async def show_review(self, head: dict[str, Any], text: str) -> bool:
        """Be the window."""
        if self.present:
            self.shown.append((head, text))
        return self.present

    def arrange(self, folder: str, on: bool) -> None:
        """Save a standing approval."""
        (self.arranged.add if on else self.arranged.discard)(folder)

    def propose(self, content: str = "new\n", **fields: Any) -> changes.ChangeSet:
        """Let a job want to change the project."""
        before, after = (self.base / f"{uuid4()}" for _ in range(2))
        for place, text in ((before, None), (after, content)):
            place.mkdir()
            old = (self.project / "app.py").read_text()
            (place / "app.py").write_text(old if text is None else text)
        found, refused, contents = changes.compare(before, after)
        made = changes.ChangeSet(
            id=uuid4(),
            title="Fix",
            folder=str(self.project),
            files=found,
            refused=refused,
            tests="The tests passed.",
            tests_passed=True,
            created_at=datetime.now(UTC),
        ).model_copy(update=fields)
        self.changes.save(made, contents)
        return made

    async def press(
        self,
        action: str,
        found: changes.ChangeSet,
        spoken: tuple[float, float] | None = None,
        **other: str,
    ) -> None:
        """Answer in the window, and wait for the desk to finish."""
        wish = {"id": str(found.id), "digest": found.digest} | other
        self.reviewer.hear(action, wish["id"], wish["digest"], spoken)
        await self.reviewer.finish()

    def state(self, change_id: UUID) -> str:
        """Return the state in the store."""
        return self.changes.get(change_id)[1].value

    @property
    def content(self) -> str:
        """Return what the real project says."""
        return (self.project / "app.py").read_text()


@pytest_asyncio.fixture
async def desk(store: state_store.StateStore, tmp_path: Path) -> Desk:
    """Return a desk."""
    return Desk(store, tmp_path)


async def test_apply_and_undo_with_the_buttons(desk: Desk) -> None:
    """The window shows the facts, and each answer is followed by the new truth."""
    found = desk.propose()
    facts = await desk.reviewer.open()
    assert facts["window_is_open"] is True
    assert facts["facts_from_voi"].startswith("1 file changed, and the tests passed.")
    head, text = desk.shown[-1]
    assert (head["state"], head["digest"], head["passed"]) == (
        "waiting",
        found.digest,
        True,
    )
    assert "-old\n+new" in text

    await desk.press("apply", found)
    assert (desk.content, desk.shown[-1][0]["state"]) == ("new\n", "applied")
    await desk.press("apply", found)  # An eager second click.
    assert "already applied" in desk.shown[-1][0]["note"]
    await desk.press("undo", found)
    assert (desk.content, desk.shown[-1][0]["state"]) == ("old\n", "undone")


async def test_discard_touches_nothing(desk: Desk) -> None:
    """Thrown away means thrown away."""
    found = desk.propose()
    await desk.reviewer.open(found.id)
    await desk.press("discard", found)
    await desk.press("apply", found)
    assert (desk.content, desk.state(found.id)) == ("old\n", "discarded")


async def test_only_what_the_window_shows_can_be_approved(desk: Desk) -> None:
    """A closed window, another set, a wrong fingerprint or an unknown wish: no."""
    found = desk.propose()
    other = desk.propose("other\n")
    await desk.press("apply", found)  # Never opened.
    await desk.reviewer.open(found.id)
    await desk.press("apply", other)
    await desk.press("apply", found, digest=other.digest)
    await desk.press("format-disk", found)
    await desk.press("close", found)
    await desk.press("apply", found)
    assert desk.content == "old\n"
    assert desk.state(found.id) == desk.state(other.id) == "waiting"


async def test_spoken_answers_need_silence_from_voi(desk: Desk) -> None:
    """Voi must not be able to talk itself into things."""
    found = desk.propose()
    await desk.reviewer.open(found.id)
    desk.quiet = False
    await desk.press("apply", found, SPOKEN)
    assert desk.content == "old\n"
    assert "did not count" in desk.printed[-1]
    desk.quiet = True
    await desk.press("apply", found, SPOKEN)
    assert desk.content == "new\n"


async def test_nobody_knows_about_silence_means_no(desk: Desk) -> None:
    """A desk without ears on Voi's own voice accepts no spoken answer."""
    lonely = review.Reviewer(
        desk.changes, lambda: desk.permissions, (str(desk.project),)
    )
    lonely.window = desk
    found = desk.propose()
    await lonely.open(found.id)
    lonely.hear("apply", str(found.id), found.digest, SPOKEN)
    await lonely.finish()
    assert desk.content == "old\n"


async def test_voice_cannot_approve_what_does_not_fit(desk: Desk) -> None:
    """Too long to show in full: the window says so, and speech does not count."""
    found = desk.propose("x" * 3000)
    await desk.reviewer.open(found.id)
    head, _ = desk.shown[-1]
    assert head["can_hear"] is False
    assert any("Not everything fits" in line for line in head["warnings"])
    await desk.press("apply", found, SPOKEN)
    assert desk.content == "old\n"


async def test_voice_cannot_approve_when_file_list_is_truncated(desk: Desk) -> None:
    """More than 60 files omits names from the window, so speech must not count."""
    before, after = (desk.base / f"{uuid4()}" for _ in range(2))
    before.mkdir()
    after.mkdir()
    for number in range(65):
        (after / f"f{number}.txt").write_text("x\n")
    found_files, refused, contents = changes.compare(before, after)
    made = changes.ChangeSet(
        id=uuid4(),
        title="Many",
        folder=str(desk.project),
        files=found_files,
        refused=refused,
        tests="The tests passed.",
        tests_passed=True,
        created_at=datetime.now(UTC),
    )
    desk.changes.save(made, contents)
    await desk.reviewer.open(made.id)
    head, _ = desk.shown[-1]
    assert head["can_hear"] is False
    assert any("Not everything fits" in line for line in head["warnings"])
    await desk.press("apply", made, SPOKEN)
    assert desk.state(made.id) == "waiting"


async def test_standing_approval_is_for_buttons_to_set(desk: Desk) -> None:
    """Not for speech. Taking it back works at once."""
    found = desk.propose()
    await desk.reviewer.open(found.id)
    await desk.press("always", found, SPOKEN)
    assert desk.arranged == set()
    assert await desk.reviewer.settle(found) is False
    await desk.press("always", found)
    assert desk.shown[-1][0]["always"] is True
    assert await desk.reviewer.settle(found) is True
    assert desk.content == "new\n"

    later = desk.propose("later\n")
    await desk.reviewer.open(later.id)
    await desk.press("ask", later)
    assert await desk.reviewer.settle(later) is False
    assert desk.content == "new\n"


async def test_standing_approval_goes_past_the_engine(
    desk: Desk, store: state_store.StateStore
) -> None:
    """Not outside your places, and not during an emergency stop. Both are recorded.

    Taking one back always works, because it only removes power.
    """
    found = desk.propose()
    elsewhere = desk.propose(folder="/somewhere/else")
    await desk.reviewer.open(elsewhere.id)
    await desk.press("always", elsewhere)
    assert desk.arranged == set()
    await desk.reviewer.open(found.id)
    await desk.press("always", found)
    assert desk.arranged == {str(desk.project)}
    await desk.permissions.engage_emergency()
    await desk.press("ask", found)
    assert desk.arranged == set()
    await desk.press("always", found)
    assert desk.arranged == set()
    async with store.connection.execute(
        "SELECT tool, decision FROM audit_log WHERE action = 'arrange'"
    ) as rows:
        assert [tuple(row) for row in await rows.fetchall()] == [
            ("changes.always", "deny"),
            ("changes.always", "allow"),
            ("changes.ask", "allow"),
            ("changes.always", "deny"),
        ]


async def test_the_window_always_gets_a_message_that_fits(desk: Desk) -> None:
    """Sixty long names in a non-Latin script used to be too big for the line."""
    before, after = (desk.base / f"{uuid4()}" for _ in range(2))
    before.mkdir()
    place = after / ("\u754c" * 80) / ("\u754c" * 80)
    place.mkdir(parents=True)
    for number in range(60):
        (place / f"{number}{chr(0x1F600) * 30}").write_text("x\n")
    found, refused, contents = changes.compare(before, after)
    made = changes.ChangeSet(
        id=uuid4(),
        title="\u754c" * 200,
        folder=str(desk.project),
        files=found,
        refused=refused,
        created_at=datetime.now(UTC),
    )
    desk.changes.save(made, contents)
    await desk.reviewer.open(made.id)
    head, text = desk.shown[-1]
    protocol.pack({"type": "review", **head})
    protocol.pack({"type": "review_text", "text": text[:5000]})
    assert head["total"] == 60
    if len(head["files"]) < 60:
        assert head["can_hear"] is False


async def test_two_answers_at_once_are_one_after_the_other(desk: Desk) -> None:
    """Apply and discard in the same moment: exactly one of them wins."""
    found = desk.propose()
    await desk.reviewer.open(found.id)
    for action in ("apply", "discard"):
        desk.reviewer.hear(action, str(found.id), found.digest, None)
    await desk.reviewer.finish()
    assert desk.state(found.id) in {"applied", "discarded"}
    assert (desk.content == "new\n") is (desk.state(found.id) == "applied")


async def test_standing_approval_never_covers_odd_changes(desk: Desk) -> None:
    """Failed tests, refused items or a file you changed meanwhile: it waits."""
    desk.arranged = {str(desk.project)}
    assert not await desk.reviewer.settle(desk.propose(tests_passed=False))
    assert not await desk.reviewer.settle(desk.propose(refused=("link",)))
    drifted = desk.propose()
    (desk.project / "app.py").write_text("mine")
    assert not await desk.reviewer.settle(drifted)
    assert "Not applied automatically" in desk.printed[-1]
    assert (desk.content, desk.state(drifted.id)) == ("mine", "waiting")


async def test_broken_settings_mean_no_standing_approval(desk: Desk) -> None:
    """If it cannot be read, it does not exist."""

    def broken() -> set[str]:
        """Fail."""
        raise OSError

    made = review.Reviewer(
        desk.changes,
        lambda: desk.permissions,
        (str(desk.project),),
        arranged=broken,
    )
    assert await made.settle(desk.propose()) is False


async def test_emergency_stop_and_foreign_folders_block_changes(desk: Desk) -> None:
    """No applying and no undoing while the red button is pressed."""
    found = desk.propose()
    elsewhere = desk.propose(folder="/somewhere/else")
    with pytest.raises(changes.ChangeError, match="not allowed"):
        await desk.reviewer.apply(elsewhere.id, elsewhere.digest, BUTTON)
    await desk.permissions.engage_emergency()
    for action in ("apply", "undo"):
        await desk.reviewer.open(found.id)
        await desk.press(action, found)
        assert "not allowed" in desk.shown[-1][0]["note"]
    assert (desk.content, desk.state(found.id)) == ("old\n", "waiting")


async def test_decisions_are_recorded_without_paths(
    desk: Desk, store: state_store.StateStore
) -> None:
    """The audit says who said yes, and not where."""
    found = desk.propose()
    await desk.reviewer.apply(found.id, found.digest, BUTTON)
    async with store.connection.execute("SELECT * FROM audit_log") as rows:
        records = repr(list(await rows.fetchall()))
    assert "changes.button" in records
    assert str(desk.project) not in records


async def test_opening_explains_itself(desk: Desk) -> None:
    """Nothing there, gone, or nobody to draw it. And the newest waiting set first."""
    assert "no changes yet" in (await desk.reviewer.open())["error"]
    assert "cannot be shown" in (await desk.reviewer.open(uuid4()))["error"]
    found = desk.propose()
    desk.present = False
    assert (await desk.reviewer.open())["window_is_open"] is False
    await desk.press("apply", found)
    assert desk.content == "old\n"
    desk.reviewer.window = None
    assert (await desk.reviewer.open())["window_is_open"] is False
    desk.changes.discard(found.id)
    assert (await desk.reviewer.open())["state"] == "discarded"


async def test_closing_voi_waits_for_an_apply(desk: Desk) -> None:
    """A click is finished, not cut in half."""
    found = desk.propose()
    await desk.reviewer.open(found.id)
    desk.reviewer.hear("apply", str(found.id), found.digest, None)
    await asyncio.sleep(0)
    await desk.reviewer.finish()
    await eventually(lambda: desk.content == "new\n")
