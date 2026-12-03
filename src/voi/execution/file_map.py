"""The map of your files: finds things by name, like a colleague who knows the office.

It walks only the places you allowed and remembers names and dates, not contents. The
map stays in memory on this Mac. Nobody gets the whole map; a search returns a few
matches.

Every match comes with a *ticket*. Whoever wants to read a file or hand a folder to
Claude must show a ticket, and only this class prints them. An AI can dream up a path.
It cannot dream up a ticket.

Left out: protected names (keys, ``.env``, ``.git`` and friends), hidden things, links,
downloaded dependencies and the insides of app and photo bundles.

Requirements: R04, R07.1, R10.4, R13.1, R13.3.
"""

import difflib
import os
import re
import secrets
import stat
import threading
import time
from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Final, Literal

from voi.security import files

__all__ = ["Entry", "FileMap", "Match", "SearchResult"]

_SKIPPED: Final[frozenset[str]] = frozenset(
    {"node_modules", "__pycache__", "venv", "Library", "dist", "build", "target"}
)
_BUNDLES: Final[tuple[str, ...]] = (
    ".app",
    ".bundle",
    ".framework",
    ".photoslibrary",
    ".musiclibrary",
    ".tvlibrary",
    ".imovielibrary",
    ".fcpbundle",
    ".xcodeproj",
    ".xcworkspace",
)
_MAX_ENTRIES: Final[int] = 200_000
_MAX_DEPTH: Final[int] = 12
_SECONDS: Final[float] = 8.0
_FRESH: Final[float] = 60.0
_MAX_TICKETS: Final[int] = 500
_WORD: Final[re.Pattern[str]] = re.compile(r"[^\W_]+")
_FILLER: Final[frozenset[str]] = frozenset(
    {
        *("a", "an", "and", "in", "my", "of", "on", "the", "to"),
        *("folder", "file", "files", "project", "repo"),
    }
)

Kind = Literal["file", "folder", "any"]
"""What to look for."""


@dataclass(frozen=True)
class Entry:
    """One thing on the map. ``project`` marks a folder with a Git repository in it."""

    path: str
    is_folder: bool
    changed: float
    project: bool = False


@dataclass(frozen=True)
class Match:
    """A search result and its ticket."""

    ticket: str
    entry: Entry

    def describe(self, home: str) -> dict[str, str]:
        """Return what may be told to the voice model. Home is shortened to ``~``."""
        path = self.entry.path
        if path.startswith(f"{home}/"):
            path = f"~{path[len(home) :]}"
        kind = "folder" if self.entry.is_folder else "file"
        return {
            "ticket": self.ticket,
            "kind": "code project" if self.entry.project else kind,
            "path": path,
            "changed": datetime.fromtimestamp(self.entry.changed, UTC).isoformat(
                timespec="minutes"
            ),
        }


@dataclass(frozen=True)
class SearchResult:
    """The best matches, and whether the whole map could be searched."""

    matches: tuple[Match, ...]
    complete: bool


def _words(text: str) -> list[str]:
    """Split a name into lower-case words: ``ShopApp_v2`` becomes shop, app, v2."""
    parted = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text)
    return _WORD.findall(parted.casefold().replace("_", " "))


def _closeness(wanted: str, word: str) -> float:
    """Return how well one spoken word fits one word of a name, from 0 to 1.

    Speech recognition spells creatively, so near misses count too, but less.
    """
    if word == wanted:
        return 1.0
    if len(wanted) >= 3 and word.startswith(wanted):
        return 0.9
    if len(wanted) >= 4 and wanted in word:
        return 0.8
    if len(wanted) >= 4 and abs(len(word) - len(wanted)) <= 2:
        likeness = difflib.SequenceMatcher(None, wanted, word).ratio()
        return likeness * 0.8 if likeness >= 0.75 else 0.0
    return 0.0


class _Wanted:
    """One spoken word that remembers how well it fits each word it has met.

    Thousands of files share a few hundred words, so this saves nearly all the work.
    """

    def __init__(self, word: str) -> None:
        """Start without memories."""
        self._word = word
        self._known: dict[str, float] = {}

    def fits(self, words: Sequence[str]) -> float:
        """Return the best fit among some words."""
        best = 0.0
        for word in words:
            fit = self._known.get(word)
            if fit is None:
                fit = self._known[word] = _closeness(self._word, word)
            best = max(best, fit)
        return best


