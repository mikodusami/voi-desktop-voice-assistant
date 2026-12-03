"""The electricity meter on the line to Anthropic.

It looks at each answer as it passes and reads the token counts that Anthropic wrote
into it. It changes nothing and keeps nothing but the numbers. Claude's own idea of what
it cost is not asked.

Requirements: R19.3, R13.1.
"""

import json
from typing import Any, Final

from voi.execution import ladder

__all__ = ["Meter"]

_MAX_LINE: Final[int] = 4 * 1024 * 1024


def _count(value: Any) -> int:
    """Return a token count, or 0 for anything that is not one."""
    is_number = isinstance(value, int) and not isinstance(value, bool)
    return max(0, value) if is_number else 0


class Meter:
    """Reads one HTTP answer. Feed it the bytes in any portions."""

    def __init__(self) -> None:
        """Start before the first byte."""
        self._raw = b""
        self._status = 0
        self._chunked = False
        self._streamed = False
        self._in_body = False
        self._left = 0
        self._text = b""
        self._counts: dict[str, int] = {}
        self._broken = False
        self._final = False
        self.model: str | None = None

    @property
    def is_billed(self) -> bool:
        """Whether this answer can cost something. Refused requests do not."""
        return self._status == 0 or 200 <= self._status < 300

    @property
    def is_whole(self) -> bool:
        """Whether the numbers are final and were understood."""
        return self._final and not self._broken

    @property
    def usage(self) -> ladder.Usage:
        """Return the counts so far."""
        counts = self._counts
        long = counts.get("written_long", 0)
        return ladder.Usage(
            fresh=counts.get("input_tokens", 0),
            written=max(0, counts.get("cache_creation_input_tokens", 0) - long),
            written_long=long,
            cached=counts.get("cache_read_input_tokens", 0),
            output=counts.get("output_tokens", 0),
        )

    def feed(self, data: bytes) -> None:
        """Look at some bytes. Never raises: a bad meter must not cut the power."""
        if self._broken:
            return
        try:
            self._raw += data
            if not self._in_body and not self._read_head():
                return
            self._read_body()
        except (ValueError, TypeError, LookupError, AttributeError, RecursionError):
            self._broken = True
            self._raw = self._text = b""

    def finish(self) -> None:
        """The answer is over. An answer in one piece is read now."""
        if self._streamed or self._broken or not self._in_body:
            return
        try:
            answer = json.loads(self._text)
            self._note(answer)
            self._final = "usage" in answer
        except (ValueError, TypeError, LookupError, AttributeError, RecursionError):
            self._broken = True

    def _read_head(self) -> bool:
        """Read the status and the two headers that matter, once they are all here."""
        head, gap, rest = self._raw.partition(b"\r\n\r\n")
        if not gap:
            if len(self._raw) > _MAX_LINE:
                raise ValueError("the head is too long")
            return False
        lines = head.decode("latin-1").lower().split("\r\n")
        self._status = int(lines[0].split(" ")[1])
        for line in lines[1:]:
            name, _, value = line.partition(":")
            if name == "transfer-encoding":
                self._chunked = value.strip() == "chunked"
            if name == "content-type":
                self._streamed = "event-stream" in value
        self._raw = rest
        self._in_body = True
        return True

    def _read_body(self) -> None:
        """Take the content out of its packaging, and read what is complete."""
        if not self._chunked:
            self._take(self._raw)
            self._raw = b""
            return
        while self._raw:
            if self._left == 0:
                size, gap, rest = self._raw.partition(b"\r\n")
                if not gap:
                    return
                if not size:  # The line break after a portion.
                    self._raw = rest
                    continue
                self._left = int(size.split(b";")[0], 16)
                self._raw = rest
                if self._left == 0:
                    self._raw = b""
                    return
            piece = self._raw[: self._left]
            self._raw = self._raw[len(piece) :]
            self._left -= len(piece)
            self._take(piece)

    def _take(self, content: bytes) -> None:
        """Read complete lines of a stream, or collect an answer in one piece."""
        self._text += content
        if len(self._text) > _MAX_LINE:
            raise ValueError("a line is too long")
        if not self._streamed:
            return
        *lines, self._text = self._text.split(b"\n")
        for line in lines:
            if line.startswith(b"data:"):
                event = json.loads(line[5:])
                match event.get("type"):
                    case "message_start":
                        self._note(event["message"])
                    case "message_delta":
                        self._note(event)
                    case "message_stop":
                        self._final = True
                    case _:
                        pass

    def _note(self, message: dict[str, Any]) -> None:
        """Take over the numbers. Later ones replace earlier ones, and never add up."""
        if isinstance(message.get("model"), str):
            self.model = message["model"]
        usage = message.get("usage") or {}
        for name in (
            "input_tokens",
            "cache_creation_input_tokens",
            "cache_read_input_tokens",
            "output_tokens",
        ):
            if usage.get(name) is not None:
                self._counts[name] = _count(usage[name])
        kinds = usage.get("cache_creation")
        if isinstance(kinds, dict):
            self._counts["written_long"] = _count(
                kinds.get("ephemeral_1h_input_tokens")
            )
