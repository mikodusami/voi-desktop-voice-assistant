"""The side door for the terminal: one question, one answer, goodbye.

``voi status``, ``voi stop`` and friends knock here and ask the Voi that is running. It
has no more power than the keyboard in Voi's own window. Nothing here can approve
changes, grant permissions or reset the emergency stop.

The emergency stop does not come through this door. It is written to the database, so it
works even if Voi is too busy to open.

Requirements: R14.1, R14.3; ADR-45.
"""

import asyncio
import contextlib
import logging
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, Final

from voi.ipc import protocol, sockets

__all__ = ["ControlError", "ControlServer", "ask", "socket_path"]

Handler = Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]
"""Carries out one checked question and returns the answer."""

_SECONDS: Final[float] = 15.0
_MOST: Final[int] = 8

_log = logging.getLogger(__name__)


class ControlError(Exception):
    """No usable answer. The message is safe to show."""


def socket_path(home: Path) -> Path:
    """Return where the side door is."""
    return home / "Library" / "Application Support" / "Voi" / "control.sock"


class ControlServer:
    """The door, seen from inside. Use it with ``async with``."""

    def __init__(self, path: Path, handle: Handler) -> None:
        """Remember where the door goes and who answers."""
        self._path = path
        self._handle = handle
        self._server: asyncio.Server | None = None
        self._visitors: set[asyncio.Task[Any]] = set()

    async def __aenter__(self) -> "ControlServer":
        """Open it. Raises ``SocketError`` if that cannot be."""
        self._server = await sockets.open_private(self._path, self._answer)
        return self

    async def __aexit__(self, *_error: object) -> None:
        """Let visitors finish for a moment, then shut the door and remove it.

        "Stop" comes through here too, and deserves its answer.
        """
        if self._server is None:
            return
        self._server.close()
        if self._visitors:
            await asyncio.wait(self._visitors, timeout=1)
        for visitor in self._visitors:
            visitor.cancel()
        await asyncio.gather(*self._visitors, return_exceptions=True)
        with contextlib.suppress(OSError):
            self._path.unlink()

    async def _answer(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Check one visitor, answer one question and hang up."""
        if len(self._visitors) >= _MOST or not sockets.is_same_user(writer):
            writer.close()
            return
        if (visitor := asyncio.current_task()) is not None:
            self._visitors.add(visitor)
            visitor.add_done_callback(self._visitors.discard)
        try:
            async with asyncio.timeout(_SECONDS):
                kind, question = await protocol.read(reader)
                if (
                    kind != protocol.JSON
                    or not isinstance(question, dict)
                    or question.get("version") != protocol.VERSION
                ):
                    return
                try:
                    answer = await self._handle(question)
                except Exception as error:
                    _log.error("a command failed: %s", type(error).__name__)
                    answer = {"error": "That did not work. See: voi logs"}
                writer.write(protocol.pack(answer))
                await writer.drain()
        except (
            OSError,
            TimeoutError,
            asyncio.IncompleteReadError,
            asyncio.CancelledError,
            protocol.ProtocolError,
        ):
            pass  # Rude, slow or gone. Either way, the visit is over.
        finally:
            writer.close()


async def ask(path: Path, question: str, **details: Any) -> dict[str, Any] | None:
    """Ask the running Voi something. ``None`` means that none is running.

    Raises ``ControlError`` if one is running but gives no usable answer.
    """
    try:
        reader, writer = await asyncio.open_unix_connection(path)
    except OSError:
        return None
    try:
        if not sockets.is_same_user(writer):
            raise ControlError("the other side is not this user's Voi")
        message = {"version": protocol.VERSION, "type": question, **details}
        writer.write(protocol.pack(message))
        async with asyncio.timeout(_SECONDS):
            await writer.drain()
            kind, answer = await protocol.read(reader)
    except (OSError, TimeoutError, asyncio.IncompleteReadError, protocol.ProtocolError):
        raise ControlError("Voi is running but did not answer") from None
    finally:
        writer.close()
    if kind != protocol.JSON or not isinstance(answer, dict):
        raise ControlError("Voi is running but did not answer")
    return answer
