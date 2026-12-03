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
        """Answer requests on one connection until it ends or gets rude."""
        if len(self._visitors) >= _MOST_VISITORS:
            writer.close()
            return
        if (visitor := asyncio.current_task()) is not None:
            self._visitors.add(visitor)
            visitor.add_done_callback(self._visitors.discard)
        try:
            while True:
                status, body = await self._answer_one(reader)
                writer.write(
                    b"HTTP/1.1 %b\r\ncontent-type: application/json\r\n"
                    b"content-length: %d\r\n\r\n%b" % (status, len(body), body)
                )
                await writer.drain()
                if status.startswith(b"4") and status != b"405 no":
                    return
        except (OSError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            pass  # Gone, or never going to make sense.
        except asyncio.CancelledError:
            pass  # The job is over.
        finally:
            writer.close()

    async def _answer_one(self, reader: asyncio.StreamReader) -> tuple[bytes, bytes]:
        """Read one request and return a status and a body."""
        head = (await reader.readuntil(b"\r\n\r\n")).decode("latin-1")
        first, *lines = head.split("\r\n")
        headers = {
            name.strip().lower(): value.strip()
            for name, _, value in (line.partition(":") for line in lines if line)
        }
        offered = headers.get("authorization", "").encode("latin-1")
        if not hmac.compare_digest(offered, f"Bearer {self.token}".encode()):
            return b"401 no", b""
        if not first.startswith("POST / "):
            return b"405 no", b""
        length = headers.get("content-length", "")
        if not (length.isascii() and length.isdigit()) or int(length) > _MAX_BODY:
            return b"413 no", b""
        try:
            question: Any = json.loads(await reader.readexactly(int(length)))
        except (ValueError, RecursionError):
            return b"400 no", b""
        if not isinstance(question, dict):
            return b"400 no", b""
        if "id" not in question:
            return b"202 Accepted", b""  # A remark, not a question.
        answer = await self._reply(question)
        return b"200 OK", json.dumps(
            {"jsonrpc": "2.0", "id": question["id"], **answer}
        ).encode()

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
        tool = self._tools.get(str(given.get("name")))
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
