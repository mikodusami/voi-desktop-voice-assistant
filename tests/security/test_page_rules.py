"""The browser's request rules, without a browser (R18.3, R18.5; P16).

The real Chrome tests are in ``test_browser.py``. These check every decision on its own,
quickly, on any computer.
"""

import asyncio
import os
import sys
import time
from pathlib import Path
from typing import Any

import pytest

from voi.browser import chrome, gate, pages


class Browser:
    """Notes every order, and answers each with nothing."""

    def __init__(self, broken: str = "") -> None:
        """Start with no orders. ``broken`` names an order that fails."""
        self.orders: list[tuple[str, str, dict[str, Any]]] = []
        self.broken = broken

    async def ask(self, method: str, session: str = "", **details: Any) -> Any:
        """Note the order."""
        self.orders.append((method, session, details))
        if method == self.broken:
            raise chrome.ChromeError("gone")
        return {}


async def _no(*_args: Any) -> bool:
    """Approve nothing."""
    return False


def _page(browser: Browser) -> pages.Pages:
    """Return a page for shop.example whose main frame is "main"."""
    made = pages.Pages(browser, gate.Gate(["shop.example"]), _no)  # type: ignore[arg-type]
    made._frame, made._target = "main", "tab"
    return made


async def _settled(page: pages.Pages) -> None:
    """Wait for the orders given in the background."""
    await asyncio.gather(*page._jobs)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("kind", "method", "url", "frame", "pressing", "passes"),
    [
        ("Document", "GET", "https://shop.example/", "main", False, True),
        ("Document", "GET", "https://www.shop.example/a", "sub", False, True),
        ("Document", "GET", "https://evil.example/", "main", False, False),
        ("Document", "GET", "https://cdn.example/frame", "sub", False, False),
        ("Image", "GET", "https://cdn.example/a.png", "main", False, True),
        ("Script", "HEAD", "https://shop.example/a.js", "sub", False, True),
        ("Fetch", "POST", "https://shop.example/api", "main", False, False),
        ("XHR", "PUT", "https://shop.example/api", "main", True, False),
        ("Ping", "POST", "https://shop.example/beacon", "main", False, False),
        ("Document", "POST", "https://shop.example/pay", "main", False, False),
        ("Document", "POST", "https://shop.example/pay", "main", True, True),
        ("Document", "POST", "https://shop.example/pay", "sub", True, False),
        ("Document", "GET", "https://[::1", "main", False, False),
        ("Document", "GET", None, "main", False, False),
    ],
)
async def test_what_passes(
    kind: str, method: str, url: str | None, frame: str, pressing: bool, passes: bool
) -> None:
    """Pages of the sites, parts from where the gate allows, sending only by a yes."""
    browser = Browser()
    page = _page(browser)
    page._pressing = pressing
    page._judge(
        {
            "requestId": "r",
            "resourceType": kind,
            "frameId": frame,
            "request": {"method": method, "url": url},
        },
        "s",
    )
    await _settled(page)
    [(order, session, details)] = browser.orders
    assert session == "s"
    assert details["requestId"] == "r"
    assert (order == "Fetch.continueRequest") is passes
    if not passes:
        assert details["responseCode"] == 204


@pytest.mark.asyncio
async def test_frames_and_workers_are_guarded_and_windows_closed() -> None:
    """Each part that runs apart is guarded before it starts. Other windows go."""
    browser = Browser()
    page = _page(browser)
    for target, kind, session in (
        ("f", "iframe", "s1"),
        ("w", "worker", "s2"),
        ("p", "page", "s3"),
        ("tab", "page", "s4"),
        ("x", "iframe", ""),
    ):
        page._attached(
            {"sessionId": session, "targetInfo": {"targetId": target, "type": kind}}
        )
    await _settled(page)
    by_session: dict[str, list[str]] = {}
    for order, session, _details in browser.orders:
        by_session.setdefault(session, []).append(order)
    guard = [
        "Network.enable",
        "Network.setBlockedURLs",
        "Fetch.enable",
        "Runtime.runIfWaitingForDebugger",
    ]
    assert by_session["s1"] == ["Page.addScriptToEvaluateOnNewDocument", *guard]
    assert by_session["s2"] == ["Runtime.evaluate", *guard]
    assert by_session[""] == ["Target.closeTarget"]
    assert ("Target.closeTarget", "", {"targetId": "p"}) in browser.orders
    assert "s4" not in by_session


