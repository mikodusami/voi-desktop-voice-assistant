"""Starts a Chrome of its own and talks to it through a private pipe.

This is not your Chrome. It has another profile, so it shares no windows, tabs, cookies
or history with yours. Usually it has no window at all; with ``shown`` it gets one that
Voi places beside yours (``pages.Pages``), without taking focus. Voi speaks to it
through two pipes that only these two programs have, instead of the usual port that any
program on this Mac could use.

.. warning::

   Chrome cannot open pages inside ``sandbox-exec``, because it builds a sandbox of its
   own. So the walls are Chrome's own sandbox for pages, the gate for the network and
   the separate profile. That is less than Claude's room has.

Requirements: R13.2, R18.1, R18.4.
"""

import asyncio
import contextlib
import ctypes
import json
import logging
import os
import sys
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Final

from voi.browser import launch
from voi.orchestration import executor
from voi.runtime import supervisor
from voi.security import models as security_models

__all__ = [
    "CHROME",
    "Chrome",
    "ChromeError",
    "is_installed",
    "is_open",
    "profile_folder",
    "window",
]

CHROME: Final[str] = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
"""The program. Voi installs no browser by itself."""

_FLAGS: Final[tuple[str, ...]] = (
    "--remote-debugging-pipe",
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-background-networking",
    "--disable-breakpad",
    "--disable-client-side-phishing-detection",
    "--disable-component-update",
    "--disable-default-apps",
    "--disable-domain-reliability",
    "--disable-extensions",
    "--disable-quic",
    "--disable-sync",
    "--deny-permission-prompts",
    "--metrics-recording-only",
    "--mute-audio",
    # Names are looked up by the gate only. Nothing goes around it.
    "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1",
    "--proxy-bypass-list=<-loopback>",
    "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
)
_HIDDEN: Final[tuple[str, ...]] = ("--headless=new", "--window-size=1280,1600")
"""No window: the page is drawn for nobody."""
_SHOWN: Final[tuple[str, ...]] = ("--no-startup-window",)
"""A real window, but none at the start. A Chrome that starts with a window takes focus
from you; a window that Voi opens later in the background does not (F7, D-101)."""
_PYTHON: Final[str] = os.path.realpath(sys.executable)
_MAX_MESSAGE: Final[int] = 32 * 1024 * 1024
_SECONDS: Final[float] = 30.0

_log = logging.getLogger(__name__)


class ChromeError(Exception):
    """Chrome cannot do it. The message is safe to show."""


def is_installed() -> bool:
    """Return whether there is a Google Chrome on this Mac."""
    return os.path.isfile(CHROME)


def profile_folder(home: Path) -> Path:
    """Return where the browser's own cookies and logins live."""
    return home / "Library" / "Application Support" / "Voi" / "browser"


def is_open(profile: Path) -> bool:
    """Return whether some Chrome is using the profile right now.

    Chrome leaves a link named after its process. After a crash, the link stays and the
    process does not, and later another program may get the same number. So the
    process must be older than the link, and be one of yours.
    """
    lock = profile / "SingletonLock"
    try:
        number = int(os.readlink(lock).rpartition("-")[2])
        made = os.lstat(lock).st_mtime
    except (OSError, ValueError):
        return False
    # 0 and below would mean a group of processes, Voi's own among them.
    if number <= 0:
        return False
    started = _started(number)
    return started is not None and started <= made + 1


class _ProcessInfo(ctypes.Structure):
    """The start of macOS's ``struct proc_bsdinfo``, up to when the process started."""

    _fields_ = (
        ("_numbers", ctypes.c_uint32 * 12),
        ("_short_name", ctypes.c_char * 16),
        ("_name", ctypes.c_char * 32),
        ("_more", ctypes.c_uint32 * 5),
        ("_nice", ctypes.c_int32),
        ("seconds", ctypes.c_uint64),
        ("_microseconds", ctypes.c_uint64),
    )


