"""Reads what Claude Code reports while it works, one line of JSON at a time.

Three things are taken out, and the rest is dropped at once:

- each tool it says it uses, as a kind of step and a file name inside the copy;
- how many of Voi's own messages it has taken in, which tells whether a change you made
  while it worked reached it (``agents.steering``);
- the last line, which is its final answer.

File contents and Claude's own words pass through here and are not kept, except for that
final answer. All of it is untrusted text from inside the room. A line that makes no
sense is skipped, because a picture on a map is not worth a crash.

Requirements: R09, R13.1, R17.9.
"""

import contextlib
import json
from collections.abc import Callable
from typing import Any, Final

from voi.execution import steps

__all__ = ["StreamReader"]

_MAX_LINE: Final[int] = 8 * 1024 * 1024
_MOST_REPEAT: Final[int] = 64 * 1024
"""Voi's own messages are short; a longer "repeat" is not one of them."""
_KINDS: Final[dict[str, str]] = {
    "Read": "read",
    "Grep": "search",
    "Glob": "search",
    "Edit": "edit",
    "Write": "write",
    "NotebookEdit": "edit",
    "Bash": "run",
}


class StreamReader:
    """Follows one Claude Code process."""

    def __init__(
        self,
        note: Callable[[str, str], None],
        root: str,
        most: int = 2_000,
        on_final: Callable[[], None] = lambda: None,
    ) -> None:
        """Remember who wants the steps, and which folder the names are relative to.

        ``on_final`` is called when the final answer arrives. It must not wait.
        """
        self._note = note
        self._on_final = on_final
        self.heard = 0
        """How many of Voi's messages Claude Code has taken in. It repeats each one on
        its output as it does (``--replay-user-messages``)."""
        self._root = root
        self._left = most
        self._rest = bytearray()
        self._skipping = False
        self.final: bytes | None = None
        """The final answer's line, if there has been one."""

    def feed(self, data: bytes) -> None:
        """Take some output. Never raises."""
        while data:
            line, newline, data = data.partition(b"\n")
            if not self._skipping:
                self._rest += line
                if len(self._rest) > _MAX_LINE:
                    self._skipping = True
                    self._rest.clear()
            if not newline:
                return
            if not self._skipping:
                self._read(bytes(self._rest))
            self._skipping = False
            self._rest.clear()

    def finish(self) -> None:
        """The output is over. A last line may come without its line break."""
        self.feed(b"\n")

    def _read(self, line: bytes) -> None:
        """Take one line apart."""
        # Inside a text, quotes are escaped, so this exact spelling appears only where
        # Claude Code itself marks a repeated message; a file cannot fake it.
        if b'"isReplay":true' in line and len(line) <= _MOST_REPEAT:
            self._read_repeat(line)
            return
        # Most bytes are tool results, which hold file contents. Nobody here needs them.
        if b'"assistant"' not in line and b'"result"' not in line:
            return
        try:
            event: Any = json.loads(line)
        except (ValueError, RecursionError):
            return
        if not isinstance(event, dict):
            return
        if event.get("type") == "result":
            self.final = line
            # The output keeps flowing whatever the listener does.
            with contextlib.suppress(Exception):
                self._on_final()
        elif event.get("type") == "assistant":
            self._read_message(event.get("message"))

    def _read_repeat(self, line: bytes) -> None:
        """Count one of Voi's messages as taken in."""
        try:
            event: Any = json.loads(line)
        except (ValueError, RecursionError):
            return
        if (
            isinstance(event, dict)
            and event.get("type") == "user"
            and event.get("isReplay") is True
        ):
            self.heard += 1

    def _read_message(self, message: Any) -> None:
        """Pin each tool use. The words in between stay private."""
        content = message.get("content") if isinstance(message, dict) else None
        for part in content if isinstance(content, list) else ():
            if not isinstance(part, dict) or part.get("type") != "tool_use":
                continue
            kind = _KINDS.get(str(part.get("name")))
            if kind is None or self._left <= 0:
                continue
            self._left -= 1
            given = part.get("input")
            given = given if isinstance(given, dict) else {}
            place = given.get("file_path") or given.get("notebook_path")
            self._note(
                kind, steps.safe_place(place or given.get("path") or "", self._root)
            )
