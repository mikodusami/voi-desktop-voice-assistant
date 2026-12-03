"""Hands Voi's browser to you, for signing in, watching or taking over.

This window is an ordinary Chrome with Voi's separate profile. No AI and no pipe is
connected to it, so nothing you type there can be seen by Voi, least of all a password.
While it is open, browser jobs wait.

Requirements: R18.2, R18.8.
"""

import asyncio
import logging
import subprocess
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Final

from voi.browser import chrome, gate

__all__ = ["BrowserDesk"]

_LOOK_SECONDS: Final[float] = 1.0

_log = logging.getLogger(__name__)


def _open_window(program: str, profile: Path, url: str) -> None:
    """Start Chrome with a window and leave it to the user. It outlives Voi."""
    profile.mkdir(0o700, parents=True, exist_ok=True)
    subprocess.Popen(  # noqa: S603 (a fixed program; the address was checked)
        [
            program,
            f"--user-data-dir={profile}",
            *("--no-first-run", "--no-default-browser-check", "--disable-sync"),
            *("--new-window", url),
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


class BrowserDesk:
    """Knows who has the browser: nobody, a job or you."""

    def __init__(
        self,
        profile: Path,
        program: str = chrome.CHROME,
        open_window: Callable[[str, Path, str], None] = _open_window,
    ) -> None:
        """Remember the profile and the program."""
        self.profile = profile
        self._program = program
        self._open_window = open_window
        self.hand_over: Callable[[], Awaitable[str]] | None = None
        """Set by a running job. It puts the browser down and returns the page's
        address. The job then waits in ``until_free``."""

    async def open(self, site: str = "") -> str:
        """Open the window and say what happened.

        A running job is paused and shown where it is. Raises ``SiteError`` or
        ``ChromeError``.
        """
        url = f"https://{gate.clean_site(site)}/" if site else "about:blank"
        if self.hand_over is not None:
            url = await self.hand_over()
            said = "The job is paused. Close the window and it carries on."
        elif await asyncio.to_thread(chrome.is_open, self.profile):
            return "Voi's browser window is already open."
        else:
            said = "Voi's browser is open. Sign in by hand, then close the window."
        try:
            await asyncio.to_thread(self._open_window, self._program, self.profile, url)
        except OSError:
            raise chrome.ChromeError("Chrome could not be started") from None
        return said

    async def until_free(self, patience: float = 10.0) -> None:
        """Wait until you have closed the window.

        ``patience`` is how long it may take to appear. If it never does, the job goes
        on.
        """
        loop = asyncio.get_running_loop()
        deadline = loop.time() + patience
        while not await asyncio.to_thread(chrome.is_open, self.profile):
            if loop.time() > deadline:
                _log.warning("the browser window did not appear")
                return
            await asyncio.sleep(_LOOK_SECONDS / 4)
        while await asyncio.to_thread(chrome.is_open, self.profile):  # noqa: ASYNC110
            await asyncio.sleep(_LOOK_SECONDS)