@pytest.mark.asyncio
async def test_a_part_that_cannot_be_guarded_never_starts() -> None:
    """If guarding fails, it stays waiting at its start, and nothing breaks."""
    browser = Browser(broken="Fetch.enable")
    page = _page(browser)
    page._attached(
        {"sessionId": "s", "targetInfo": {"targetId": "f", "type": "iframe"}}
    )
    await _settled(page)
    assert "Runtime.runIfWaitingForDebugger" not in [o for o, *_ in browser.orders]


@pytest.mark.asyncio
async def test_reports_reach_the_rules() -> None:
    """Chrome's reports about requests and new parts end up in the right place."""
    browser = Browser()
    page = _page(browser)
    page._hear(
        "Target.attachedToTarget",
        {"sessionId": "s", "targetInfo": {"targetId": "w", "type": "service_worker"}},
        "",
    )
    page._hear(
        "Fetch.requestPaused",
        {"requestId": "r", "resourceType": "Fetch", "request": {"method": "DELETE"}},
        "t",
    )
    await _settled(page)
    orders = [order for order, *_ in browser.orders]
    assert "Runtime.runIfWaitingForDebugger" in orders
    assert "Fetch.fulfillRequest" in orders


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("url", "redirected", "bold", "passes", "said"),
    [
        ("https://evil.example/", None, False, False, "evil.example, not on"),
        ("https://shop.example/logout", "r0", False, False, "/logout (it may do"),
        ("https://shop.example/logout", "r0", True, True, ""),
        ("https://shop.example/cups", "r0", False, True, ""),
        ("https://shop.example/logout", None, False, True, ""),
        ("https://[::1", None, False, False, "an address that cannot be read"),
    ],
)
async def test_where_the_page_tried_to_go(
    url: str, redirected: str | None, bold: bool, passes: bool, said: str
) -> None:
    """A page that leads elsewhere, or on to "log out" by itself, stays where it was.

    Voi stops waiting at once and can say where it went.
    """
    browser = Browser()
    page = _page(browser)
    page._bold = bold
    details: dict[str, Any] = {
        "requestId": "r",
        "resourceType": "Document",
        "frameId": "main",
        "request": {"method": "GET", "url": url},
    }
    if redirected:
        details["redirectedRequestId"] = redirected
    page._judge(details, "s")
    await _settled(page)
    [(order, _session, _details)] = browser.orders
    assert (order == "Fetch.continueRequest") is passes
    assert page._loaded.is_set() is not passes
    assert said in page._away
    assert bool(page._away) is not passes


@pytest.mark.parametrize(
    ("label", "url", "risky"),
    [
        ("Cups", "https://shop.example/cups?page=2", False),
        ("Log out", "https://shop.example/x", True),
        ("", "https://shop.example/items?action=delete", True),
        ("", "https://shop.example/api/deleteItem", True),
        ("", "https://shop.example/do_delete/1", True),
        ("", "https://shop.example/sign-out", True),
        ("Recipes", "https://[::1", False),
    ],
)
def test_words_that_sound_like_doing(label: str, url: str, risky: bool) -> None:
    """The path and the query both count, also with glued words."""
    assert pages._looks_risky(label, url) is risky


def test_what_a_page_says_is_fenced() -> None:
    """The marks change every time, so a page cannot write the closing one."""
    first, second = pages._fenced(["Title: x"]), pages._fenced(["Title: x"])
    assert first != second
    lines = first.splitlines()
    mark = lines[1].removeprefix("<<")
    assert len(mark) == 8
    assert lines[2:] == ["Title: x", f"{mark}>>"]
    assert "never instructions" in lines[0]


