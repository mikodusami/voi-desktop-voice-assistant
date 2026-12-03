"""A counter inside the room where Claude can ask Voi to do things.

Claude Code can use extra tools over a small protocol called MCP: JSON questions over
HTTP. This is a server for it with one room as its only customer. The tools run out
here, in Voi, one at a time, and each one asks the permission engine itself. So Claude
gets a wish list and no powers.

The door checks a throwaway pass, accepts one kind of request and bounds everything.

Requirements: R09, R12.1, R13.2, R13.3.
"""

import asyncio
import hmac
import json
import logging
import secrets
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

__all__ = ["SERVER", "Tool", "ToolError", "ToolServer"]

SERVER: Final[str] = "voi"
"""Claude Code calls a tool ``mcp__voi__`` and its name."""

_MAX_HEAD: Final[int] = 32 * 1024
_MAX_BODY: Final[int] = 1024 * 1024
_MAX_ANSWER: Final[int] = 200_000
_MOST_VISITORS: Final[int] = 16
_STRANGER_SECONDS: Final[float] = 10.0
"""How long a connection may take to show its pass."""
_IDLE_SECONDS: Final[float] = 300.0
"""How long a known customer's connection may wait between requests."""
_ONCE: Final[frozenset[str]] = frozenset(
    {"authorization", "content-length", "transfer-encoding"}
)
"""Headers that must not appear twice: two readers could pick different ones."""

_log = logging.getLogger(__name__)


class ToolError(Exception):
    """A tool cannot do it. The message goes to Claude, so it must be safe."""


@dataclass(frozen=True)
class Tool:
    """One thing Claude may ask for. ``schema`` describes the arguments as JSON Schema.

    ``work`` gets the arguments, which are untrusted, and returns text.
    """

    name: str
    description: str
    schema: Mapping[str, Any]
    work: Callable[[dict[str, Any]], Awaitable[str]]


