"""The doorman: the room's only way out, and it leads only to Anthropic.

Claude thinks this is the Anthropic API. It is a tiny local server that checks every
request, adds the real API key and passes it on. Claude never holds the key. It has a
throwaway pass that works here, for this one job, and opens nothing else.

Turned away at the door:

- anyone without the pass, which also covers other programs on this Mac;
- anything but a message request;
- requests for tools that run on Anthropic's side, such as fetching a web page. Those
  would be a back door: "please visit evil.com/?secret=..." leaks without using our
  network at all;
- requests for a model that is too expensive for this job, or for premium speed or
  priority service;
- pictures or documents given as a web address. Anthropic would fetch them, so the
  address itself could carry secrets out;
- request number N+1. This is the turn limit, kept where Claude cannot argue with it;
- requests without money. The doorman reads Anthropic's own token counts from each
  answer, pays from the job's purse and shuts the door when it is empty. If one answer
  could not be priced, the door shuts too: "no idea" is not "free";
- wishes hidden in the small print: experimental features that are not on the list, or
  a request that says the same thing twice and means it differently.

Paid requests go through one at a time, so that each one sees what the last one cost.

Requirements: R09, R13.2, R13.3.
"""

import asyncio
import contextlib
import hmac
import json
import logging
import re
import secrets
import ssl
from collections.abc import Awaitable, Callable
from typing import Any, Final

from pydantic import SecretStr

from voi.agents import meter
from voi.execution import purse as purses

__all__ = ["HOST", "Gatekeeper", "connect_to_anthropic"]

HOST: Final[str] = "api.anthropic.com"
"""The only place requests go."""

_PATHS: Final[frozenset[str]] = frozenset({"/v1/messages", "/v1/messages/count_tokens"})
_PASSED_ON: Final[tuple[str, ...]] = (
    "accept",
    "anthropic-beta",
    "anthropic-version",
    "content-type",
)
_BETAS: Final[frozenset[str]] = frozenset(
    {
        "claude-code-20250219",
        "context-management-2025-06-27",
        "effort-2025-11-24",
        "interleaved-thinking-2025-05-14",
        "mid-conversation-system-2026-04-07",
        "mid-conversation-tool-changes-2026-07-01",
        "per-turn-control-2026-07-01",
        "prompt-caching-scope-2026-01-05",
        "thinking-token-count-2026-05-13",
        "token-counting-2024-11-01",
    }
)
"""Experimental features that may be asked for. Claude Code 2.1.335 was watched to see
what it needs. Others are struck out, such as the one that doubles the price of long
prompts and those that work on Anthropic's side. A newer Claude Code may need a new
name; the log says which one was struck out."""

_MAX_HEAD: Final[int] = 64 * 1024
_MAX_BODY: Final[int] = 32 * 1024 * 1024
_SECONDS: Final[float] = 600.0
_HEAD_SECONDS: Final[float] = 30.0
_MOST_VISITORS: Final[int] = 64
_MOST_BODIES: Final[int] = 3
_COUNTS_PER_TURN: Final[int] = 4

_HEADER_NAME: Final[re.Pattern[str]] = re.compile(r"[A-Za-z0-9-]+")

_log = logging.getLogger(__name__)

Streams = tuple[asyncio.StreamReader, asyncio.StreamWriter]
"""A two-way connection: one end to read, one end to write."""


async def connect_to_anthropic() -> Streams:
    """Open an encrypted line to Anthropic and check that it really is Anthropic."""
    return await asyncio.open_connection(
        HOST, 443, ssl=ssl.create_default_context(), server_hostname=HOST
    )


class _RefusedError(Exception):
    """A request that does not get past the door. The message holds no content."""


