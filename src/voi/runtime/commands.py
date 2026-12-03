"""Where Voi's typed commands come from, and how they can end from outside.

In a terminal, they come from the keyboard. In the background there is no keyboard, only
somebody who will say "stop" one day.

Requirements: R14.3, R16.4.
"""

import asyncio
import io
import os
import select
import threading
from collections.abc import AsyncIterator
from typing import Final, TextIO

__all__ = ["Keyboard", "until"]

_GLANCE: Final[float] = 0.25
_LONGEST: Final[int] = 64 * 1024
"""Nobody types a longer command. Something longer is thrown away up to its end."""


class Keyboard:
    """Reads lines, but looks up four times a second to see whether it is over.

    A thread that waits for a key cannot be stopped, and Voi could not end until you
    pressed Enter. So it never waits for long.
    """

    def __init__(self, stream: TextIO) -> None:
        """Remember where the lines come from."""
        self._stream = stream
        self._over = threading.Event()
        self._rest = b""
        self._skipping = False

    def close(self) -> None:
        """No more lines. Can be called from anywhere, also twice."""
        self._over.set()

    def read(self) -> str:
        """Wait for the next line. Empty means the end. Blocks, so use a thread."""
        try:
            descriptor = self._stream.fileno()
        except (io.UnsupportedOperation, ValueError, AttributeError):
            return "" if self._over.is_set() else self._stream.readline()
        while b"\n" not in self._rest:
            if self._over.is_set():
                return ""
            try:
                if not select.select([descriptor], [], [], _GLANCE)[0]:
                    continue
                piece = os.read(descriptor, 4096)
            except (OSError, ValueError):
                return ""  # The terminal window is gone.
            if not piece:
                break
            self._rest = self._trimmed(self._rest + piece)
        line, newline, self._rest = self._rest.partition(b"\n")
        # An empty line is just Enter. Not even a line break: that is the end.
        return (line + newline).decode("utf-8", "replace")

    def _trimmed(self, text: bytes) -> bytes:
        """Drop lines that are far too long, also before their end has come."""
        while True:
            if self._skipping:
                if b"\n" not in text:
                    return b""
                text = text.partition(b"\n")[2]
                self._skipping = False
            end = text.find(b"\n")
            if (len(text) if end < 0 else end) <= _LONGEST:
                return text
            self._skipping = True


async def until(over: asyncio.Event) -> AsyncIterator[str]:
    """Deliver no line at all, and end when ``over`` is set."""
    await over.wait()
    nothing: tuple[str, ...] = ()
    for line in nothing:
        yield line
