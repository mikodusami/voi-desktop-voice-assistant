"""Reading Anthropic's numbers from passing answers (R19.3, R13.1)."""

import json
import time
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from voi.agents import meter
from voi.execution import ladder

START = {
    "type": "message_start",
    "message": {
        "model": "claude-x",
        "usage": {
            "input_tokens": 10,
            "cache_creation_input_tokens": 30,
            "cache_read_input_tokens": 5,
            "cache_creation": {"ephemeral_1h_input_tokens": 20},
            "output_tokens": 1,
        },
    },
}
DELTA = {"type": "message_delta", "delta": {}, "usage": {"output_tokens": 70}}
STOP = {"type": "message_stop"}


def _stream(*events: Any, chunks: int = 0, head: str = "") -> bytes:
    """Write an answer as Anthropic streams it."""
    body = "".join(
        f"event: {e.get('type')}\ndata: {json.dumps(e)}\n\n" for e in events
    ).encode()
    lines = "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream; charset=utf-8\r\n"
    if not chunks:
        return f"{lines}{head}\r\n".encode() + body
    packed = b"".join(
        b"%x\r\n%b\r\n" % (len(body[i : i + chunks]), body[i : i + chunks])
        for i in range(0, len(body), chunks)
    )
    return f"{lines}Transfer-Encoding: chunked\r\n\r\n".encode() + packed + b"0\r\n\r\n"


def _read(data: bytes, portion: int = 1_000_000) -> meter.Meter:
    """Feed an answer in portions."""
    made = meter.Meter()
    for start in range(0, len(data), portion):
        made.feed(data[start : start + portion])
    made.finish()
    return made


@given(chunks=st.integers(0, 60), portion=st.integers(1, 80))
def test_numbers_survive_any_packaging(chunks: int, portion: int) -> None:
    """Cut the answer wherever you like. Later counts replace earlier ones."""
    made = _read(_stream(START, {"type": "ping"}, DELTA, STOP, chunks=chunks), portion)
    assert (made.is_whole, made.is_billed, made.model) == (True, True, "claude-x")
    assert made.usage == ladder.Usage(10, 10, 20, 5, 70)


def test_answer_in_one_piece() -> None:
    """Not everything is streamed."""
    body = json.dumps(START["message"]).encode()
    made = _read(b"HTTP/1.1 200 OK\r\ncontent-type: application/json\r\n\r\n" + body, 7)
    assert made.is_whole
    assert made.usage.fresh == 10


def test_refused_requests_are_free() -> None:
    """An error is not an answer."""
    made = _read(b"HTTP/1.1 529 Overloaded\r\n\r\n{}")
    assert not made.is_billed


@pytest.mark.parametrize(
    "data",
    [
        _stream(START, DELTA),
        b"",
        b"HTTP/1.1 200 OK\r\n\r\nhello",
        b"HTTP/1.1 200 OK\r\n\r\n[]",
        b"HTTP/1.1 200 OK\r\n\r\n{}",
        b"HTTP/1.1 banana\r\n\r\n",
        b"nonsense\r\n\r\n",
        _stream(START).replace(b"{", b"["),
        b"HTTP/1.1 200 OK\r\ntransfer-encoding: chunked\r\n\r\nzz\r\nx",
        b"x" * 5_000_000,
    ],
)
def test_half_or_strange_answers_are_not_final(data: bytes) -> None:
    """Then the cost is unknown, which counts in full. It never raises."""
    made = _read(data)
    made.feed(b"more")
    assert not made.is_whole


def test_nonsense_numbers_count_as_nothing() -> None:
    """Negative tokens would be a nice discount."""
    usage = {"input_tokens": -5, "output_tokens": True, "cache_read_input_tokens": "9"}
    made = _read(_stream({"type": "message_start", "message": {"usage": usage}}, STOP))
    assert made.usage == ladder.Usage()
    assert made.model is None


def test_big_answers_are_read_in_small_portions_quickly() -> None:
    """A 3 MB answer in 1 KB portions takes a moment, not a coffee break."""
    answer = json.dumps(
        {"model": "m", "text": "x" * 3_000_000, "usage": {"output_tokens": 5}}
    ).encode()
    began = time.perf_counter()
    made = _read(b"HTTP/1.1 200 OK\r\n\r\n" + answer, 1000)
    chunked = b"HTTP/1.1 200 OK\r\ntransfer-encoding: chunked\r\n\r\n"
    packed = _read(chunked + b"%x\r\n" % len(answer) + answer + b"\r\n0\r\n\r\n", 1000)
    assert time.perf_counter() - began < 2
    for one in (made, packed):
        assert (one.is_whole, one.usage.output) == (True, 5)


@given(portion=st.integers(1, 40))
def test_trailing_headers_after_the_last_portion(portion: int) -> None:
    """Headers may follow the last portion, also in a later packet. No error."""
    data = _stream(START, DELTA, STOP, chunks=25)
    data = data.removesuffix(b"\r\n") + b"x-trailer: yes\r\nserver-timing: 1\r\n\r\n"
    made = _read(data, portion)
    assert made.is_whole
    assert made.usage == ladder.Usage(10, 10, 20, 5, 70)
