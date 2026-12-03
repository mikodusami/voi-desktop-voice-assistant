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
