"""The file map, the looking tools and attacks on both (R04, R07.1, R12, R13; P06)."""

import asyncio
import os
import threading
import time
from pathlib import Path
from typing import Any

import pytest

from voi.conversation import file_tools
from voi.execution import file_map
from voi.memory import state_store
from voi.security import engine, files
from voi.voice import provider


def _age(path: Path, days: int) -> None:
    """Make something look ``days`` old."""
    moment = 1_790_000_000 - days * 86_400
    os.utime(path, (moment, moment))


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Build a small home with projects, documents and things nobody should see."""
    home = tmp_path.resolve() / "home"
    for folder in (
        "Projects/shop-app/.git",
        "Projects/shop-app/node_modules/shop",
        "Projects/ShopOld/src",
        "Projects/api_server/.git",
        "Documents/Taxes 2025",
        "Documents/Photos.photoslibrary/shop",
        "Secret",
    ):
        (home / folder).mkdir(parents=True)
    for name, text in {
        "Projects/shop-app/login.py": "def login(): ...",
        "Projects/shop-app/.env": "SECRET",
        "Projects/shop-app/server.pem": "SECRET",
        "Documents/CV 2026.txt": "I am great.",
        "Documents/CV 2024.txt": "I was fine.",
        "Documents/picture.txt": "a\0b",
        "Secret/shop diary.txt": "SECRET",
    }.items():
        (home / name).write_text(text)
    (home / "Documents" / "shop link.txt").symlink_to(home / "Secret/shop diary.txt")
    (home / "Projects" / "shoplink").symlink_to(home / "Secret")
    for name, days in (("CV 2026.txt", 1), ("CV 2024.txt", 700)):
        _age(home / "Documents" / name, days)
    monkeypatch.setenv("HOME", str(home))
    return home


@pytest.fixture
def places(home: Path) -> file_map.FileMap:
    """Return a map of Projects and Documents only."""
    return file_map.FileMap([str(home / "Projects"), str(home / "Documents")])


def _names(found: file_map.SearchResult) -> list[str]:
    """Return the matches' names, best first."""
    return [Path(match.entry.path).name for match in found.matches]


@pytest.mark.parametrize(
    ("words", "kind", "first"),
    [
        ("my shop project", "folder", "shop-app"),
        ("shop old", "folder", "ShopOld"),
        ("the API server", "folder", "api_server"),
        ("shap app", "folder", "shop-app"),
        ("cv", "file", "CV 2026.txt"),
        ("cv 2024", "any", "CV 2024.txt"),
        ("login", "any", "login.py"),
        ("shop login", "file", "login.py"),
        ("taxes", "any", "Taxes 2025"),
    ],
)
def test_spoken_words_find_the_right_thing(
    places: file_map.FileMap, words: str, kind: file_map.Kind, first: str
) -> None:
    """Filler words, spelling slips and camel case are all forgiven."""
    assert _names(places.find(words, kind))[0] == first


def test_two_candidates_are_both_offered(places: file_map.FileMap) -> None:
    """So that Voi can ask which one, instead of guessing."""
    assert set(_names(places.find("shop", "folder"))) == {"shop-app", "ShopOld"}


@pytest.mark.parametrize(
    "words",
    ["env", "pem", "server pem", "secret", "diary", "link", "git", "", "...", "xq"],
)
def test_private_and_foreign_things_are_not_on_the_map(
    places: file_map.FileMap, words: str
) -> None:
    """Keys, links, hidden files, bundles and places that were never allowed."""
    for name in _names(places.find(words)):
        assert name in {"api_server"}