def _started(number: int) -> float | None:
    """Return when a process of yours started, or None if there is none."""
    if sys.platform != "darwin":  # pragma: no cover (Voi runs on macOS)
        return None
    info = _ProcessInfo()
    found = _LIBPROC.proc_pidinfo(
        number, _BSD_INFO, ctypes.c_uint64(0), ctypes.byref(info), ctypes.sizeof(info)
    )
    return float(info.seconds) if found == ctypes.sizeof(info) else None


_BSD_INFO: Final[int] = 3
"""``PROC_PIDTBSDINFO``: the basic facts about a process."""
_LIBPROC: Final[Any] = (
    ctypes.CDLL("/usr/lib/libproc.dylib") if sys.platform == "darwin" else None
)


class Chrome:
    """One running Chrome. Made by ``window``."""

    def __init__(self, send: Callable[[bytes], None]) -> None:
        """Remember how to send. Answers come through ``receive``."""
        self._send = send
        self._number = 0
        self._waiting: dict[int, asyncio.Future[dict[str, Any]]] = {}
        self._gone = False
        self.on_event: Callable[[str, dict[str, Any], str], None] = (
            lambda _method, _details, _session: None
        )
        """Called for everything Chrome reports by itself. It must not wait."""

    async def process(self) -> int | None:
        """Return the number of Chrome's main process, or ``None`` if it does not say.

        Voi uses it to tell whether you are working in Voi's window. A Chrome that does
        not say still works, only without that.
        """
        try:
            found = (await self.ask("SystemInfo.getProcessInfo")).get("processInfo")
        except ChromeError:
            return None
        for one in found if isinstance(found, list) else ():
            if not isinstance(one, dict) or one.get("type") != "browser":
                continue
            number = one.get("id")
            if type(number) is int and number > 0:
                return number
        return None

    async def ask(
        self, method: str, session: str = "", **details: Any
    ) -> dict[str, Any]:
        """Give one order and return the answer. Raises ``ChromeError`` if it fails."""
        if self._gone:
            raise ChromeError("the browser has ended")
        self._number += 1
        number = self._number
        message: dict[str, Any] = {"id": number, "method": method, "params": details}
        if session:
            message["sessionId"] = session
        self._waiting[number] = asyncio.get_running_loop().create_future()
        try:
            self._send(json.dumps(message).encode() + b"\0")
            async with asyncio.timeout(_SECONDS):
                answer = await self._waiting[number]
        except TimeoutError:
            raise ChromeError("the browser does not answer") from None
        finally:
            del self._waiting[number]
        if "error" in answer:
            raise ChromeError("the browser refused that")
        result = answer.get("result")
        return result if isinstance(result, dict) else {}

    def _report(self, message: dict[str, Any]) -> None:
        """Pass on what Chrome reports. A listener that falls over is only logged."""
        try:
            self.on_event(
                str(message.get("method")),
                message.get("params") or {},
                str(message.get("sessionId") or ""),
            )
        except Exception as error:
            _log.error("a browser report was dropped: %s", type(error).__name__)

    async def receive(self, reader: asyncio.StreamReader) -> None:
        """Sort what comes until the pipe ends: answers here, reports there."""
        try:
            while True:
                try:
                    raw = await reader.readuntil(b"\0")
                    message = json.loads(raw[:-1])
                except ValueError:
                    continue
                number = message.get("id")
                if number is None:
                    self._report(message)
                elif (waiting := self._waiting.get(number)) and not waiting.done():
                    waiting.set_result(message)
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, OSError):
            pass
        finally:
            self._gone = True
            for waiting in self._waiting.values():
                if not waiting.done():
                    waiting.set_result({"error": "gone"})


