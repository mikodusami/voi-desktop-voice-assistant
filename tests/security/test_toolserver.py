"""The counter where Claude asks Voi for things (R13.2, R13.3)."""

import asyncio
import json
from typing import Any

import pytest

from voi.agents import toolserver

pytestmark = pytest.mark.asyncio


def _counter(work: Any) -> toolserver.ToolServer:
    """Return a counter with one tool."""
    return toolserver.ToolServer(
        [toolserver.Tool("look", "Look.", {"type": "object"}, work)]
    )


async def _echo(given: dict[str, Any]) -> str:
    """Return what came in, or fail as told."""
    if given.get("fail") == "kindly":
        raise toolserver.ToolError("not today")
    if given.get("fail"):
        raise RuntimeError("SECRET")
    return json.dumps(given)


async def _ask(
    counter: toolserver.ToolServer, body: Any, *, token: str | None = None, **odd: str
) -> tuple[int, Any]:
    """Send one request and return the status and the answer."""
    data = body if isinstance(body, bytes) else json.dumps(body).encode()
    reader, writer = await asyncio.open_connection("127.0.0.1", counter.port)
    line = odd.get("line", "POST / HTTP/1.1")
    length = odd.get("length", str(len(data)))
    writer.write(
        f"{line}\r\nauthorization: Bearer {token or counter.token}\r\n"
        f"content-length: {length}\r\n\r\n".encode()
        + data
    )
    writer.write_eof()
    async with asyncio.timeout(5):
        raw = await reader.read()
    writer.close()
    head, _, rest = raw.partition(b"\r\n\r\n")
    status = int(head.split(b" ")[1]) if head else 0
    return status, json.loads(rest) if rest else None


