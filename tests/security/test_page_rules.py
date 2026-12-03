"""The browser's request rules, without a browser (R18.3, R18.5; P16).

The real Chrome tests are in ``test_browser.py``. These check every decision on its own,
quickly, on any computer.
"""

import asyncio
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
