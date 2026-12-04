"""Voi's browser window beside yours, without a real Chrome (D-101).

The real Chrome is tried in ``tests/security/test_browser.py``. These check each part
on its own: the command line, the process number, where the tab's window goes, and the
pause while you work in that window.
"""

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest

from voi.agents import toolserver
from voi.browser import chrome, gate, pages, worker
from voi.context import free_space

SCREEN = free_space.Rect(0, 30, 1920, 1050)
LEFT_HALF = free_space.Rect(0, 30, 960, 1050)


# --- The command line -----------------------------------------------------------------


def test_a_shown_browser_starts_without_a_window() -> None:
    """Shown: not headless, no window at the start, and no first address to open one."""
    line = chrome._command("chrome", Path("/p"), 9, ("--extra",), shown=True)
    assert "--no-startup-window" in line
    assert not any(word.startswith("--headless") for word in line)
    assert not any(word.startswith("--window-size") for word in line)
    assert "about:blank" not in line
    assert line[-1] == "--extra"


def test_a_hidden_browser_is_as_before() -> None:
    """Hidden: headless, a fixed page size, and a blank first page."""
    line = chrome._command("chrome", Path("/p"), 9, (), shown=False)
    assert "--headless=new" in line
    assert "--window-size=1280,1600" in line
    assert "--no-startup-window" not in line
    assert line[-1] == "about:blank"


@pytest.mark.parametrize("shown", [True, False])
def test_both_keep_every_wall(shown: bool) -> None:
    """The pipe, the profile, the gate and the name rules stay either way."""
    line = chrome._command("chrome", Path("/p"), 9, (), shown=shown)
    assert line[0] == "chrome"
    for word in (
        "--remote-debugging-pipe",
        "--user-data-dir=/p",
        "--proxy-server=http://127.0.0.1:9",
        "--disable-extensions",
        "--deny-permission-prompts",
        "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1",
    ):
        assert word in line


# --- The process number ---------------------------------------------------------------


async def _asked(answer: dict[str, Any]) -> int | None:
    """Ask a Chrome on a fake pipe for its number, and give it this answer."""
    sent: list[bytes] = []
    was_sent = asyncio.Event()

    def send(message: bytes) -> None:
        """Keep the message and say so."""
        sent.append(message)
        was_sent.set()

    browser = chrome.Chrome(send)
    reader = asyncio.StreamReader()
    listening = asyncio.ensure_future(browser.receive(reader))
    asking = asyncio.ensure_future(browser.process())
    await was_sent.wait()
    order = json.loads(sent[0][:-1])
    assert order["method"] == "SystemInfo.getProcessInfo"
    reader.feed_data(json.dumps({"id": order["id"], **answer}).encode() + b"\0")
    found = await asking
    reader.feed_eof()
    await listening
    return found


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("answer", "number"),
    [
        (
            {
                "result": {
                    "processInfo": [
                        {"type": "renderer", "id": 7},
                        {"type": "browser", "id": 4242},
                    ]
                }
            },
            4242,
        ),
        ({"result": {"processInfo": [{"type": "renderer", "id": 7}]}}, None),
        ({"result": {"processInfo": [{"type": "browser", "id": 0}]}}, None),
        ({"result": {"processInfo": [{"type": "browser", "id": True}]}}, None),
        ({"result": {"processInfo": [{"type": "browser", "id": "4242"}]}}, None),
        ({"result": {"processInfo": ["browser", {"type": "browser", "id": 5}]}}, 5),
        ({"result": {"processInfo": "browser"}}, None),
        ({"result": {}}, None),
        ({"error": {"message": "no"}}, None),
    ],
)
async def test_the_browser_process_number(
    answer: dict[str, Any], number: int | None
) -> None:
    """Only the main process, by a real whole number. A refusal means unknown."""
    assert await _asked(answer) == number


# --- Where the window goes ------------------------------------------------------------


class Screen:
    """The Voi app, with a layout and a front process."""

    def __init__(
        self,
        layout: tuple[list[free_space.Rect], free_space.Rect | None] | None,
    ) -> None:
        """Remember the layout; nobody is in front yet."""
        self.layout = layout
        self.front: int | None = None

    async def ask_layout(
        self,
    ) -> tuple[list[free_space.Rect], free_space.Rect | None] | None:
        """Where things are."""
        return self.layout

    async def front_process(self) -> int | None:
        """Who is in front."""
        return self.front


@pytest.mark.asyncio
async def test_no_app_no_window() -> None:
    """Without the Voi app, the browser stays invisible, as before."""
    assert await worker.where_to(None) is None


@pytest.mark.asyncio
async def test_an_unmeasured_screen_gives_no_window() -> None:
    """If the app cannot say where things are, nothing is shown."""
    assert await worker.where_to(Screen(None)) is None


@pytest.mark.asyncio
async def test_the_window_goes_beside_yours() -> None:
    """With your window on the left half, Voi's goes in the free right half."""
    spot = await worker.where_to(Screen(([SCREEN], LEFT_HALF)))
    assert spot is not None
    assert spot.where is free_space.Where.BESIDE
    # The gap is 952 points wide after the margin, so the window shrinks to fit it.
    assert spot.frame == free_space.Rect(968, 30, 952, 1050)


@pytest.mark.asyncio
async def test_without_room_it_goes_behind_yours() -> None:
    """A window filling the screen leaves no room beside it."""
    spot = await worker.where_to(Screen(([SCREEN], SCREEN)))
    assert spot is not None
    assert spot.where is free_space.Where.BEHIND


# --- The tab's window and the pause ---------------------------------------------------