def _call(**arguments: Any) -> dict[str, Any]:
    """Build a tool call."""
    given = {"name": "look", "arguments": arguments}
    return {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": given}


async def test_the_protocol() -> None:
    """Hello, the list, a call, and remarks that need no answer."""
    async with _counter(_echo) as counter:
        hello = {"id": 1, "method": "initialize", "params": {"protocolVersion": "x"}}
        _, answer = await _ask(counter, hello)
        assert answer["result"]["protocolVersion"] == "x"
        _, listed = await _ask(counter, {"id": 2, "method": "tools/list"})
        assert [tool["name"] for tool in listed["result"]["tools"]] == ["look"]
        _, called = await _ask(counter, _call(a=1))
        assert called["result"] == {
            "content": [{"type": "text", "text": '{"a": 1}'}],
            "isError": False,
        }
        assert await _ask(counter, {"method": "notifications/x"}) == (202, None)
        assert (await _ask(counter, {"id": 3, "method": "ping"}))[1]["result"] == {}
        assert (
            "error" in (await _ask(counter, {"id": 4, "method": "resources/list"}))[1]
        )
        assert counter.names == ("mcp__voi__look",)
        assert str(counter.port) in counter.config


async def test_failures_say_only_what_is_safe(caplog: pytest.LogCaptureFixture) -> None:
    """A planned refusal is passed on. A crash is "that did not work"."""
    async with _counter(_echo) as counter:
        for fail, words in (("kindly", "not today"), ("hard", "did not work")):
            _, answer = await _ask(counter, _call(fail=fail))
            assert answer["result"]["isError"]
            assert words in answer["result"]["content"][0]["text"]
        wrong = _call() | {"params": {"name": "rm", "arguments": 5}}
        assert "no such tool" in str((await _ask(counter, wrong))[1])
        nameless = _call() | {"params": {"name": None, "arguments": {}}}
        assert "no such tool" in str((await _ask(counter, nameless))[1])
    assert "SECRET" not in caplog.text


async def test_rude_visitors() -> None:
    """Wrong pass, wrong door, odd lengths and nonsense: nothing is carried out."""
    used: list[Any] = []

    async def work(given: dict[str, Any]) -> str:
        """Note it."""
        used.append(given)
        return ""

    async with _counter(work) as counter:
        assert (await _ask(counter, _call(), token="wrong"))[0] == 401  # noqa: S106
        assert (await _ask(counter, _call(), line="GET / HTTP/1.1"))[0] == 405
        assert (await _ask(counter, _call(), line="POST /x HTTP/1.1"))[0] == 405
        for length in ("-1", "x", "99999999"):
            assert (await _ask(counter, _call(), length=length))[0] == 413
        for body in (b"not json", b"[]", b"[" * 100_000):
            assert (await _ask(counter, body))[0] == 400
        assert (await _ask(counter, b"{}", length="50"))[0] == 0
    assert used == []


async def test_one_at_a_time_and_over_when_it_closes() -> None:
    """Two wishes queue up. Closing stops what is being done."""
    running = 0
    most = 0
    ended: list[str] = []

    async def work(given: dict[str, Any]) -> str:
        """Take a moment, or for ever."""
        nonlocal running, most
        running += 1
        most = max(most, running)
        try:
            await asyncio.sleep(60 if given.get("slow") else 0.02)
        except asyncio.CancelledError:
            ended.append("stopped")
            raise
        finally:
            running -= 1
        return "done"

    counter = _counter(work)
    async with counter:
        await asyncio.gather(*(_ask(counter, _call()) for _ in range(5)))
        slow = asyncio.ensure_future(_ask(counter, _call(slow=True)))
        while not running:  # noqa: ASYNC110
            await asyncio.sleep(0.001)
    assert (await slow)[0] == 0
    assert (most, ended) == (1, ["stopped"])
    await toolserver.ToolServer([]).__aexit__()


async def _raw(counter: toolserver.ToolServer, data: bytes) -> bytes:
    """Send bytes as they are and return everything that comes back."""
    reader, writer = await asyncio.open_connection("127.0.0.1", counter.port)
    writer.write(data)
    writer.write_eof()
    async with asyncio.timeout(5):
        raw = await reader.read()
    writer.close()
    return raw


async def test_one_request_is_never_read_as_two() -> None:
    """A refused request with a body ends the connection, or its body would be next."""
    used: list[Any] = []

    async def work(given: dict[str, Any]) -> str:
        """Note it."""
        used.append(given)
        return "done"

    async with _counter(work) as counter:
        call = json.dumps(_call(x=1)).encode()
        hidden = (
            b"POST / HTTP/1.1\r\nauthorization: Bearer %b\r\n"
            b"content-length: %d\r\n\r\n%b" % (counter.token.encode(), len(call), call)
        )
        wrapped = b"POST /x HTTP/1.1\r\nauthorization: Bearer %b\r\n" % (
            counter.token.encode()
        )
        wrapped += b"content-length: %d\r\n\r\n%b" % (len(hidden), hidden)
        assert (await _raw(counter, wrapped)).count(b"HTTP/1.1") == 1
        for extra in (
            b"content-length: 2\r\ncontent-length: 0\r\n",
            b"transfer-encoding: chunked\r\ncontent-length: 2\r\n",
        ):
            odd = b"POST / HTTP/1.1\r\nauthorization: Bearer %b\r\n%b\r\n{}" % (
                counter.token.encode(),
                extra,
            )
            assert (await _raw(counter, odd)).startswith(b"HTTP/1.1 400")
        assert used == []
        # Claude Code's empty request for news is refused, and the line stays usable.
        asked = b"GET / HTTP/1.1\r\nauthorization: Bearer %b\r\n\r\n" % (
            counter.token.encode()
        )
        both = await _raw(counter, asked + hidden)
        assert both.startswith(b"HTTP/1.1 405")
        assert b"HTTP/1.1 200" in both
    assert used == [{"x": 1}]


async def test_strangers_cannot_crowd_out_claude(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Connections without the pass get a few seconds, and make room when it is full."""
    monkeypatch.setattr(toolserver, "_STRANGER_SECONDS", 30.0)
    async with _counter(_echo) as counter:
        crowd = [
            await asyncio.open_connection("127.0.0.1", counter.port)
            for _ in range(toolserver._MOST_VISITORS + 2)
        ]
        await asyncio.sleep(0.1)
        assert (await _ask(counter, _call(a=1)))[0] == 200
        for _reader, writer in crowd:
            writer.close()
    monkeypatch.setattr(toolserver, "_STRANGER_SECONDS", 0.1)
    async with _counter(_echo) as counter:
        reader, writer = await asyncio.open_connection("127.0.0.1", counter.port)
        async with asyncio.timeout(5):
            assert await reader.read() == b""  # Shown out.
        writer.close()
