"""Tests for the Pages tools a job may use."""

import asyncio
from pathlib import Path
from typing import Any

import pytest

from voi.agents import toolserver
from voi.context import free_space
from voi.execution import pages_tools
from voi.ipc import companion

pytestmark = pytest.mark.asyncio

SCREEN = free_space.Rect(0, 30, 1920, 1050)
LEFT_HALF = free_space.Rect(0, 30, 960, 1050)


class FakePages:
    """Pages, remembering everything, and saving by creating the file."""

    def __init__(self) -> None:
        """An empty Pages with a user working on the left half of the screen."""
        self.layout: tuple[list[free_space.Rect], free_space.Rect | None] | None = (
            [SCREEN],
            LEFT_HALF,
        )
        self.paragraphs: list[tuple[str, str, int]] = []
        self.shown: list[free_space.Rect] = []
        self.saved: list[Path] = []
        self.made = 0
        self.problem: str | None = None
        self.writes_file = True

    async def ask_layout(
        self,
    ) -> tuple[list[free_space.Rect], free_space.Rect | None] | None:
        """Where things are."""
        return self.layout

    async def pages_new(self) -> str:
        """Make a document, or fail."""
        if self.problem:
            raise companion.PagesError(self.problem)
        self.made += 1
        return f"D{self.made}"

    async def pages_add(self, document: str, text: str, font: str, size: int) -> None:
        """Add a paragraph, or fail."""
        if self.problem:
            raise companion.PagesError(self.problem)
        assert document == "D1"
        self.paragraphs.append((text, font, size))

    async def pages_show(self, document: str, frame: free_space.Rect) -> None:
        """Show the window."""
        self.shown.append(frame)

    async def pages_save(self, document: str, path: Path) -> None:
        """Save by making the file, unless told not to."""
        if self.problem:
            raise companion.PagesError(self.problem)
        self.saved.append(path)
        if self.writes_file:
            await asyncio.to_thread(path.write_bytes, b"PK")


class Bench:
    """The tools with a fake Pages and a permission engine that can say no."""

    def __init__(self, work: Path) -> None:
        """Ready, allowed, with nothing written."""
        self.pages = FakePages()
        self.allowed: list[str] = []
        self.refuse = False
        self.work = work

        async def allow(summary: str) -> None:
            """Record, and refuse if told."""
            if self.refuse:
                raise toolserver.ToolError("Voi does not allow this: emergency stop.")
            self.allowed.append(summary)

        async def no_wait() -> None:
            """Do not wait in tests."""

        self.tools = pages_tools.PagesBench(self.pages, work, allow, wait=no_wait)

    async def call(self, tool_name: str, /, **given: Any) -> str:
        """Call a tool by name, as Claude would."""
        (tool,) = [t for t in self.tools.tools if t.name == tool_name]
        return await tool.work(given)


@pytest.fixture
def bench(tmp_path: Path) -> Bench:
    """A fresh bench in an empty working folder."""
    return Bench(tmp_path)


async def test_three_tools_with_closed_forms(bench: Bench) -> None:
    """Exactly three tools, none accepting extra fields."""
    tools = bench.tools.tools
    assert [t.name for t in tools] == ["pages_start", "pages_write", "pages_finish"]
    assert all(t.schema["additionalProperties"] is False for t in tools)
    assert set(tools[1].schema["properties"]["style"]["enum"]) == set(
        pages_tools.STYLES
    )


async def test_start_titles_and_places_the_document(bench: Bench) -> None:
    """A title in big letters, and a window on the free right half."""
    said = await bench.call("pages_start", title="Three reports in brief")
    assert bench.pages.paragraphs == [("Three reports in brief", *pages_tools.TITLE)]
    assert bench.pages.shown == [free_space.Rect(968, 30, 720, 960)]
    assert "beside" in said
    assert bench.allowed == ["start a Pages document"]


async def test_start_without_room_puts_it_behind_and_says_so(bench: Bench) -> None:
    """With the user's window filling the screen, the document waits behind it."""
    bench.pages.layout = ([SCREEN], SCREEN)
    said = await bench.call("pages_start", title="Brief")
    assert bench.pages.shown == [SCREEN]
    assert "behind" in said


