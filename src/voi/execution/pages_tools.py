"""Three tools that let a job write its result into Pages, beside you.

Claude gets exactly these, and no way to run its own scripts against your Mac:

- ``pages_start(title)``: a new Pages document with a title, in free space beside the
  window you work in, without taking focus (``context.free_space``).
- ``pages_write(style, text)``: adds headings, paragraphs, bullets or sources at the
  end.
- ``pages_finish(name)``: saves it into the job's working folder, from where it comes
  out with the job's other results. The document stays open for you.

One document per job. Voi decides where it is saved and how it looks; Claude decides
only the words. The text is passed to Pages as data, never as a script. Every step asks
the permission engine first, so the emergency stop ends the writing.

Requirements: R09, R12.1, R13.2, R20.
"""

import asyncio
import re
from collections.abc import Awaitable, Callable, Mapping
from pathlib import Path
from typing import Any, Final, Protocol

from voi.agents import toolserver
from voi.context import free_space
from voi.ipc import companion

__all__ = ["STYLES", "TOOL", "PagesBench", "PagesLine"]

TOOL: Final[str] = "pages.write"
"""The tool name a grant must allow."""

STYLES: Final[Mapping[str, tuple[str, int, str]]] = {
    "heading": ("HelveticaNeue-Bold", 16, ""),
    "paragraph": ("HelveticaNeue", 12, ""),
    "bullet": ("HelveticaNeue", 12, "• "),
    "source": ("HelveticaNeue-Italic", 10, ""),
}
"""What each style looks like: font, size in points, and what goes in front."""

TITLE: Final[tuple[str, int]] = ("HelveticaNeue-Bold", 24)
WANTED: Final[free_space.Size] = free_space.Size(720, 960)
SMALLEST: Final[free_space.Size] = free_space.Size(480, 400)
MOST_PARAGRAPHS: Final[int] = 400
MOST_TEXT: Final[int] = 4_000
"""Characters in one ``pages_write``. Longer text is split over several calls."""
_NAME: Final[re.Pattern[str]] = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,59}")
"""A file name without a path or an ending: Voi adds ``.pages`` itself."""
_SAVE_LOOKS: Final[int] = 100
"""How often to look for the saved file, a tenth of a second apart."""


class PagesLine(Protocol):
    """What the Swift app offers. In real life, ``ipc.companion.Companion``."""

    async def ask_layout(
        self,
    ) -> tuple[list[free_space.Rect], free_space.Rect | None] | None:
        """Displays and the front window, or ``None``."""
        ...

    async def pages_new(self) -> str:
        """A new document's identifier. Raises ``PagesError``."""
        ...

    async def pages_add(self, document: str, text: str, font: str, size: int) -> None:
        """One paragraph at the end. Raises ``PagesError``."""
        ...

    async def pages_show(self, document: str, frame: free_space.Rect) -> None:
        """Place and show the window without focus. Raises ``PagesError``."""
        ...

    async def pages_save(self, document: str, path: Path) -> None:
        """Ask for a save at ``path``. Raises ``PagesError``."""
        ...


