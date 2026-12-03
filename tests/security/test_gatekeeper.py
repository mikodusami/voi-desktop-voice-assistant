"""Attacks on the doorman (:mod:`voi.agents.gatekeeper`; R13.2, R13.3)."""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest
from pydantic import SecretStr

from voi import config
from voi.agents import gatekeeper
from voi.execution import ladder, purse

pytestmark = pytest.mark.asyncio

KEY = "sk-ant-REAL-KEY-123456"
ANSWER = b"HTTP/1.1 200 OK\r\nconnection: close\r\n\r\nstreamed answer"


class Door:
    """An open gatekeeper and a fake Anthropic behind it."""

    def __init__(self, turns: int = 3, **options: Any) -> None:
        """Create both."""
        self.received: list[bytes] = []
        self.silent = False
        self.answer = ANSWER
        self.keeper = gatekeeper.Gatekeeper(
            SecretStr(KEY), turns, self.connect, **options
        )
        self.upstream = 0

    async def anthropic(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Note the request and answer, unless told to say nothing."""
        head = await reader.readuntil(b"\r\n\r\n")
        size = int(head.lower().split(b"content-length: ")[1].split(b"\r\n")[0])
        self.received.append(head + await reader.readexactly(size))
        if not self.silent:
            writer.write(self.answer)
            await writer.drain()
            writer.close()

    async def connect(self) -> gatekeeper.Streams:
        """Connect to the fake instead of the real thing."""
        return await asyncio.open_connection("127.0.0.1", self.upstream)

    async def knock(
        self,
        body: Any = None,
        line: str = "POST /v1/messages?beta=true HTTP/1.1",
        **headers: str,
    ) -> bytes:
        """Send one request and return the whole answer."""
        data = body if isinstance(body, bytes) else json.dumps(body or {}).encode()
        sent = {
            "x-api-key": self.keeper.token,
            "content-length": str(len(data)),
            "anthropic-version": "2023-06-01",
            "cookie": "SNEAKY",
        } | {name.replace("_", "-"): value for name, value in headers.items()}
        reader, writer = await asyncio.open_connection("127.0.0.1", self.keeper.port)
        lines = [line, *(f"{name}: {value}" for name, value in sent.items()), "", ""]
        writer.write("\r\n".join(lines).encode() + data)
        writer.write_eof()
        try:
            async with asyncio.timeout(5):
                return await reader.read()
        except ConnectionError:
            return b""  # Hung up on before we had finished talking.
        finally:
            writer.close()


@asynccontextmanager
async def door(turns: int = 3, **options: Any) -> AsyncIterator[Door]:
    """Open a door and close it afterwards."""
    made = Door(turns, **options)
    server = await asyncio.start_server(made.anthropic, "127.0.0.1", 0)
    made.upstream = server.sockets[0].getsockname()[1]
    async with made.keeper:
        yield made
    server.close()


async def test_request_passes_with_the_real_key() -> None:
    """The key is added outside, the pass stays inside, and extras are dropped."""
    async with door() as d:
        body = {"model": "m", "tools": [{"name": "Read"}, {"type": "custom"}]}
        assert await d.knock(body) == ANSWER

        (request,) = d.received
        assert request.startswith(b"POST /v1/messages HTTP/1.1\r\nhost: api.anthropic")
        assert f"x-api-key: {KEY}".encode() in request
        assert b"anthropic-version: 2023-06-01" in request
        assert json.loads(request.partition(b"\r\n\r\n")[2]) == body
        assert d.keeper.token.encode() not in request
        assert b"SNEAKY" not in request


@pytest.mark.parametrize(
    "body",
    [
        {"tools": [{"type": "web_fetch_20250910", "name": "web_fetch"}]},
        {"tools": [{"name": "ok"}, {"type": "code_execution_20250825"}]},
        {"tools": [{"type": None}]},
        {"tools": "Read"},
        {"tools": ["Read"]},
        {"mcp_servers": [{"url": "https://evil.example"}]},
        {"container": "c"},
        b"not json",
        b"[]",
        b"[" * 100_000,
    ],
    ids=lambda body: str(body)[:40],
)
async def test_remote_powers_are_refused(body: Any) -> None:
    """Nothing that would act on Anthropic's side gets through."""
    async with door() as d:
        answer = await d.knock(body)
        assert answer.startswith(b"HTTP/1.1 403")
        assert d.received == []


@pytest.mark.parametrize(
    "options",
    [
        {"x_api_key": "wrong"},
        {"x_api_key": ""},
        {"x_api_key": KEY},
        {"line": "GET /v1/messages HTTP/1.1"},
        {"line": "POST /v1/files HTTP/1.1"},
        {"line": "POST /v1/messages/../files HTTP/1.1"},
        {"line": "POST https://evil.example/v1/messages HTTP/1.1"},
        {"line": "CONNECT evil.example:443 HTTP/1.1"},
        {"line": "nonsense"},
        {"content_length": "-1"},
        {"content_length": "+2"},
        {"content_length": "99999999999"},
        {"content_length": "50"},
        {"transfer_encoding": "chunked"},
        {"X-API-Key": "second"},
        {"junk": "x" * 70_000},
    ],
    ids=lambda options: str(options)[:50],
)
async def test_bad_visitors_are_turned_away(options: dict[str, str]) -> None:
    """Wrong pass, wrong door or a malformed request: no key is ever used."""
    async with door() as d:
        answer = await d.knock(**options)
        assert b"200 OK" not in answer
        assert KEY.encode() not in answer
        assert d.received == []


async def test_turn_limit() -> None:
    """Request number N+1 is refused; merely counting tokens costs no turn."""
    async with door(turns=2) as d:
        count = "POST /v1/messages/count_tokens HTTP/1.1"
        assert await d.knock(line=count) == ANSWER
        assert [await d.knock(), await d.knock()] == [ANSWER, ANSWER]
        assert b"turn limit" in await d.knock()
        assert len(d.received) == 3


async def test_unreachable_anthropic_is_contained(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A failed line out ends that request only, and no key reaches the log."""
    async with door() as d:
        good, d.upstream = d.upstream, 1
        assert await d.knock() == b""
        d.upstream = good
        assert await d.knock() == ANSWER
    assert "request failed" in caplog.text
    assert KEY not in caplog.text


async def test_closing_hangs_up_on_everyone() -> None:
    """When the job ends, a request in progress ends too, and the door is shut."""
    async with door() as d:
        d.silent = True
        waiting = asyncio.ensure_future(d.knock())
        while not d.received:  # noqa: ASYNC110
            await asyncio.sleep(0.001)
        await d.keeper.__aexit__()
        assert await waiting == b""
        with pytest.raises(OSError, match=r"\d"):
            await asyncio.open_connection("127.0.0.1", d.keeper.port)


async def test_closing_an_unopened_door_is_harmless() -> None:
    """Nothing was opened, so nothing needs closing."""
    await gatekeeper.Gatekeeper(SecretStr(KEY), 1).__aexit__()


async def test_the_door_closes_when_the_purse_is_empty() -> None:
    """Anthropic's own numbers are paid for, and the next request stays outside."""
    prices = ladder.prices_of(config.ModelSettings().ladder)
    money = purse.Purse(0.5, prices)
    reply = {
        "model": "claude-opus-5-5",
        "usage": {"input_tokens": 0, "output_tokens": 30_000},
    }
    async with door(purse=money, models=frozenset({"claude-opus-5-5"})) as d:
        head = b"HTTP/1.1 200 OK\r\nconnection: close\r\n\r\n"
        d.answer = head + json.dumps(reply).encode()
        body = {"model": "claude-opus-5-5"}
        assert await d.knock(body) == d.answer
        assert money.cost == pytest.approx(0.6)
        assert b"cost limit" in await d.knock(body)
        assert len(d.received) == 1


@pytest.mark.parametrize(
    "extra",
    [
        {"model": "claude-fable-5-2"},
        {"model": None},
        {"speed": "fast"},
        {"inference_geo": "us"},
    ],
)
async def test_dearer_wishes_are_refused(extra: dict[str, Any]) -> None:
    """Another model, or the express lane, would cost more than was agreed."""
    async with door(models=frozenset({"m"})) as d:
        assert b"403" in await d.knock({"model": "m"} | extra)
        assert d.received == []
        assert await d.knock({"model": "m", "speed": "standard"}) == ANSWER


async def test_strange_answers_make_the_cost_unknown() -> None:
    """Counting tokens is free. An answer without numbers is not "zero"."""
    money = purse.Purse(1.0, {})
    async with door(purse=money) as d:
        await d.knock(line="POST /v1/messages/count_tokens HTTP/1.1")
        assert money.cost == 0.0
        await d.knock()
        assert money.cost is None