async def test_start_without_a_layout_does_not_show(bench: Bench) -> None:
    """Without knowing the screen, nothing is moved, and that is said."""
    bench.pages.layout = None
    said = await bench.call("pages_start", title="Brief")
    assert bench.pages.shown == []
    assert "not shown" in said


async def test_only_one_document_per_job(bench: Bench) -> None:
    """A second start is refused."""
    await bench.call("pages_start", title="One")
    with pytest.raises(toolserver.ToolError, match="already"):
        await bench.call("pages_start", title="Two")
    assert bench.pages.made == 1


@pytest.mark.parametrize("title", ["", "x" * 121, "Two\nlines", "Bell\x07", 5, None])
async def test_odd_titles_are_refused(bench: Bench, title: Any) -> None:
    """One plain line of at most 120 characters."""
    with pytest.raises(toolserver.ToolError):
        await bench.call("pages_start", title=title)
    assert bench.pages.made == 0


async def test_writing_styles_and_lines(bench: Bench) -> None:
    """Each line becomes one paragraph; bullets get a dot; blank lines are skipped."""
    await bench.call("pages_start", title="Brief")
    said = await bench.call(
        "pages_write", style="bullet", text="First point\n\n  Second point  "
    )
    await bench.call("pages_write", style="heading", text="Sources")
    await bench.call("pages_write", style="source", text='Report "A" & co, page 4')
    assert bench.pages.paragraphs[1:] == [
        ("• First point", "HelveticaNeue", 12),
        ("• Second point", "HelveticaNeue", 12),
        ("Sources", "HelveticaNeue-Bold", 16),
        ('Report "A" & co, page 4', "HelveticaNeue-Italic", 10),
    ]
    assert "2 paragraphs" in said


async def test_writing_before_starting_is_refused(bench: Bench) -> None:
    """There is no document yet."""
    with pytest.raises(toolserver.ToolError, match="pages_start"):
        await bench.call("pages_write", style="paragraph", text="Hello")


@pytest.mark.parametrize(
    "given",
    [
        {"style": "shout", "text": "Hi"},
        {"style": "paragraph", "text": ""},
        {"style": "paragraph", "text": "\n \n"},
        {"style": "paragraph", "text": "x" * 4001},
        {"style": "paragraph", "text": "tab\tand\x1b[2J escape"},
        {"style": "paragraph"},
        {"text": "Hi"},
    ],
)
async def test_odd_writing_is_refused(bench: Bench, given: dict[str, Any]) -> None:
    """Unknown styles, nothing to write, too much, and invisible characters."""
    await bench.call("pages_start", title="Brief")
    with pytest.raises(toolserver.ToolError):
        await bench.call("pages_write", **given)
    assert len(bench.pages.paragraphs) == 1