def _once(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Build a JSON object, refusing one that says something twice."""
    made = dict(pairs)
    if len(made) != len(pairs):
        raise ValueError("a name appears twice")
    return made


def _checked(
    body: bytes, models: frozenset[str] | None, purse: purses.Purse | None
) -> bytes:
    """Refuse anything that would make Anthropic's side act for the agent.

    An ordinary tool has no ``type``, or the type ``custom``, and runs in the room.
    Every other type runs somewhere else. Unknown types are refused too.

    Returns the request written out again from what was checked. Two readers can
    disagree about odd JSON, and then the original would mean something else over there.
    """
    try:
        request: Any = json.loads(body, object_pairs_hook=_once)
    except (ValueError, RecursionError):
        raise _RefusedError("the body is not JSON") from None
    if not isinstance(request, dict):
        raise _RefusedError("the body is not an object")
    if request.get("mcp_servers") or request.get("container"):
        raise _RefusedError("remote services are not allowed")
    if models is not None and request.get("model") not in models:
        raise _RefusedError("this job may not use that model")
    if purse is not None and not purse.knows(request.get("model")):
        raise _RefusedError("that model has no price in the settings")
    if request.get("speed", "standard") != "standard" or request.get("inference_geo"):
        raise _RefusedError("surcharges are not allowed")
    if request.get("service_tier", "standard_only") not in ("standard_only", "auto"):
        raise _RefusedError("surcharges are not allowed")
    if "service_tier" in request:
        # "auto" may use priority capacity, which can cost more. Standard it is.
        request["service_tier"] = "standard_only"
    if _carried_out(request.get("messages")) or _carried_out(request.get("system")):
        raise _RefusedError("things to fetch from the web are not allowed")
    tools = request.get("tools") or []
    if not isinstance(tools, list) or any(
        not isinstance(tool, dict) or tool.get("type", "custom") != "custom"
        for tool in tools
    ):
        raise _RefusedError("tools that run elsewhere are not allowed")
    try:
        return json.dumps(request, allow_nan=False, separators=(",", ":")).encode()
    except (ValueError, RecursionError):
        raise _RefusedError("the body is not JSON") from None


_SOURCES: Final[frozenset[str]] = frozenset({"base64", "text", "content"})
"""Ways a picture or document may arrive: inside the request. Not "url", which makes
Anthropic fetch it, and not "file", which points at uploads this door never allowed."""


def _carried_out(value: Any) -> bool:
    """Return whether anything, however deeply nested, asks Anthropic to fetch a thing.

    Tool results can hold pictures and documents too, so the whole request is searched,
    not only the top of each message. JSON was already limited in depth by the parser.
    """
    waiting = [value]
    while waiting:
        item = waiting.pop()
        if isinstance(item, dict):
            source = item.get("source")
            if isinstance(source, dict) and source.get("type") not in _SOURCES:
                return True
            waiting.extend(item.values())
        elif isinstance(item, list):
            waiting.extend(item)
    return False


def _known_betas(header: str) -> str:
    """Return the experimental features that may be asked for, in their old order."""
    names = [name.strip() for name in header.split(",") if name.strip()]
    for name in names:
        if name not in _BETAS:
            # It came from the room, so the log gets a short, plain version.
            plain = "".join(c for c in name if c.isalnum() or c == "-")[:60]
            _log.warning("experimental feature struck out: %s", plain)
    return ",".join(name for name in names if name in _BETAS)


class Gatekeeper:
    """One doorman for one job. Use it with ``async with``."""

    def __init__(
        self,
        key: SecretStr,
        max_requests: int,
        connect: Callable[[], Awaitable[Streams]] = connect_to_anthropic,
        *,
        purse: purses.Purse | None = None,
        models: frozenset[str] | None = None,
    ) -> None:
        """Prepare the door.

        - ``key``: the real API key. It stays out here.
        - ``max_requests``: how many message requests may pass.
        - ``connect``: opens the line out. The tests bring their own.
        - ``purse``: the job's money. Without one, nothing is counted.
        - ``models``: the models that may be asked for, or ``None`` for any.
        """
        self._key = key
        self._left = max_requests
        self._counts_left = max_requests * _COUNTS_PER_TURN
        self._connect = connect
        self._purse = purse
        self._models = models
        self._server: asyncio.Server | None = None
        self._visitors: set[asyncio.Task[Any]] = set()
        self._bodies = asyncio.Semaphore(_MOST_BODIES)
        self._paying = asyncio.Lock()
        self.token = secrets.token_urlsafe(32)
        self.port = 0

    async def __aenter__(self) -> "Gatekeeper":
        """Open the door on a free port that only this Mac can reach."""
        self._server = await asyncio.start_server(
            self._serve, "127.0.0.1", 0, limit=_MAX_HEAD
        )
        self.port = self._server.sockets[0].getsockname()[1]
        return self

    async def __aexit__(self, *_error: object) -> None:
        """Shut the door and show everybody out."""
        if self._server is None:
            return
        self._server.close()
        for visitor in self._visitors:
            visitor.cancel()
        await asyncio.gather(*self._visitors, return_exceptions=True)
        await self._server.wait_closed()

    async def _serve(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Handle one visitor, then close. One request per connection: simple."""
        if len(self._visitors) >= _MOST_VISITORS:
            writer.close()
            return
        if (visitor := asyncio.current_task()) is not None:
            self._visitors.add(visitor)
            visitor.add_done_callback(self._visitors.discard)
        try:
            async with asyncio.timeout(_SECONDS):
                try:
                    await self._welcome(reader, writer)
                except _RefusedError as refusal:
                    _log.warning("agent request refused: %s", refusal)
                    await _refuse(writer, str(refusal))
        except asyncio.CancelledError:
            pass  # The job is over.
        except Exception as error:
            # The type only: the message could quote the request.
            _log.warning("agent request failed: %s", type(error).__name__)
        finally:
            writer.close()

    async def _welcome(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Check one request and pass it on.

        Only a few requests may be in memory at once, and only one paid request may be
        on its way. Ten requests that all look into the purse before any of them has
        been paid for would all find the same five cents.
        """
        path, headers = await self._read_head(reader)
        async with self._bodies:
            body = await self._read_body(reader, headers)
            body = await asyncio.to_thread(_checked, body, self._models, self._purse)
            if path != "/v1/messages":
                self._check_money()
                if self._counts_left <= 0:
                    raise _RefusedError("the limit for counting tokens is reached")
                self._counts_left -= 1
                await self._forward(self._new_head(path, headers, body), body, writer)
                return
            async with self._paying:
                self._check_money()
                if self._left <= 0:
                    raise _RefusedError("the turn limit is reached")
                self._left -= 1
                await self._forward(self._new_head(path, headers, body), body, writer)

    def _check_money(self) -> None:
        """Refuse if the purse is empty, or if nobody knows what is in it any more."""
        if self._purse is None:
            return
        if self._purse.left <= 0:
            raise _RefusedError("the cost limit is reached")
        if not self._purse.is_complete:
            raise _RefusedError("the cost so far is unknown")

    async def _read_head(
        self, reader: asyncio.StreamReader
    ) -> tuple[str, dict[str, str]]:
        """Read and check everything before the body. Return the path and headers."""
        try:
            async with asyncio.timeout(_HEAD_SECONDS):
                raw = await reader.readuntil(b"\r\n\r\n")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, TimeoutError):
            raise _RefusedError("the request head is unusable") from None
        lines = raw.decode("latin-1").split("\r\n")
        headers: dict[str, str] = {}
        for line in lines[1:-2]:
            name, colon, value = line.partition(":")
            if (
                not colon
                or name.lower() in headers
                or not _HEADER_NAME.fullmatch(name)
                # A lone line break would become a header of its own further on.
                or any(char < " " and char != "\t" for char in value)
            ):
                raise _RefusedError("a header is unusable")
            headers[name.lower()] = value.strip()
        if not hmac.compare_digest(
            headers.get("x-api-key", "").encode(), self.token.encode()
        ):
            raise _RefusedError("the pass is wrong")
        words = lines[0].split(" ")
        path = words[1].partition("?")[0] if len(words) == 3 else ""
        if words[0] != "POST" or path not in _PATHS:
            raise _RefusedError("only message requests are allowed")
        length = headers.get("content-length", "")
        if (
            "transfer-encoding" in headers
            or not (length.isascii() and length.isdigit() and len(length) < 12)
            or int(length) > _MAX_BODY
        ):
            raise _RefusedError("the body length is unusable")
        return path, headers

    async def _read_body(
        self, reader: asyncio.StreamReader, headers: dict[str, str]
    ) -> bytes:
        """Read exactly the announced number of bytes."""
        try:
            async with asyncio.timeout(_HEAD_SECONDS):
                return await reader.readexactly(int(headers["content-length"]))
        except (asyncio.IncompleteReadError, TimeoutError):
            raise _RefusedError("the body is incomplete") from None

    def _new_head(self, path: str, headers: dict[str, str], body: bytes) -> bytes:
        """Build the head from scratch, so nothing unexpected hitches a ride."""
        passed = {name: headers[name] for name in _PASSED_ON if name in headers}
        if betas := _known_betas(passed.pop("anthropic-beta", "")):
            passed["anthropic-beta"] = betas
        head = [f"POST {path} HTTP/1.1", f"host: {HOST}", "connection: close"]
        head += [f"{name}: {value}" for name, value in passed.items()]
        head += [
            "accept-encoding: identity",
            f"content-length: {len(body)}",
            f"x-api-key: {self._key.get_secret_value()}",
        ]
        return "\r\n".join([*head, "", ""]).encode("latin-1")

    async def _forward(
        self, head: bytes, body: bytes, writer: asyncio.StreamWriter
    ) -> None:
        """Pass a request on and stream the answer back, piece by piece.

        However this ends, what Anthropic has reported so far is paid for.
        """
        upstream, outgoing = await self._connect()
        reader = meter.Meter()
        try:
            outgoing.write(head + body)
            await outgoing.drain()
            while chunk := await upstream.read(65_536):
                reader.feed(chunk)
                writer.write(chunk)
                await writer.drain()
            reader.finish()
        finally:
            outgoing.close()
            is_count = head.startswith(b"POST /v1/messages/count_tokens")  # Free.
            if self._purse is not None and reader.is_billed and not is_count:
                self._purse.pay(reader.model, reader.usage, whole=reader.is_whole)


async def _refuse(writer: asyncio.StreamWriter, reason: str) -> None:
    """Say no in a way that Claude Code understands and does not retry."""
    body = json.dumps(
        {
            "type": "error",
            "error": {"type": "permission_error", "message": f"Voi: {reason}"},
        }
    ).encode()
    with contextlib.suppress(OSError):
        writer.write(
            b"HTTP/1.1 403 Forbidden\r\ncontent-type: application/json\r\n"
            b"connection: close\r\ncontent-length: %d\r\n\r\n%b" % (len(body), body)
        )
        await writer.drain()