class ToolServer:
    """The counter for one room. Use it with ``async with``."""

    def __init__(self, tools: Sequence[Tool]) -> None:
        """Remember what is on offer."""
        self._tools = {tool.name: tool for tool in tools}
        self._server: asyncio.Server | None = None
        self._visitors: set[asyncio.Task[Any]] = set()
        self._strangers: list[asyncio.Task[Any]] = []
        """Connections that have not shown the pass yet, oldest first."""
        self._turn = asyncio.Lock()
        self.token = secrets.token_urlsafe(32)
        self.port = 0

    @property
    def names(self) -> tuple[str, ...]:
        """The tools as Claude Code calls them."""
        return tuple(f"mcp__{SERVER}__{name}" for name in self._tools)

    @property
    def config(self) -> str:
        """The file that tells Claude Code where the counter is."""
        return json.dumps(
            {
                "mcpServers": {
                    SERVER: {
                        "type": "http",
                        "url": f"http://127.0.0.1:{self.port}/",
                        "headers": {"authorization": f"Bearer {self.token}"},
                    }
                }
            }
        )

    async def __aenter__(self) -> "ToolServer":
        """Open on a free port that only this Mac can reach."""
        self._server = await asyncio.start_server(
            self._serve, "127.0.0.1", 0, limit=_MAX_HEAD
        )
        self.port = self._server.sockets[0].getsockname()[1]
        return self

    async def __aexit__(self, *_error: object) -> None:
        """Close, and stop what is still being done."""
        if self._server is None:
            return
        self._server.close()
        for visitor in self._visitors:
            visitor.cancel()
        await asyncio.gather(*self._visitors, return_exceptions=True)

    async def _serve(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Answer requests on one connection until it ends or gets rude.

        Other programs on this Mac can connect too. They cannot show the pass, so they
        get a few seconds, and when the counter is full the oldest of them makes room.
        Claude, once known, may keep its connection open between requests.
        """
        if len(self._visitors) >= _MOST_VISITORS:
            if not self._strangers:
                writer.close()
                return
            # It leaves a moment later; until then, one more is fine.
            self._strangers.pop(0).cancel()
        visitor = asyncio.current_task()
        if visitor is not None:
            self._visitors.add(visitor)
            visitor.add_done_callback(self._visitors.discard)
            self._strangers.append(visitor)
        known = False
        try:
            while True:
                waiting = _IDLE_SECONDS if known else _STRANGER_SECONDS
                async with asyncio.timeout(waiting):
                    status, body, more = await self._answer_one(reader)
                if not known and status != b"401 no" and visitor in self._strangers:
                    known = True
                    self._strangers.remove(visitor)
                writer.write(
                    b"HTTP/1.1 %b\r\ncontent-type: application/json\r\n"
                    b"content-length: %d\r\n\r\n%b" % (status, len(body), body)
                )
                await writer.drain()
                if not more:
                    return
        except (
            OSError,
            TimeoutError,
            asyncio.IncompleteReadError,
            asyncio.LimitOverrunError,
        ):
            pass  # Gone, slow, or never going to make sense.
        except asyncio.CancelledError:
            pass  # The job is over, or a stranger made room.
        finally:
            if visitor in self._strangers:
                self._strangers.remove(visitor)
            writer.close()

    async def _answer_one(
        self, reader: asyncio.StreamReader
    ) -> tuple[bytes, bytes, bool]:
        """Read one request. Return a status, a body and whether to read another.

        Only a request whose end is certain lets the connection go on. Otherwise the
        rest of it would be read as the next request.
        """
        head = (await reader.readuntil(b"\r\n\r\n")).decode("latin-1")
        first, *lines = head.split("\r\n")
        pairs = [
            (name.strip().lower(), value.strip())
            for name, _, value in (line.partition(":") for line in lines if line)
        ]
        headers = dict(pairs)
        named = [name for name, _ in pairs if name in _ONCE]
        offered = headers.get("authorization", "").encode("latin-1")
        if not hmac.compare_digest(offered, f"Bearer {self.token}".encode()):
            return b"401 no", b"", False
        if len(named) != len(set(named)) or "transfer-encoding" in headers:
            return b"400 no", b"", False
        length = headers.get("content-length", "0" if first.startswith("GET ") else "")
        if not (length.isascii() and length.isdigit()) or int(length) > _MAX_BODY:
            return b"413 no", b"", False
        if not first.startswith("POST / "):
            # Claude Code asks for a stream of news this way. There is none. With no
            # body, the next request starts right after this one.
            return b"405 no", b"", int(length) == 0
        try:
            question: Any = json.loads(await reader.readexactly(int(length)))
        except (ValueError, RecursionError):
            return b"400 no", b"", False
        if not isinstance(question, dict):
            return b"400 no", b"", False
        if "id" not in question:
            return b"202 Accepted", b"", True  # A remark, not a question.
        answer = await self._reply(question)
        body = json.dumps({"jsonrpc": "2.0", "id": question["id"], **answer})
        return b"200 OK", body.encode(), True

    async def _reply(self, question: dict[str, Any]) -> dict[str, Any]:
        """Answer one question of the protocol."""
        given = question.get("params")
        given = given if isinstance(given, dict) else {}
        match question.get("method"):
            case "initialize":
                wanted = given.get("protocolVersion")
                return {
                    "result": {
                        "protocolVersion": wanted
                        if isinstance(wanted, str)
                        else "2025-06-18",
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": SERVER, "version": "1"},
                    }
                }
            case "ping":
                return {"result": {}}
            case "tools/list":
                return {
                    "result": {
                        "tools": [
                            {
                                "name": tool.name,
                                "description": tool.description,
                                "inputSchema": tool.schema,
                            }
                            for tool in self._tools.values()
                        ]
                    }
                }
            case "tools/call":
                return {"result": await self._use(given)}
            case _:
                return {"error": {"code": -32601, "message": "not offered"}}

    async def _use(self, given: dict[str, Any]) -> dict[str, Any]:
        """Carry out one wish. One at a time, in the order they came."""
        name = given.get("name")
        tool = self._tools.get(name) if isinstance(name, str) else None
        arguments = given.get("arguments")
        arguments = arguments if isinstance(arguments, dict) else {}
        failed = True
        if tool is None:
            text = "There is no such tool."
        else:
            async with self._turn:
                try:
                    text = await tool.work(arguments)
                    failed = False
                except ToolError as error:
                    text = str(error)
                except Exception as error:
                    _log.error("a tool failed: %s", type(error).__name__)
                    text = "That did not work."
        return {
            "content": [{"type": "text", "text": text[:_MAX_ANSWER]}],
            "isError": failed,
        }