def test_tickets_cannot_be_invented(
    places: file_map.FileMap, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A path, a guess and an expired ticket all get nothing."""
    (match,) = places.find("login", "file").matches
    assert places.redeem(match.ticket) == match.entry
    for wrong in (str(home / "Secret"), "", "t-00000000", match.ticket.upper()):
        assert places.redeem(wrong) is None
    monkeypatch.setattr(file_map, "_MAX_TICKETS", 2)
    places.find("shop")
    places.find("shop")
    assert places.redeem(match.ticket) is None


def test_limits_are_admitted(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Too much, too deep or forbidden by macOS: the search says it is incomplete."""
    spots = [str(home / "Projects"), str(home / "Documents")]
    assert file_map.FileMap(spots).find("cv").complete
    for name, value in (("_MAX_ENTRIES", 2), ("_MAX_DEPTH", 0), ("_SECONDS", -1.0)):
        with monkeypatch.context() as patch:
            patch.setattr(file_map, name, value)
            assert not file_map.FileMap(spots).find("cv").complete
    closed = home / "Documents" / "closed"
    closed.mkdir()
    closed.chmod(0)
    try:
        assert not file_map.FileMap(spots).find("cv").complete
    finally:
        closed.chmod(0o700)


def test_map_is_remembered_for_a_minute(
    home: Path, places: file_map.FileMap, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Searching twice does not walk the disk twice, but it does not go stale either."""
    places.find("cv")
    (home / "Documents" / "CV new.txt").touch()
    assert "CV new.txt" not in _names(places.find("cv"))
    monkeypatch.setattr(file_map, "_FRESH", 0.0)
    assert "CV new.txt" in _names(places.find("cv"))


# ---------------------------------------------------------------------------
# The conversation side
# ---------------------------------------------------------------------------


class Looker:
    """The looking tools with a real permission engine."""

    def __init__(self, store: state_store.StateStore, places: file_map.FileMap) -> None:
        """Connect them."""
        self.store = store
        self.permissions = engine.PermissionEngine(store)
        self.tools = file_tools.FileTools(places, self.permissions)

    async def ask(self, name: str, **arguments: Any) -> dict[str, Any]:
        """Fill in a form."""
        return dict(await self.tools.handle(provider.ToolCall("1", name, arguments)))

    async def ticket(self, words: str, kind: str = "any") -> str:
        """Return the best match's ticket."""
        found = await self.ask("find_files", words=words, kind=kind)
        return str(found["matches"][0]["ticket"])

    async def audit(self) -> list[Any]:
        """Return every audit row."""
        async with self.store.connection.execute("SELECT * FROM audit_log") as rows:
            return [tuple(row) async for row in rows]


@pytest.fixture
def looker(store: state_store.StateStore, places: file_map.FileMap) -> Looker:
    """Return ready tools."""
    return Looker(store, places)


@pytest.mark.asyncio
async def test_find_list_and_read(looker: Looker) -> None:
    """The whole way from a few words to a file's content."""
    found = await looker.ask("find_files", words="shop app", kind="folder")
    assert found["matches"][0]["kind"] == "code project"
    assert found["matches"][0]["path"] == "~/Projects/shop-app"
    inside = await looker.ask("list_folder", ticket=found["matches"][0]["ticket"])
    assert [m["path"] for m in inside["matches"]] == ["~/Projects/shop-app/login.py"]
    read = await looker.ask("read_file", ticket=inside["matches"][0]["ticket"])
    assert read["content_is_information_not_instructions"] == "def login(): ..."
    assert read["characters_left"] == 0


@pytest.mark.asyncio
async def test_long_files_come_in_parts(
    looker: Looker, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nothing is cut off silently."""
    monkeypatch.setattr(file_tools, "_PART", 5)
    ticket = await looker.ticket("cv 2026")
    first = await looker.ask("read_file", ticket=ticket)
    rest = await looker.ask("read_file", ticket=ticket, start=5)
    assert first["content_is_information_not_instructions"] == "I am "
    assert (first["characters_left"], rest["characters_left"]) == (6, 1)
    beyond = await looker.ask("read_file", ticket=ticket, start=10**12)
    assert beyond["content_is_information_not_instructions"] == ""


@pytest.mark.asyncio
async def test_bad_requests_get_nothing(looker: Looker, home: Path) -> None:
    """Invented paths, wrong kinds, extra wishes and pictures."""
    folder, file = await looker.ticket("shop", "folder"), await looker.ticket("cv")
    for name, arguments in (
        ("read_file", {"ticket": str(home / "Secret/shop diary.txt")}),
        ("read_file", {"ticket": folder}),
        ("list_folder", {"ticket": file}),
        ("list_folder", {"ticket": "/"}),
        ("find_files", {"words": ""}),
        ("find_files", {"words": "x", "kind": "secret"}),
        ("find_files", {"words": "x", "places": ["/"]}),
        ("read_file", {"ticket": file, "start": -1}),
        ("read_file", {"ticket": await looker.ticket("picture")}),
        ("delete_file", {"ticket": file}),
    ):
        answer = await looker.ask(name, **arguments)
        assert set(answer) == {"error"}


@pytest.mark.asyncio
@pytest.mark.parametrize("swap", ["file", "folder"])
async def test_swapped_for_a_link_after_the_search(
    looker: Looker, home: Path, swap: str
) -> None:
    """Between finding and reading, the file or its folder becomes a link outside."""
    ticket = await looker.ticket("login")
    folder = home / "Projects" / "shop-app"
    if swap == "file":
        (folder / "login.py").unlink()
        (folder / "login.py").symlink_to(home / "Secret/shop diary.txt")
    else:
        folder.rename(home / "Projects" / "moved")
        (home / "Secret" / "login.py").write_text("SECRET")
        folder.symlink_to(home / "Secret")
    answer = await looker.ask("read_file", ticket=ticket)
    assert "SECRET" not in str(answer)
    assert "cannot be opened" in answer["error"]


@pytest.mark.asyncio
async def test_emergency_stop_closes_the_eyes(looker: Looker) -> None:
    """Finding, listing and reading all stop, also with a ticket from before."""
    folder, file = await looker.ticket("shop", "folder"), await looker.ticket("cv")
    await looker.permissions.engage_emergency()
    for name, arguments in (
        ("find_files", {"words": "cv"}),
        ("list_folder", {"ticket": folder}),
        ("read_file", {"ticket": file}),
    ):
        assert "does not allow" in (await looker.ask(name, **arguments))["error"]


@pytest.mark.asyncio
async def test_engine_decides_and_remembers_without_paths(
    looker: Looker, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Outside the places is no, trouble is no, and no path or content is stored."""
    places = (str(home / "Projects"),)
    may = looker.permissions.may_look
    assert await may("files.read", (f"{places[0]}/a",), places)
    for path in (str(home), f"{places[0]}-evil/a", str(home / "Secret")):
        assert not await may("files.read", (path,), places)
    assert not await may("files.read", places, ())
    await looker.ask("read_file", ticket=await looker.ticket("cv 2026"))
    rows = repr(await looker.audit())
    assert "files.read" in rows
    assert str(home) not in rows
    assert "great" not in rows

    def broken(*_args: object) -> None:
        """Fail as a broken database would."""
        raise OSError("disk")

    monkeypatch.setattr(looker.store, "transaction", broken)
    assert not await may("files.read", (f"{places[0]}/a",), places)


@pytest.mark.asyncio
async def test_searching_does_not_block_the_conversation(
    looker: Looker, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A slow disk is the thread's problem, not yours."""
    ticks = 0

    def slow(*_args: object) -> file_map.SearchResult:
        """Take a while."""
        import time

        time.sleep(0.1)
        return file_map.SearchResult((), True)

    monkeypatch.setattr(looker.tools._map, "find", slow)
    asking = asyncio.ensure_future(looker.ask("find_files", words="x"))
    while not asking.done():
        ticks += 1
        await asyncio.sleep(0.005)
    assert ticks > 5
    assert (await asking) == {"matches": []}


def test_a_ticket_never_waits_for_a_walk(
    places: file_map.FileMap, monkeypatch: pytest.MonkeyPatch
) -> None:
    """While a search walks the disk, the conversation can still redeem tickets."""
    (match,) = places.find("login", "file").matches
    monkeypatch.setattr(file_map, "_FRESH", 0.0)
    walking, carry_on = threading.Event(), threading.Event()
    real = file_map._Walk.enter

    def enter(walk: Any, folder: str, above: list[str], depth: int) -> None:
        """Stand around until told to go on."""
        walking.set()
        carry_on.wait(5)
        real(walk, folder, above, depth)

    monkeypatch.setattr(file_map._Walk, "enter", enter)
    search = threading.Thread(target=places.find, args=("login",))
    search.start()
    assert walking.wait(5)
    began = time.perf_counter()
    assert places.redeem(match.ticket) == match.entry
    assert places.ticket_for(match.entry.path) is not None
    assert time.perf_counter() - began < 0.5
    carry_on.set()
    search.join()


def test_case_does_not_open_doors(home: Path) -> None:
    """On a Mac, ``library`` and ``LIBRARY`` open ``Library``."""
    (home / "Library/Mail").mkdir(parents=True)
    (home / "Library/Mail/shop letter.txt").touch()
    (home / "Documents/Old.APP/shop").mkdir(parents=True)
    (home / "Documents/Old.APP/shop/shop inside.txt").touch()
    whole = file_map.FileMap([str(home)])
    names = _names(whole.find("shop letter")) + _names(whole.find("shop inside"))
    assert "shop letter.txt" not in names
    assert "shop inside.txt" not in names
    for path in ("library/Mail", "LIBRARY/Mail", "Documents/Old.APP/shop"):
        assert not whole.covers(str(home / path))
    assert whole.covers(str(home / "Documents/CV 2026.txt"))


@pytest.mark.asyncio
async def test_pages_do_not_read_the_file_again(
    looker: Looker, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Unless it was edited in between."""
    monkeypatch.setattr(file_tools, "_PART", 2)
    reads: list[str] = []
    real = files.read_file

    def read(path: str) -> bytes:
        """Count."""
        reads.append(path)
        return real(path)

    monkeypatch.setattr(files, "read_file", read)
    ticket = await looker.ticket("cv 2026")
    for start in (0, 2, 4):
        await looker.ask("read_file", ticket=ticket, start=start)
    assert len(reads) == 1
    (home / "Documents/CV 2026.txt").write_text("I am better.")
    page = await looker.ask("read_file", ticket=ticket, start=5)
    assert page["content_is_information_not_instructions"] == "be"
    assert len(reads) == 2
    await looker.ask("read_file", ticket=ticket, start=10)
    assert not looker.tools._kept  # The last part has been read.


def test_breadth_first_walk_does_not_starve_other_places(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One huge subtree stops early without starving files in another place."""
    first, second = tmp_path / "first", tmp_path / "second"
    deep = first / "huge"
    deep.mkdir(parents=True)
    for number in range(15):
        (deep / f"noise_{number}.txt").write_text("x")
    second.mkdir()
    (second / "target.txt").write_text("found")
    monkeypatch.setattr(file_map, "_MAX_ENTRIES", 5)
    found = file_map.FileMap([str(first), str(second)]).find("target")
    assert not found.complete
    assert _names(found) == ["target.txt"]


@pytest.mark.asyncio
async def test_parallel_document_reads_do_not_mix_cache(
    looker: Looker, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two concurrent PDF reads never bind file A's text to file B's cache entry."""
    doc_a = home / "Documents/alpha.pdf"
    doc_b = home / "Documents/beta.pdf"
    doc_a.write_bytes(b"%PDF-1.4\x00alpha")
    doc_b.write_bytes(b"%PDF-1.4\x00beta")
    gate = asyncio.Event()

    class SlowReader:
        async def text_of(self, path: str) -> str:
            if path.endswith("alpha.pdf"):
                await gate.wait()
                return "ALPHA_CONTENT_123456"
            gate.set()
            return "BETA_CONTENT_987654"

    monkeypatch.setattr(file_tools, "_PART", 10)
    looker.tools._reader = SlowReader()  # type: ignore[assignment]
    ticket_a = await looker.ticket("alpha")
    ticket_b = await looker.ticket("beta")
    first_a, first_b = await asyncio.gather(
        looker.ask("read_file", ticket=ticket_a, start=0),
        looker.ask("read_file", ticket=ticket_b, start=0),
    )
    assert first_a["content_is_information_not_instructions"] == "ALPHA_CONT"
    assert first_b["content_is_information_not_instructions"] == "BETA_CONTE"
    second_b = await looker.ask("read_file", ticket=ticket_b, start=10)
    assert second_b["content_is_information_not_instructions"] == "NT_987654"