class Browser:
    """A Chrome that answers just enough to open a tab and read a page."""

    def __init__(self) -> None:
        """No orders yet."""
        self.orders: list[tuple[str, dict[str, Any]]] = []
        self.page = {
            "url": "https://shop.example/tea",
            "title": "Tea",
            "text": "Green tea, 4 euros. " * 200,
            "things": [],
            "frames": [],
        }

    async def ask(self, method: str, session: str = "", **details: Any) -> Any:
        """Note the order and answer it."""
        self.orders.append((method, details))
        match method:
            case "Target.createTarget":
                return {"targetId": "tab"}
            case "Target.attachToTarget":
                return {"sessionId": "s"}
            case "Page.getFrameTree":
                return {"frameTree": {"frame": {"id": "main"}}}
            case "Page.createIsolatedWorld":
                return {"executionContextId": 1}
            case "Runtime.evaluate":
                return {"result": {"value": json.dumps(self.page)}}
        return {}

    def methods(self) -> list[str]:
        """The orders, by name."""
        return [method for method, _details in self.orders]


async def _no(*_args: Any) -> bool:
    """Approve nothing."""
    return False


@pytest.mark.asyncio
async def test_the_tab_opens_in_a_window_in_the_background() -> None:
    """With a place, the tab gets its own window there, without taking focus."""
    browser = Browser()
    page = pages.Pages(
        browser,  # type: ignore[arg-type]
        gate.Gate(["shop.example"]),
        _no,
        window=free_space.Rect(968.4, 30, 900.9, 1000),
    )
    await page.begin()
    (made,) = [d for m, d in browser.orders if m == "Target.createTarget"]
    assert made == {
        "url": "about:blank",
        "newWindow": True,
        "background": True,
        "left": 969,
        "top": 30,
        "width": 900,
        "height": 1000,
    }


@pytest.mark.asyncio
async def test_without_a_place_the_tab_is_as_before() -> None:
    """No place, no window of its own."""
    browser = Browser()
    page = pages.Pages(browser, gate.Gate(["shop.example"]), _no)  # type: ignore[arg-type]
    await page.begin()
    (made,) = [d for m, d in browser.orders if m == "Target.createTarget"]
    assert made == {"url": "about:blank"}


class Watched:
    """A page whose window you are in for a while, and a note of everything."""

    def __init__(self, looks_in: int) -> None:
        """You leave after ``looks_in`` looks."""
        self.browser = Browser()
        self.left = looks_in
        self.notes: list[tuple[str, str]] = []
        self.turn_free: list[bool] = []
        self.page = pages.Pages(
            self.browser,  # type: ignore[arg-type]
            gate.Gate(["shop.example"]),
            _no,
            lambda kind, place: self.notes.append((kind, place)),
            yours=self.yours,
            pause=self.pause,
        )
        self.page._frame, self.page._target, self.page._session = "main", "tab", "s"
        self.page._loaded.set()
        self.tools = {tool.name: tool.work for tool in self.page.tools}

    async def yours(self) -> bool:
        """Whether you are still in the window."""
        return self.left > 0

    async def pause(self) -> None:
        """One look less; and note whether the turn was free meanwhile."""
        self.turn_free.append(not self.page.turn.locked())
        self.left -= 1


@pytest.fixture(autouse=True)
def _no_settling(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pages settle at once in these tests."""
    monkeypatch.setattr(pages, "_SETTLE_SECONDS", 0)


@pytest.mark.asyncio
async def test_a_step_waits_while_you_are_in_the_window() -> None:
    """Nothing is done while you are there, and the turn is free for a takeover."""
    watched = Watched(looks_in=3)
    said = await watched.tools["open_page"]({"url": "https://shop.example/"})
    assert "nothing was done" in said
    assert "Carry on" in said
    assert "Page.navigate" not in watched.browser.methods()
    assert watched.turn_free == [True, True, True]
    assert watched.notes == [("open", "waiting while you use Voi's window")]
    assert not watched.page.turn.locked()


@pytest.mark.asyncio
async def test_afterwards_the_page_is_read_again() -> None:
    """You may have changed the page, so Claude sees it as you left it."""
    watched = Watched(looks_in=1)
    watched.page._page = {"url": "https://shop.example/old", "text": "old"}
    said = await watched.tools["go_back"]({})
    assert "Check it before you act" in said
    assert "Green tea, 4 euros." in said
    assert "Page.navigate" not in watched.browser.methods()
    assert "Runtime.evaluate" in watched.browser.methods()


@pytest.mark.asyncio
async def test_when_you_are_not_there_the_step_is_done() -> None:
    """The usual path: no wait, no note, and the step itself answers."""
    watched = Watched(looks_in=0)
    with pytest.raises(toolserver.ToolError, match="Open a page first"):
        await watched.tools["read_more"]({"start": 0})
    assert watched.turn_free == []
    assert watched.notes == []


@pytest.mark.asyncio
async def test_a_long_stay_ends_the_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    """After the longest wait, Claude is told, and nothing was done."""
    monkeypatch.setattr(pages, "_YOUR_TURN_LOOKS", 3)
    watched = Watched(looks_in=10)
    with pytest.raises(toolserver.ToolError, match="still working"):
        await watched.tools["open_page"]({"url": "https://shop.example/"})
    assert len(watched.turn_free) == 3
    assert "Page.navigate" not in watched.browser.methods()
    assert not watched.page.turn.locked()


@pytest.mark.asyncio
async def test_a_challenge_found_meanwhile_still_stops_the_job() -> None:
    """If the job had to stop while you were there, it stops."""
    watched = Watched(looks_in=1)
    watched.page.challenge = "shop.example asks for a human"
    with pytest.raises(toolserver.ToolError, match="has to stop"):
        await watched.tools["open_page"]({"url": "https://shop.example/"})