class FileMap:
    """Searches the allowed places. Its methods block, so call them from a thread."""

    def __init__(self, places: Sequence[str]) -> None:
        """Remember the places, as real paths without links."""
        self._places = tuple(places)
        self._lock = threading.Lock()
        self._entries: tuple[tuple[Entry, list[str], list[str]], ...] = ()
        self._complete = True
        self._made: float | None = None
        self._tickets: OrderedDict[str, Entry] = OrderedDict()

    @property
    def places(self) -> tuple[str, ...]:
        """The allowed places."""
        return self._places

    def find(self, query: str, kind: Kind = "any", limit: int = 6) -> SearchResult:
        """Return the best matches for a few spoken words, best first.

        Every word that matters must fit the name or the folders above it. Names count
        more than folders, code projects win close calls, and newer things win ties.
        """
        words = _words(query)
        words = [word for word in words if word not in _FILLER] or words
        wanted = [_Wanted(word) for word in words]
        with self._lock:
            self._refresh()
            scored: list[tuple[float, float, Entry]] = []
            for entry, name, above in self._entries if wanted else ():
                if kind != "any" and entry.is_folder != (kind == "folder"):
                    continue
                score = _score(wanted, entry, name, above)
                if score > 0:
                    scored.append((score, entry.changed, entry))
            scored.sort(key=lambda found: found[:2], reverse=True)
            matches = tuple(self._ticket(entry) for _, _, entry in scored[:limit])
            return SearchResult(matches, self._complete)

    def inside(self, ticket: str, limit: int = 40) -> SearchResult | None:
        """Return what is in a folder, newest first, or ``None`` for a bad ticket."""
        folder = self.redeem(ticket)
        if folder is None or not folder.is_folder:
            return None
        found: list[Entry] = []
        for name in files.list_directory(folder.path):
            entry = self._look(f"{folder.path}/{name}", name)
            if entry is not None:
                found.append(entry)
        found.sort(key=lambda entry: entry.changed, reverse=True)
        with self._lock:
            matches = tuple(self._ticket(entry) for entry in found[:limit])
        return SearchResult(matches, len(found) <= limit)

    def redeem(self, ticket: str) -> Entry | None:
        """Return what a ticket stands for, or ``None`` if Voi never printed it."""
        with self._lock:
            return self._tickets.get(ticket)

    def ticket_for(self, path: str) -> Match | None:
        """Return a ticket for a path that did not come from a search, if it is allowed.

        It must be a real path, without links, inside the places, and visible on the
        map: nothing hidden, protected or inside a bundle anywhere on the way.
        """
        if not path.startswith("/") or os.path.realpath(path) != path:
            return None
        where = Path(path)
        place = next((p for p in self._places if where.is_relative_to(p)), None)
        if place is None or place == path:
            return None
        parts = where.relative_to(place).parts
        if any(
            part.startswith(".") or part in _SKIPPED or part.endswith(_BUNDLES)
            for part in parts
        ):
            return None
        entry = self._look(path, where.name)
        if entry is None:
            return None
        with self._lock:
            return self._ticket(entry)

    def project_of(self, path: str) -> Match | None:
        """Return the closest code project that a file belongs to, if it is allowed."""
        for parent in Path(path).parents:
            if (parent / ".git").exists():
                return self.ticket_for(str(parent))
        return None

    # ------------------------------------------------------------------
    # Making the map (the lock is held)
    # ------------------------------------------------------------------

    def _refresh(self) -> None:
        """Walk the places again if the map is older than a minute."""
        now = time.monotonic()
        if self._made is not None and now - self._made < _FRESH:
            return
        found: dict[str, Entry] = {}
        self._complete = True
        deadline = now + _SECONDS
        for place in self._places:
            self._walk(place, found, deadline, 0)
        self._entries = tuple(self._split(entry) for entry in found.values())
        self._made = time.monotonic()

    def _walk(
        self, folder: str, found: dict[str, Entry], deadline: float, depth: int
    ) -> None:
        """Add one folder's contents, then go deeper. Too much to see is admitted."""
        try:
            with os.scandir(folder) as listing:
                names = [item.name for item in listing]
        except OSError:
            # Often macOS saying no, for example to Desktop. Not the whole story, then.
            self._complete = False
            return
        for name in names:
            if len(found) >= _MAX_ENTRIES or time.monotonic() > deadline:
                self._complete = False
                return
            path = f"{folder}/{name}"
            entry = self._look(path, name)
            if entry is None or path in found:
                continue
            found[path] = entry
            if entry.is_folder and not name.endswith(_BUNDLES):
                if depth < _MAX_DEPTH:
                    self._walk(path, found, deadline, depth + 1)
                else:
                    self._complete = False

    @staticmethod
    def _look(path: str, name: str) -> Entry | None:
        """Return one thing for the map, or ``None`` if it is left out."""
        if name.startswith(".") or name in _SKIPPED or files.is_protected(path):
            return None
        try:
            status = os.lstat(path)
        except OSError:
            return None
        if stat.S_ISDIR(status.st_mode):
            return Entry(path, True, status.st_mtime, os.path.exists(f"{path}/.git"))
        if stat.S_ISREG(status.st_mode):
            return Entry(path, False, status.st_mtime)
        return None

    def _split(self, entry: Entry) -> tuple[Entry, list[str], list[str]]:
        """Return an entry with the words of its name and of the folders above it."""
        path = Path(entry.path)
        place = next(p for p in self._places if path.is_relative_to(p))
        above = [Path(place).name, *path.relative_to(place).parts[:-1]]
        return entry, _words(path.name), _words(" ".join(above))

    def _ticket(self, entry: Entry) -> Match:
        """Print a ticket. The oldest ones expire when there are too many."""
        ticket = f"t-{secrets.token_hex(4)}"
        self._tickets[ticket] = entry
        while len(self._tickets) > _MAX_TICKETS:
            self._tickets.popitem(last=False)
        return Match(ticket, entry)


def _score(
    wanted: Sequence[_Wanted], entry: Entry, name: list[str], above: list[str]
) -> float:
    """Return how well an entry fits, or 0 if a word fits nowhere."""
    total = 0.0
    in_name = False
    for word in wanted:
        here = word.fits(name)
        best = max(here, word.fits(above) * 0.4)
        if best == 0:
            return 0.0
        in_name = in_name or here > 0
        total += best
    if not in_name:
        return 0.0  # Everything in "shop" would match "shop" otherwise.
    score = total / len(wanted)
    score += 0.2 * len(wanted) / max(len(name), len(wanted))
    return score + (0.15 if entry.project else 0.0)
