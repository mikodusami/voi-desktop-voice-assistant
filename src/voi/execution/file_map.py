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
import heapq
import os
import re
import secrets
import stat
import threading
import time
from collections import OrderedDict, deque
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Final, Literal

from voi.security import files

__all__ = ["Entry", "FileMap", "Match", "SearchResult"]

_SKIPPED: Final[frozenset[str]] = frozenset(
    {"node_modules", "__pycache__", "venv", "library", "dist", "build", "target"}
)
"""In lower case, like the endings below. On a Mac, ``library`` opens ``Library``."""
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
_HUMP: Final[re.Pattern[str]] = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_FILLER: Final[frozenset[str]] = frozenset(
    {
        *("a", "an", "and", "in", "my", "of", "on", "the", "to"),
        *("folder", "file", "files", "project", "repo"),
    }
)

Kind = Literal["file", "folder", "any"]
"""What to look for."""


@dataclass(frozen=True, slots=True)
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
    return _WORD.findall(_HUMP.sub(" ", text).casefold())


def _is_left_out(name: str) -> bool:
    """Return whether a name is hidden, downloaded stuff or a secret."""
    return (
        name.startswith(".")
        or files.plain_name(name) in _SKIPPED
        or files.is_protected(name)
    )


def _is_bundle(name: str) -> bool:
    """Return whether a folder is really one thing, such as an app."""
    return files.plain_name(name).endswith(_BUNDLES)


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


_Row = tuple[Entry, list[str], list[str]]
"""An entry, the words of its name and the words of the folders above it."""


@dataclass(frozen=True)
class _Walked:
    """A finished map. It is replaced as a whole and never changed."""

    rows: tuple[_Row, ...] = ()
    complete: bool = True
    made: float | None = None


class FileMap:
    """Searches the allowed places. Its methods block, so call them from a thread.

    ``redeem`` is the exception: it only looks up a ticket and never waits for a walk.
    """

    def __init__(self, places: Sequence[str]) -> None:
        """Remember the places, as real paths without links."""
        self._places = tuple(places)
        # Two locks, because a walk takes seconds and a ticket takes no time. Whoever
        # wants a ticket must never wait for a walk.
        self._walking = threading.Lock()
        self._lock = threading.Lock()
        self._walked = _Walked()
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
        walked = self._fresh()
        scored: list[tuple[float, float, Entry]] = []
        for entry, name, above in walked.rows if wanted else ():
            if kind != "any" and entry.is_folder != (kind == "folder"):
                continue
            score = _score(wanted, entry, name, above)
            if score > 0:
                scored.append((score, entry.changed, entry))
        best = heapq.nlargest(limit, scored, key=lambda found: found[:2])
        with self._lock:
            matches = tuple(self._ticket(entry) for _, _, entry in best)
        return SearchResult(matches, walked.complete)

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
        """Return what a ticket stands for, or ``None`` if Voi never printed it.

        The thing may have moved or changed since. Whoever opens it checks that.
        """
        with self._lock:
            return self._tickets.get(ticket)

    def ticket_for(self, path: str) -> Match | None:
        """Return a ticket for a path that did not come from a search, if it is allowed.

        It must be a real path, without links, inside the places, and visible on the
        map: nothing hidden, protected or inside a bundle anywhere on the way.
        """
        if not self.covers(path):
            return None
        entry = self._look(path, Path(path).name)
        if entry is None:
            return None
        with self._lock:
            return self._ticket(entry)

    def covers(self, path: str) -> bool:
        """Return whether a path is one that the map would show, if it exists."""
        if not path.startswith("/") or os.path.realpath(path) != path:
            return False
        where = Path(path)
        place = next((p for p in self._places if where.is_relative_to(p)), None)
        if place is None or place == path:
            return False
        parts = where.relative_to(place).parts
        return not files.is_protected(path) and not any(
            _is_left_out(part) or _is_bundle(part) for part in parts
        )

    def project_of(self, path: str) -> Match | None:
        """Return the closest code project that a file belongs to, if it is allowed."""
        for parent in Path(path).parents:
            if (parent / ".git").exists():
                return self.ticket_for(str(parent))
        return None

    # ------------------------------------------------------------------
    # Making the map
    # ------------------------------------------------------------------

    def _fresh(self) -> _Walked:
        """Return the map, walking the places again if it is older than a minute.

        Two searches at once share one walk: the second waits and takes the result.
        """
        with self._walking:
            now = time.monotonic()
            made = self._walked.made
            if made is None or now - made >= _FRESH:
                walk = _Walk(now + _SECONDS)
                roots = [
                    (place, _words(Path(place).name), 0)
                    for place in self._places
                    if not files.is_protected(place)
                ]
                walk.walk(roots)
                self._walked = _Walked(
                    tuple(walk.found.values()), walk.complete, time.monotonic()
                )
            return self._walked

    @staticmethod
    def _look(path: str, name: str) -> Entry | None:
        """Return one thing for the map, or ``None`` if it is left out."""
        if _is_left_out(name) or files.is_protected(path):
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

    def _ticket(self, entry: Entry) -> Match:
        """Print a ticket. The oldest ones expire when there are too many."""
        ticket = f"t-{secrets.token_hex(4)}"
        self._tickets[ticket] = entry
        while len(self._tickets) > _MAX_TICKETS:
            self._tickets.popitem(last=False)
        return Match(ticket, entry)


class _Walk:
    """One walk through the places. It belongs to one thread."""

    def __init__(self, deadline: float) -> None:
        """Start with nothing, and stop at the deadline whatever happens."""
        self._deadline = deadline
        self.found: dict[str, _Row] = {}
        self.complete = True

    def walk(self, roots: Sequence[tuple[str, list[str], int]]) -> None:
        """Walk level by level so one huge folder cannot starve its neighbours."""
        self._waiting: deque[tuple[str, list[str], int]] = deque(roots)
        while self._waiting:
            if len(self.found) >= _MAX_ENTRIES or time.monotonic() > self._deadline:
                self.complete = False
                return
            folder, above, depth = self._waiting.popleft()
            self.enter(folder, above, depth)

    def enter(self, folder: str, above: list[str], depth: int) -> None:
        """Add one folder's contents and queue its subfolders."""
        try:
            with os.scandir(folder) as listing:
                items = list(listing)
        except OSError:
            # Often macOS saying no, for example to Desktop. Not the whole story, then.
            self.complete = False
            return
        for item in items:
            if len(self.found) >= _MAX_ENTRIES or time.monotonic() > self._deadline:
                self.complete = False
                return
            self._add(item, above, depth)

    def _add(self, item: os.DirEntry[str], above: list[str], depth: int) -> None:
        """Add one thing, unless it is left out or already there."""
        name, path = item.name, item.path
        if _is_left_out(name) or path in self.found or files.is_protected(path):
            return
        try:
            is_folder = item.is_dir(follow_symlinks=False)
            if not is_folder and not item.is_file(follow_symlinks=False):
                return
            changed = item.stat(follow_symlinks=False).st_mtime
        except OSError:
            return
        words = _words(name)
        if not is_folder:
            self.found[path] = Entry(path, False, changed), words, above
            return
        project = os.path.exists(f"{path}/.git")
        self.found[path] = Entry(path, True, changed, project), words, above
        if _is_bundle(name):
            return
        if depth < _MAX_DEPTH:
            self._waiting.append((path, [*above, *words], depth + 1))
        else:
            self.complete = False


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
