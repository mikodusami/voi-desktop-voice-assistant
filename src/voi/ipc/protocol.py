"""How Python and the Swift app package their messages.

Four bytes of length, one byte of kind, then the content. Like a parcel: how big, what
sort, and the thing itself. ``macos/Sources/Wire.swift`` does exactly the same.

Requirements: R17.5.
"""

import asyncio
import json
from typing import Any, Final

__all__ = [
    "AUDIO",
    "IMAGE",
    "JSON",
    "MAX_MESSAGE",
    "VERSION",
    "ProtocolError",
    "pack",
    "read",
]

VERSION: Final[int] = 1
"""Raised whenever old and new would misunderstand each other."""

JSON: Final[int] = ord("J")
AUDIO: Final[int] = ord("A")
IMAGE: Final[int] = ord("I")

MAX_MESSAGE: Final[int] = 64 * 1024
"""Biggest content. Two seconds of audio. Nobody needs more in one go."""


class ProtocolError(Exception):
    """The other side sent nonsense. Hang up."""


def pack(message: dict[str, Any]) -> bytes:
    """Package a JSON message, refusing non-standard numbers and oversized frames."""
    try:
        content = json.dumps(message, allow_nan=False, ensure_ascii=False).encode()
    except (TypeError, ValueError):
        raise ProtocolError("unusable message") from None
    if len(content) > MAX_MESSAGE:
        raise ProtocolError("message too large")
    return len(content).to_bytes(4, "big") + bytes([JSON]) + content


async def read(reader: asyncio.StreamReader) -> tuple[int, Any]:
    """Return the next message: its kind, and a JSON object or audio bytes.

    Raises ``ProtocolError`` for nonsense and ``IncompleteReadError`` when the line
    ends.
    """
    head = await reader.readexactly(5)
    length, kind = int.from_bytes(head[:4], "big"), head[4]
    if length > MAX_MESSAGE or kind not in {JSON, AUDIO, IMAGE}:
        raise ProtocolError("unusable head")
    content = await reader.readexactly(length)
    if kind == IMAGE:
        return kind, content
    if kind == AUDIO:
        if length % 2:
            raise ProtocolError("half a sample")
        return kind, content
    try:
        message = json.loads(content)
    except (ValueError, RecursionError):
        raise ProtocolError("not JSON") from None
    if not isinstance(message, dict):
        raise ProtocolError("not an object")
    return kind, message