@asynccontextmanager
async def window(
    processes: supervisor.ProcessSupervisor,
    context: security_models.ExecutionContext,
    profile: Path,
    proxy_port: int,
    extra: Sequence[str] = (),
    program: str = CHROME,
    shown: bool = False,
) -> AsyncIterator[Chrome]:
    """Run Chrome for as long as the ``async with`` block lasts.

    With ``shown``, it can have windows, but has none until one is opened through it.
    It is supervised like every other program: recorded, and stopped with proof. Raises
    ``ChromeError`` if the profile is in use or Chrome does not start, and
    ``RuntimeError`` if it cannot be proved to have stopped.
    """
    if await asyncio.to_thread(is_open, profile):
        raise ChromeError("Voi's browser window is still open; close it first")
    await asyncio.to_thread(profile.mkdir, 0o700, True, True)
    to_chrome, from_chrome = os.pipe(), os.pipe()
    # Chrome's ends. Once they are handed to the supervisor, it closes them; until then,
    # this does.
    theirs = [to_chrome[0], from_chrome[1]]
    ours = [from_chrome[0], to_chrome[1]]
    token = executor.CancellationToken()
    loop = asyncio.get_running_loop()
    reader = asyncio.StreamReader(limit=_MAX_MESSAGE)
    try:
        incoming, _ = await loop.connect_read_pipe(
            lambda: asyncio.StreamReaderProtocol(reader),
            os.fdopen(ours.pop(0), "rb", buffering=0),
        )
        try:
            outgoing, _ = await loop.connect_write_pipe(
                asyncio.Protocol, os.fdopen(ours.pop(0), "wb", buffering=0)
            )
        except BaseException:
            incoming.close()
            raise
    except BaseException:
        _close_all([*theirs, *ours])
        raise
    made = Chrome(outgoing.write)
    running = asyncio.ensure_future(
        processes.run(
            supervisor.CommandTemplate(
                name="browser",
                executable=_PYTHON,
                arguments=(
                    "-I",
                    launch.__file__,
                    str(to_chrome[0]),
                    str(from_chrome[1]),
                    *_command(program, profile, proxy_port, extra, shown),
                ),
                timeout_seconds=24 * 3600,
                max_output_bytes=10_000,
            ),
            str(profile),
            context,
            token,
            # Chrome finds its own key for cookies through the real home folder.
            {"HOME": str(Path.home())},
            pass_fds=(to_chrome[0], from_chrome[1]),
        )
    )
    listening = asyncio.ensure_future(made.receive(reader))
    try:
        started = asyncio.ensure_future(made.ask("Browser.getVersion"))
        await asyncio.wait({started, running}, return_when=asyncio.FIRST_COMPLETED)
        if not started.done():
            started.cancel()
            raise ChromeError("Chrome did not start")
        await started
        yield made
    finally:
        try:
            with contextlib.suppress(ChromeError):
                if not running.done():
                    # Saying goodbye lets Chrome write down its cookies.
                    await made.ask("Browser.close")
                    await asyncio.wait({running}, timeout=3)
            token.cancel()
            outcome = await running
        finally:
            # Also when the supervisor itself failed: nothing stays open.
            listening.cancel()
            await asyncio.gather(listening, return_exceptions=True)
            incoming.close()
            outgoing.close()
        if not outcome.verified:
            raise RuntimeError("the browser could not be proved to have stopped")


def _command(
    program: str, profile: Path, proxy_port: int, extra: Sequence[str], shown: bool
) -> tuple[str, ...]:
    """Return Chrome's command line, with or without windows."""
    return (
        program,
        *_FLAGS,
        *(_SHOWN if shown else _HIDDEN),
        f"--user-data-dir={profile}",
        f"--proxy-server=http://127.0.0.1:{proxy_port}",
        *extra,
        # A first address would open a window, in front of yours.
        *(() if shown else ("about:blank",)),
    )


def _close_all(numbers: list[int]) -> None:
    """Close file numbers that are still open, once, and forget them."""
    while numbers:
        with contextlib.suppress(OSError):
            os.close(numbers.pop())
