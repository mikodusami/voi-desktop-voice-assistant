"""A pretend Swift app that can behave or misbehave."""

import asyncio
import json
import tempfile
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from voi.ipc import protocol


@asynccontextmanager
async def short_folder() -> AsyncIterator[Path]:
    """Yield a folder with a short path. Socket paths may have only 103 bytes."""
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="voi") as folder:
        # /tmp itself is a link, so use its real name.
        yield Path("/private" + folder)


class FakeApp:
    """Connects like the app and remembers what Python tells it."""

    def __init__(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Start reading."""
        self.writer = writer
        self.told: list[dict[str, Any]] = []
        self.closed = asyncio.Event()
        self._reading = asyncio.create_task(self._read(reader))

    @classmethod
    async def connect(cls, path: Path, *, hello: bool = True) -> "FakeApp":
        """Call Python and, normally, say hello."""
        made = cls(*await asyncio.open_unix_connection(path))
        if hello:
            made.say(type="hello", version=protocol.VERSION)
        return made

    async def _read(self, reader: asyncio.StreamReader) -> None:
        """Collect messages until the line drops."""
        try:
            while True:
                self.told.append((await protocol.read(reader))[1])
        except (asyncio.IncompleteReadError, OSError):
            self.closed.set()

    def say(self, **message: Any) -> None:
        """Send a JSON message, including odd values such as NaN in tests."""
        content = json.dumps(message).encode()
        self.raw(len(content).to_bytes(4, "big") + b"J" + content)

    def audio(self, data: bytes) -> None:
        """Send audio."""
        self.raw(len(data).to_bytes(4, "big") + b"A" + data)

    def image(self, data: bytes) -> None:
        """Send part of a picture."""
        self.raw(len(data).to_bytes(4, "big") + b"I" + data)

    def raw(self, data: bytes) -> None:
        """Send anything at all."""
        self.writer.write(data)

    def last(self, kind: str) -> dict[str, Any]:
        """Return the newest message of one kind, or an empty one."""
        return next((m for m in reversed(self.told) if m["type"] == kind), {})

    async def hang_up(self) -> None:
        """Drop the line."""
        self.writer.close()
        await self.closed.wait()
