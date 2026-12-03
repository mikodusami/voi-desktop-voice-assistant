"""Voi's diary: warnings and errors in a private file, a new one each day.

Voi's modules only log types of errors and fixed words, never what you said, file
names, keys or prompts. Other people's libraries promise nothing like that, so only
their errors get in, and only by name.

Requirements: R13.4, R14.3.
"""

import logging
import logging.handlers
import os
from pathlib import Path
from typing import Final

from voi import config

__all__ = ["folder", "last_lines", "start"]

_LONGEST: Final[int] = 2_000


def folder(home: Path) -> Path:
    """Return where the diary is kept."""
    return home / "Library" / "Application Support" / "Voi" / "logs"


class _Private(logging.handlers.TimedRotatingFileHandler):
    """Opens its files for this user only."""

    def _open(self) -> "os.PathLike[str]":  # type: ignore[override]
        """Create the file with the right permissions from the first moment."""
        descriptor = os.open(
            self.baseFilename,
            os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW,
            0o600,
        )
        return os.fdopen(descriptor, "a", encoding="utf-8")  # type: ignore[return-value]


class _Plain(logging.Formatter):
    """One short, printable line for each entry."""

    def format(self, record: logging.LogRecord) -> str:
        """Write the line. A stranger's message is replaced by its sender's name."""
        when = self.formatTime(record, "%Y-%m-%d %H:%M:%S")
        ours = record.name.split(".")[0] == "voi"
        text = record.getMessage() if ours else "a library reported a problem"
        plain = "".join(c for c in text if c.isprintable())[:_LONGEST]
        return f"{when} {record.levelname} {record.name}: {plain}"


def start(home: Path, settings: config.LoggingSettings) -> None:
    """Begin writing. Old files are deleted after the configured number of days."""
    place = folder(home)
    place.mkdir(mode=0o700, parents=True, exist_ok=True)
    diary = _Private(
        place / "voi.log", when="midnight", backupCount=settings.retention_days
    )
    diary.setFormatter(_Plain())
    root = logging.getLogger()
    for old in [one for one in root.handlers if isinstance(one, _Private)]:
        root.removeHandler(old)
        old.close()
    root.addHandler(diary)
    root.setLevel(logging.ERROR)
    logging.getLogger("voi").setLevel(settings.level)


def last_lines(home: Path, count: int) -> tuple[str, ...]:
    """Return the newest entries, oldest first. No diary yet, or a count of 0 or
    less, means none."""
    if count <= 0:
        return ()
    try:
        text = (folder(home) / "voi.log").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ()
    return tuple(text.splitlines()[-count:])