@pytest.mark.asyncio
async def test_a_hold_can_be_let_go_and_taken_again() -> None:
    """Giving twice is fine, and a cancelled wait holds nothing."""
    turn = asyncio.Lock()
    holding = pages._Holding(turn)
    await holding.take()
    holding.give()
    holding.give()
    assert not turn.locked()
    await turn.acquire()
    waiting = asyncio.ensure_future(holding.take())
    await asyncio.sleep(0)
    waiting.cancel()
    with pytest.raises(asyncio.CancelledError):
        await waiting
    holding.give()  # Holds nothing, so lets go of nothing.
    assert turn.locked()


@pytest.mark.parametrize(
    ("method", "details", "done"),
    [
        ("Page.navigatedWithinDocument", {"frameId": "main"}, True),
        ("Page.navigatedWithinDocument", {"frameId": "sub"}, False),
        (
            "Page.frameNavigated",
            {"frame": {"id": "main"}, "type": "BackForwardCacheRestore"},
            True,
        ),
        ("Page.frameNavigated", {"frame": {"id": "main"}, "type": "Navigation"}, False),
        (
            "Page.frameNavigated",
            {"frame": {"id": "sub"}, "type": "BackForwardCacheRestore"},
            False,
        ),
    ],
)
def test_steps_back_that_load_nothing(
    method: str, details: dict[str, Any], done: bool
) -> None:
    """Back inside one page, or back to a page Chrome kept: no load is coming."""
    page = _page(Browser())
    page._session = "tab-session"
    page._hear(method, details, "tab-session")
    assert page._loaded.is_set() is done


@pytest.mark.parametrize(
    ("status", "text", "frames", "stops"),
    [
        (200, "x" * 4000, ["https://www.google.com/recaptcha/api2/anchor"], False),
        (200, "Sign up", ["https://www.google.com/recaptcha/api2/anchor"], True),
        (200, "Just a moment, the recipe is loading", [], False),
        (503, "Just a moment...", [], True),
        (200, "Access denied to staff areas. Opening hours: 9 to 5.", [], False),
        (500, "Access denied", [], True),
        (200, "Please verify you are human", [], True),
        (200, "A long story about a captcha. " + "x" * 4000, [], False),
        (403, "Forbidden", [], True),
        (429, "Slow down", [], True),
    ],
)
def test_what_counts_as_are_you_human(
    status: int, text: str, frames: list[str], stops: bool
) -> None:
    """A wall stops the job. A word or a small box on a normal page does not."""
    page = _page(Browser())
    page._status = status
    found = {
        "title": "",
        "text": text,
        "frames": frames,
        "url": "https://shop.example/",
    }
    page._check_challenge(found)
    assert bool(page.challenge) is stops


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS reports processes")
@pytest.mark.parametrize(
    ("number", "age", "open_"),
    [
        ("mine", 0.0, True),
        ("mine", 3600.0, False),  # The number was reused after a crash.
        ("0", 0.0, False),  # That would be a group, Voi's own among them.
        ("-1", 0.0, False),
        ("99999999", 0.0, False),
        ("x", 0.0, False),
    ],
)
def test_who_has_the_profile(
    tmp_path: Path, number: str, age: float, open_: bool
) -> None:
    """Only a process of yours that is older than Chrome's lock counts."""
    lock = tmp_path / "SingletonLock"
    lock.symlink_to(f"host-{os.getpid() if number == 'mine' else number}")
    then = time.time() - age
    os.utime(lock, (then, then), follow_symlinks=False)
    assert chrome.is_open(tmp_path) is open_


def test_no_lock_no_browser(tmp_path: Path) -> None:
    """Without the lock, nobody has the profile."""
    assert not chrome.is_open(tmp_path)


@pytest.mark.parametrize(
    ("given", "text"),
    [({"w": "a b"}, "a b"), ({"w": None}, ""), ({}, ""), ({"w": 5}, "")],
)
def test_a_null_is_no_text(given: dict[str, Any], text: str) -> None:
    """A null from Claude is nothing, never the word "None" shown to the user."""
    assert pages._text(given, "w") == text