class PagesBench:
    """The Pages tools of one job."""

    def __init__(
        self,
        line: PagesLine,
        work: Path,
        allow: Callable[[str], Awaitable[None]],
        exists: Callable[[Path], Awaitable[bool]] | None = None,
        wait: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        """Remember the app, the working folder, and who allows each step.

        ``allow`` gets a short summary and raises ``toolserver.ToolError`` for a no.
        ``exists`` and ``wait`` look for the saved file; tests replace them.
        """
        self._line = line
        self._work = work
        self._allow = allow
        self._exists = exists or _exists
        self._wait = wait or _pause
        self._document: str | None = None
        self._paragraphs = 0
        self._saved: Path | None = None

    @property
    def tools(self) -> tuple[toolserver.Tool, ...]:
        """``pages_start``, ``pages_write`` and ``pages_finish``."""

        def form(**fields: Mapping[str, Any]) -> dict[str, Any]:
            """Return a closed form with these fields, all required."""
            return {
                "type": "object",
                "properties": fields,
                "required": list(fields),
                "additionalProperties": False,
            }

        text = {"type": "string"}
        return (
            toolserver.Tool(
                "pages_start",
                "Start the result as a new Pages document beside the user, with a"
                " title. Only when the user wants the result in Pages. Once a job.",
                form(title=text),
                self.start,
            ),
            toolserver.Tool(
                "pages_write",
                "Add text at the end of the Pages document. Each line becomes one"
                " paragraph in the style chosen. Write in reading order: headings,"
                " paragraphs, bullets, and sources at the end.",
                form(style={"enum": list(STYLES)}, text=text),
                self.write,
            ),
            toolserver.Tool(
                "pages_finish",
                "Save the Pages document under a short file name, without an ending."
                " It comes out with the job's results and stays open for the user.",
                form(name=text),
                self.finish,
            ),
        )

    async def start(self, given: dict[str, Any]) -> str:
        """Make the document with its title, and show it beside the user."""
        title = given.get("title")
        if not isinstance(title, str) or not 0 < len(title) <= 120:
            raise toolserver.ToolError("Give a title of 1 to 120 characters.")
        if not title.isprintable():
            raise toolserver.ToolError("The title must be one line of plain text.")
        if self._document is not None:
            raise toolserver.ToolError("This job has a Pages document already.")
        await self._allow("start a Pages document")
        try:
            self._document = await self._line.pages_new()
            await self._line.pages_add(self._document, title, *TITLE)
            self._paragraphs = 1
            where = await self._show(self._document)
        except companion.PagesError as error:
            raise toolserver.ToolError(str(error)) from None
        return f"Started '{title}'. {where}"

    async def write(self, given: dict[str, Any]) -> str:
        """Add the text, one paragraph per line, in the chosen style."""
        document = self._open()
        style, text = given.get("style"), given.get("text")
        if not isinstance(style, str) or style not in STYLES:
            raise toolserver.ToolError(f"Choose a style: {', '.join(STYLES)}.")
        if not isinstance(text, str) or len(text) > MOST_TEXT:
            raise toolserver.ToolError(f"Give text of at most {MOST_TEXT} characters.")
        if not all(c.isprintable() or c == "\n" for c in text):
            raise toolserver.ToolError("The text has invisible characters.")
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        if not lines:
            raise toolserver.ToolError("There is nothing to write.")
        if self._paragraphs + len(lines) > MOST_PARAGRAPHS:
            raise toolserver.ToolError("The document is full. Finish it.")
        await self._allow("write in a Pages document")
        font, size, before = STYLES[style]
        try:
            for line in lines:
                await self._line.pages_add(document, before + line, font, size)
                self._paragraphs += 1
        except companion.PagesError as error:
            raise toolserver.ToolError(str(error)) from None
        return f"Added {len(lines)} paragraphs."

    async def finish(self, given: dict[str, Any]) -> str:
        """Save the document into the working folder, once."""
        document = self._open()
        name = given.get("name")
        if not isinstance(name, str) or not _NAME.fullmatch(name):
            raise toolserver.ToolError(
                "Give a name of letters, digits, spaces, - and _, without an ending."
            )
        await self._allow("save a Pages document")
        target = await self._free_name(name)
        try:
            await self._line.pages_save(document, target)
        except companion.PagesError as error:
            raise toolserver.ToolError(str(error)) from None
        for _ in range(_SAVE_LOOKS):
            if await self._exists(target):
                self._saved = target
                return (
                    f"Saved as {target.name}. It comes out with the job's results, and"
                    " stays open beside the user."
                )
            await self._wait()
        raise toolserver.ToolError("The saved file did not appear. Try once more.")

    def _open(self) -> str:
        """The document, if it is started and not yet saved."""
        if self._saved is not None:
            raise toolserver.ToolError("The document is saved and now the user's.")
        if self._document is None:
            raise toolserver.ToolError("Call pages_start first.")
        return self._document

    async def _show(self, document: str) -> str:
        """Put the window in free space, or behind the user's window. Say where."""
        layout = await self._line.ask_layout()
        if layout is None:
            return "It was not shown, because the screen could not be measured."
        spot = free_space.place(layout[0], layout[1], WANTED, SMALLEST)
        await self._line.pages_show(document, spot.frame)
        if spot.where is free_space.Where.BEHIND:
            return "It waits behind the user's window, for lack of room."
        return "It is open beside the user's window, without taking focus."

    async def _free_name(self, name: str) -> Path:
        """``name.pages`` in the working folder, numbered if it is taken."""
        target = self._work / f"{name}.pages"
        number = 2
        while await self._exists(target):
            target = self._work / f"{name} {number}.pages"
            number += 1
        return target


async def _exists(path: Path) -> bool:
    """Whether the file is there, asked off the event loop."""
    return await asyncio.to_thread(path.exists)


async def _pause() -> None:
    """A tenth of a second."""
    await asyncio.sleep(0.1)
