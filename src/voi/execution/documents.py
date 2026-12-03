"""Gets the text out of files that are not plain text.

- PDFs, Word, RTF and OpenDocument: the Voi app does it with Apple's own parts.
- Excel and PowerPoint: a small program of Voi's reads the XML inside.

Such files come from anywhere and can be built to break whatever opens them. So both run
in the locked room, on a copy of that one file, with no network and little time.

Requirements: R07.1, R13.2, R20.3.
"""

import asyncio
import os
import sys
from pathlib import Path
from typing import Final
from uuid import UUID, uuid4

from voi.agents import workspace
from voi.execution import office, toolbox
from voi.orchestration import executor
from voi.runtime import supervisor, wake
from voi.security import files
from voi.security import models as security_models

__all__ = ["DocumentError", "Reader", "can_read"]

_APP: Final[frozenset[str]] = frozenset(
    {
        *(".pdf", ".doc", ".docx", ".rtf", ".odt", ".wordml", ".webarchive"),
    }
)
_OFFICE: Final[frozenset[str]] = frozenset({".xlsx", ".xlsm", ".pptx"})
_SECONDS: Final[float] = 60.0
_MOST_BYTES: Final[int] = 100 * 1024 * 1024
"""Long reports and scanned books are big. The copy is a clone on the Mac's own disk,
so its size costs nothing there."""
_SERVICES: Final[tuple[str, ...]] = ("com.apple.coreservices.launchservicesd",)
"""The one service without which Apple's PDF reader gives up. Opening apps through it is
another permission, and that stays denied."""


class DocumentError(Exception):
    """The text cannot be had. The message is safe to show."""


def can_read(path: str) -> bool:
    """Return whether this kind of file is worth trying."""
    return Path(path).suffix.casefold() in _APP | _OFFICE


class Reader:
    """Reads documents, each in a room of its own."""

    def __init__(self, processes: supervisor.ProcessSupervisor) -> None:
        """Remember who starts and stops programs."""
        self._processes = processes

    async def text_of(
        self,
        path: str,
        context: security_models.ExecutionContext | None = None,
        cancellation: executor.CancellationToken | None = None,
    ) -> str:
        """Return a file's text. Ask the permission engine for the file first.

        Raises ``DocumentError`` or ``FileAccessError``. Outside a job there is no
        ``context``, and then the program is recorded under an ID of its own.
        """
        ending = Path(path).suffix.casefold()
        if ending not in _APP | _OFFICE:
            raise DocumentError("this kind of file cannot be read yet")
        async with workspace.empty_room() as room:
            work = f"{room}/work"
            copy = f"{work}/document{ending}"
            await asyncio.to_thread(files.copy_file, path, copy, limit=_MOST_BYTES)
            command, reads = await asyncio.to_thread(self._command, copy, ending)
            outcome = await toolbox.run(
                self._processes,
                command,
                work,
                f"{room}/home",
                context
                or security_models.ExecutionContext(
                    task_id=UUID(int=0), attempt_id=uuid4(), revision=1
                ),
                cancellation or executor.CancellationToken(),
                reads=reads,
                seconds=_SECONDS,
                services=_SERVICES if ending in _APP else (),
                installed=False,
            )
        if not outcome.verified:
            raise DocumentError("its reader could not be proved to have stopped")
        if outcome.exit_code != 0 or outcome.stopped:
            raise DocumentError("its text could not be read")
        text = outcome.stdout.decode("utf-8", "replace").strip()
        if not text:
            raise DocumentError("there is no text in it that Voi can read")
        if outcome.truncated:
            text += "\n\n[The document is longer. The rest was left out.]"
        return text

    @staticmethod
    def _command(copy: str, ending: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """Return the program for a kind of file, and what it must be able to read."""
        if ending in _OFFICE:
            python = os.path.realpath(sys.executable)
            home = os.path.realpath(sys.base_prefix)
            script = os.path.realpath(office.__file__)
            return (python, "-I", script, copy), (home, script)
        try:
            app = wake.find_app()
        except wake.WakeError:
            raise DocumentError("that needs the Voi app, which is not built") from None
        place = os.path.realpath(app)
        return (f"{place}/Contents/MacOS/Voi", "--document", copy), (place,)
