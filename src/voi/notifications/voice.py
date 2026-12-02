"""The Mac's own voice. Free, offline and slightly robotic.

It is used only while no conversation is open, so Gemini and the Mac never talk over
each other.

Requirements: R15; LLD section 11.
"""

import asyncio
import contextlib
from typing import Final, Protocol

__all__ = ["LocalVoice", "SpeechFailedError", "Voice"]

_SAY: Final[str] = "/usr/bin/say"
_SECONDS: Final[float] = 60.0


class SpeechFailedError(Exception):
    """The Mac could not say it."""


class Voice(Protocol):
    """Anything that can say a sentence out loud."""

    async def speak(self, text: str) -> None:
        """Say it. Returns when it has been said, and goes quiet at once if cancelled.

        Raises ``SpeechFailedError`` if it could not be said.
        """
        ...


class LocalVoice:
    """Speaks through macOS's ``say`` command."""

    def __init__(self, program: str = _SAY) -> None:
        """Choose the program. Tests pick something less chatty."""
        self._program = program

    async def speak(self, text: str) -> None:
        """Say it (see ``Voice``).

        Square brackets are removed, because ``say`` obeys commands written in them, and
        a task title is no place for commands. The text goes through a pipe, where other
        users of this Mac cannot read it.
        """
        plain = text.replace("[", " ").replace("]", " ")
        try:
            process = await asyncio.create_subprocess_exec(
                self._program,
                "-f",
                "-",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
                env={"PATH": "/usr/bin:/bin"},
            )
        except OSError:
            raise SpeechFailedError("the Mac's voice cannot be started") from None
        try:
            async with asyncio.timeout(_SECONDS):
                await process.communicate(plain.encode("utf-8", "replace"))
        except TimeoutError:
            raise SpeechFailedError("the Mac's voice took too long") from None
        finally:
            if process.returncode is None:
                with contextlib.suppress(ProcessLookupError):
                    process.kill()
                await process.wait()
        if process.returncode != 0:
            raise SpeechFailedError("the Mac's voice failed")
