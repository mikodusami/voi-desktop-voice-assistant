"""Finds and starts the Swift app: the pill, the panel and, if allowed, "Hey Voi".

Requirements: R01, R17.2, R17.7.
"""

import asyncio
import platform
from pathlib import Path
from typing import Final

__all__ = ["WakeError", "find_app", "is_built", "socket_path", "start_app"]

_OPEN: Final[str] = "/usr/bin/open"


class WakeError(Exception):
    """The app cannot be used. The message says why and is safe to show."""


def socket_path(home: Path) -> Path:
    """Return where the private socket goes."""
    return home / "Library" / "Application Support" / "Voi" / "voi.sock"


def find_app(root: Path = Path(__file__).parents[3]) -> Path:
    """Return the built app, or explain what is missing.

    It is built from this repository's own source. Nothing is downloaded.
    """
    if int(platform.mac_ver()[0].partition(".")[0] or 0) < 26:
        raise WakeError("wake listening needs macOS 26 or newer")
    app = root / "macos" / "build" / "Voi.app"
    if not (app / "Contents" / "MacOS" / "Voi").is_file():
        raise WakeError("the app is not built; run: scripts/build_companion.sh")
    return app


def is_built() -> bool:
    """Whether the app can be used on this Mac."""
    try:
        find_app()
    except WakeError:
        return False
    return True


async def start_app(app: Path, socket: Path, *extra: str) -> None:
    """Start the app in the background.

    ``open -g`` matters twice. The app never comes to the front, and macOS asks for the
    microphone in Voi's name instead of the terminal's. The app quits by itself when the
    socket closes, so there is nothing to stop later.
    """
    try:
        process = await asyncio.create_subprocess_exec(
            _OPEN,
            *("-g", "-n", str(app), "--args", "--socket", str(socket), *extra),
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
    except OSError:
        raise WakeError("the app could not be started") from None
    if await process.wait() != 0:
        raise WakeError("the app could not be started")