async def test_a_document_has_a_last_page(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Writing stops at the most paragraphs, with a clear message, before Pages."""
    monkeypatch.setattr(pages_tools, "MOST_PARAGRAPHS", 3)
    await bench.call("pages_start", title="Brief")
    await bench.call("pages_write", style="paragraph", text="a\nb")
    with pytest.raises(toolserver.ToolError, match="full"):
        await bench.call("pages_write", style="paragraph", text="c")
    assert len(bench.pages.paragraphs) == 3


async def test_finish_saves_into_the_working_folder(bench: Bench) -> None:
    """The file lands in the room, named as asked, and comes out with the results."""
    await bench.call("pages_start", title="Brief")
    said = await bench.call("pages_finish", name="Reports summary")
    assert bench.pages.saved == [bench.work / "Reports summary.pages"]
    assert "Reports summary.pages" in said


async def test_an_existing_name_gets_a_number(bench: Bench) -> None:
    """Nothing already in the folder is overwritten."""
    (bench.work / "Brief.pages").write_bytes(b"old")
    await bench.call("pages_start", title="Brief")
    await bench.call("pages_finish", name="Brief")
    assert bench.pages.saved == [bench.work / "Brief 2.pages"]
    assert (bench.work / "Brief.pages").read_bytes() == b"old"


@pytest.mark.parametrize(
    "name", ["", "../escape", "a/b", ".hidden", "x" * 61, "Brief.pages", "tab\there"]
)
async def test_odd_names_are_refused(bench: Bench, name: str) -> None:
    """Letters, digits, spaces, dashes and underscores; no paths, no endings."""
    await bench.call("pages_start", title="Brief")
    with pytest.raises(toolserver.ToolError):
        await bench.call("pages_finish", name=name)
    assert bench.pages.saved == []


async def test_finish_once_and_then_no_more_writing(bench: Bench) -> None:
    """After saving, the document is the user's."""
    await bench.call("pages_start", title="Brief")
    await bench.call("pages_finish", name="Brief")
    with pytest.raises(toolserver.ToolError, match="saved"):
        await bench.call("pages_write", style="paragraph", text="More")
    with pytest.raises(toolserver.ToolError, match="saved"):
        await bench.call("pages_finish", name="Again")


async def test_finish_before_start_is_refused(bench: Bench) -> None:
    """Nothing to save."""
    with pytest.raises(toolserver.ToolError, match="pages_start"):
        await bench.call("pages_finish", name="Brief")


async def test_a_save_that_never_appears_is_reported(bench: Bench) -> None:
    """If Pages does not write the file, Claude is told, and may try again."""
    bench.pages.writes_file = False
    await bench.call("pages_start", title="Brief")
    with pytest.raises(toolserver.ToolError, match="did not appear"):
        await bench.call("pages_finish", name="Brief")
    bench.pages.writes_file = True
    assert "Brief" in await bench.call("pages_finish", name="Brief")


async def test_pages_problems_reach_claude(bench: Bench) -> None:
    """The app's reason is passed on as a tool error."""
    bench.pages.problem = "Voi may not control Pages."
    with pytest.raises(toolserver.ToolError, match="may not control"):
        await bench.call("pages_start", title="Brief")


async def test_every_step_asks_first(bench: Bench) -> None:
    """The permission engine sees each step; a no stops it before Pages does."""
    await bench.call("pages_start", title="Brief")
    await bench.call("pages_write", style="paragraph", text="Hi")
    bench.refuse = True
    with pytest.raises(toolserver.ToolError, match="emergency"):
        await bench.call("pages_write", style="paragraph", text="More")
    with pytest.raises(toolserver.ToolError, match="emergency"):
        await bench.call("pages_finish", name="Brief")
    assert bench.allowed == ["start a Pages document", "write in a Pages document"]
    assert bench.pages.saved == []


async def test_the_real_file_check_is_used_by_default(tmp_path: Path) -> None:
    """Without replacements, the file system and a short pause are used."""
    pages = FakePages()

    async def allow(_summary: str) -> None:
        """Allow everything."""

    tools = pages_tools.PagesBench(pages, tmp_path, allow)
    await tools.start({"title": "Brief"})
    assert "Brief.pages" in await tools.finish({"name": "Brief"})


@pytest.mark.parametrize("step", ["pages_write", "pages_finish"])
async def test_pages_failing_midway_reaches_claude(bench: Bench, step: str) -> None:
    """A Pages that stops answering after the start is reported as such."""
    await bench.call("pages_start", title="Brief")
    bench.pages.problem = "Pages did not answer in time."
    given = {"style": "paragraph", "text": "Hi"} if step == "pages_write" else {}
    with pytest.raises(toolserver.ToolError, match="did not answer"):
        await bench.call(step, **(given or {"name": "Brief"}))


async def test_the_real_pause_between_looks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without replacements, Voi pauses between looks for the file, then gives up."""
    monkeypatch.setattr(pages_tools, "_SAVE_LOOKS", 2)
    pages = FakePages()
    pages.writes_file = False

    async def allow(_summary: str) -> None:
        """Allow everything."""

    tools = pages_tools.PagesBench(pages, tmp_path, allow)
    await tools.start({"title": "Brief"})
    with pytest.raises(toolserver.ToolError, match="did not appear"):
        await tools.finish({"name": "Brief"})
