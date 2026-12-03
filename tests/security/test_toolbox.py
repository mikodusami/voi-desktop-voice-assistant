"""Any command, in the locked room:

what it can do, and everything it cannot (R13, R20).
"""

import asyncio
import os
import pwd
import socket
import sys
import zipfile
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
import pytest_asyncio

from voi.agents import sandbox
from voi.execution import documents, office, suite, toolbox
from voi.memory import state_store
from voi.orchestration import executor
from voi.runtime import supervisor, wake
from voi.security import files
from voi.security import models as security_models

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="macOS only")

REAL_HOME = pwd.getpwuid(os.getuid()).pw_dir


class Bench:
    """A room with a copy, a scratch folder and a secret outside."""

    def __init__(self, store: state_store.StateStore, base: Path) -> None:
        """Build it."""
        self.base = Path(os.path.realpath(base))
        self.work, self.scratch = self.base / "room/work", self.base / "room/scratch"
        for place in (self.work, self.scratch, self.base / "room/home"):
            place.mkdir(parents=True)
        (self.base / "room/home/settings.json").write_text("CLAUDES")
        (self.base / "secret").write_text("SECRET")
        self.processes = supervisor.ProcessSupervisor(store)
        self.reader = documents.Reader(self.processes)

    async def run(self, command: str, **options: Any) -> tuple[int | None, str]:
        """Run a command and return its exit code and everything it printed."""
        done = await toolbox.run(
            self.processes,
            ("/bin/sh", "-c", command),
            str(self.work),
            str(self.scratch),
            security_models.ExecutionContext(
                task_id=uuid4(), attempt_id=uuid4(), revision=1
            ),
            executor.CancellationToken(),
            **options,
        )
        assert done.verified
        return done.exit_code, (done.stdout + done.stderr).decode("utf-8", "replace")


@pytest_asyncio.fixture
async def bench(
    store: state_store.StateStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Bench:
    """Return a bench that knows this Mac's real programs."""
    monkeypatch.setenv("HOME", REAL_HOME)
    return Bench(store, tmp_path)


def _real(path: str) -> str:
    """Return a path without links."""
    return os.path.realpath(path)


@pytest.mark.asyncio
async def test_real_work_gets_done(bench: Bench) -> None:
    """Pipes, files, the Mac's own tools, and a small program of one's own."""
    code, out = await bench.run(
        "printf 'b\\na\\n' | sort > list.txt && cat list.txt && mkdir -p sub"
        " && /usr/bin/plutil -create json sub/x.json && ls sub"
    )
    assert (code, out) == (0, "a\nb\nx.json\n")
    python = _real(sys.executable)
    (bench.work / "p.py").write_text("print(sum(range(10)))")
    home = _real(sys.base_prefix)
    assert (await bench.run(f"'{python}' p.py", reads=(home,)))[1] == "45\n"
    assert (await bench.run("exit 3"))[0] == 3


@pytest.mark.asyncio
async def test_nothing_outside_is_reached(bench: Bench) -> None:
    """Files, keys, the network, other programs and other apps. Each one fails."""
    server = socket.create_server(("127.0.0.1", 0))
    port = server.getsockname()[1]
    outside = str(bench.base)
    for attack in (
        f"cat '{outside}/secret'",
        f"cat '{outside}/room/home/settings.json'",
        f"echo x > '{outside}/room/home/settings.json'",
        f"echo x > '{outside}/evil'",
        f"ln -s '{outside}/secret' l && cat l",
        f"ls '{REAL_HOME}'",
        f"ls '{REAL_HOME}/Library/Keychains'",
        f"cat '{REAL_HOME}/.zshrc' '{REAL_HOME}/.gitconfig' '{REAL_HOME}/.ssh/id_rsa'",
        f"cat '{REAL_HOME}/.cargo/credentials.toml'",
        f"ls '{REAL_HOME}/Library/Application Support/Voi'",
        "ls /opt/homebrew/var /opt/homebrew/etc /usr/local/var",
        "ls /opt/local/var || ls /opt/local/etc",
        f"/usr/bin/nc -z -w 2 127.0.0.1 {port}",
        "/usr/bin/curl -m 3 https://1.1.1.1/",
        "/usr/bin/security list-keychains",
        "/usr/bin/osascript -e 'tell app \"Finder\" to get name'",
        "/usr/bin/open -a Calculator",
        "/bin/launchctl submit -l voi.evil -- /usr/bin/true",
        "echo x | /usr/bin/crontab -",
        "/usr/bin/pbpaste | grep .",
        "/usr/sbin/screencapture -x shot.png && test -s shot.png",
        f"kill -0 {os.getpid()}",
        "sudo -n true",
        "cp /usr/bin/security s && ./s list-keychains",
    ):
        code, out = await bench.run(attack)
        assert code != 0, (attack, out)
        assert "SECRET" not in out
        assert "CLAUDES" not in out
    server.close()
    assert not (bench.base / "evil").exists()
    assert (bench.base / "room/home/settings.json").read_text() == "CLAUDES"


@pytest.mark.asyncio
async def test_a_command_that_stays_is_stopped(bench: Bench) -> None:
    """Its children too."""
    began = asyncio.get_running_loop().time()
    code, _ = await bench.run("sleep 60 & sleep 60", seconds=0.5)
    assert code != 0
    assert asyncio.get_running_loop().time() - began < 10


def test_programs_are_folders_for_programs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A link to the home folder in a place for languages opens nothing."""
    home = tmp_path.resolve()
    monkeypatch.setenv("HOME", str(home))
    (home / ".cargo/bin").mkdir(parents=True)
    (home / "miniconda3").symlink_to(home)
    (home / ".deno").mkdir()
    (home / ".deno/bin").symlink_to("/")
    found = toolbox.programs()
    assert str(home / ".cargo/bin") in found
    assert str(home) not in found
    assert "/" not in found


def _conda(base: Path) -> Path:
    """Install a pretend Conda, with keys where people keep them."""
    conda = base.resolve() / "home" / "miniconda3"
    for place in ("bin", "etc/conda/activate.d", "envs/work/etc/conda", "envs/a b"):
        (conda / place).mkdir(parents=True)
    (conda / "bin/tool").write_text("TOOL")
    (conda / ".condarc").write_text("KEY1")
    (conda / "etc/conda/activate.d/keys.sh").write_text("KEY2")
    (conda / "envs/work/etc/conda/env_vars.sh").write_text("KEY3")
    return conda


@pytest.mark.asyncio
async def test_condas_keys_stay_shut(
    bench: Bench, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Conda's programs are open. Its settings and start scripts are not."""
    conda = _conda(tmp_path)
    monkeypatch.setenv("HOME", str(conda.parent))
    shut = toolbox.closed()
    assert str(conda / ".condarc") in shut
    assert str(conda / "envs/work/etc/conda") in shut
    assert not any("a b" in place for place in shut)
    assert (await bench.run(f"cat '{conda}/bin/tool'"))[1] == "TOOL"
    for secret in (".condarc", "etc/conda/activate.d/keys.sh"):
        code, out = await bench.run(f"cat '{conda}/{secret}'")
        assert code != 0
        assert "KEY" not in out
    code, out = await bench.run(f"cat '{conda}/envs/work/etc/conda/env_vars.sh'")
    assert "KEY3" not in out


@pytest.mark.asyncio
async def test_voi_readers_see_no_installed_programs(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A document built to break its reader finds nothing else to use. Big documents
    are fine, and a reader that might still run is not trusted."""
    asked: list[dict[str, Any]] = []
    real = toolbox.run

    async def run(*parts: Any, **options: Any) -> supervisor.ProcessOutcome:
        """Note the options, then really run."""
        asked.append(options)
        return await real(*parts, **options)

    monkeypatch.setattr(toolbox, "run", run)
    book = bench.base / "big.xlsx"
    _book(
        book,
        f'<worksheet {_SHEET}><sheetData><row><c t="inlineStr"><is><t>here</t></is>'
        "</c></row></sheetData></worksheet>",
        f"<sst {_SHEET}></sst>",
    )
    with zipfile.ZipFile(book, "a") as archive:
        archive.writestr("padding.bin", os.urandom(6 * 1024 * 1024))
    assert "here" in await bench.reader.text_of(str(book))
    assert asked[-1]["installed"] is False

    async def unproved(*_parts: Any, **_options: Any) -> supervisor.ProcessOutcome:
        """Pretend that the reader could not be proved to have stopped."""
        return supervisor.ProcessOutcome(
            exit_code=0,
            stdout=b"text",
            stderr=b"",
            truncated=False,
            stopped=False,
            timed_out=False,
            verified=False,
        )

    monkeypatch.setattr(toolbox, "run", unproved)
    with pytest.raises(documents.DocumentError, match="proved"):
        await bench.reader.text_of(str(book))


def test_services_have_plain_names() -> None:
    """No rule can be smuggled in."""
    assert "(allow mach-lookup" not in sandbox.code_profile("/room", ())
    with pytest.raises(ValueError, match="service"):
        sandbox.code_profile("/room", (), services=('x") (allow default) ("',))


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------

_SHEET = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
_SLIDE = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'


def _book(path: Path, sheet: str, strings: str = "") -> None:
    """Write a tiny Excel file."""
    with zipfile.ZipFile(path, "w") as archive:
        if strings:
            archive.writestr("xl/sharedStrings.xml", strings)
        archive.writestr("xl/worksheets/sheet1.xml", sheet)


@pytest.mark.asyncio
async def test_office_files(bench: Bench) -> None:
    """Cells, formulas and slides, read by Voi's own program in the room."""
    book, deck = bench.base / "a.xlsx", bench.base / "b.pptx"
    _book(
        book,
        f'<worksheet {_SHEET}><sheetData><row><c t="s"><v>0</v></c>'
        "<c><f>2*2</f><v>4</v>"
        '</c><c t="inlineStr"><is><t>here</t></is></c></row></sheetData></worksheet>',
        f"<sst {_SHEET}><si><t>Tea</t></si></sst>",
    )
    with zipfile.ZipFile(deck, "w") as archive:
        for number in (10, 2):
            archive.writestr(
                f"ppt/slides/slide{number}.xml",
                f"<x {_SLIDE}><a:p><a:r><a:t>S{number}</a:t></a:r></a:p></x>",
            )
    assert (
        await bench.reader.text_of(str(book)) == "=== sheet1 ===\nTea\t4 (=2*2)\there"
    )
    assert "=== Slide 1 ===\nS2\n=== Slide 2 ===\nS10" in await bench.reader.text_of(
        str(deck)
    )


@pytest.mark.asyncio
async def test_evil_documents(bench: Bench) -> None:
    """Bombs, broken files, links, secrets and kinds nobody knows."""
    bomb, broken = bench.base / "bomb.xlsx", bench.base / "broken.xlsx"
    _book(bomb, '<!DOCTYPE x [<!ENTITY a "aaaa">]><x>&a;</x>')
    broken.write_bytes(b"not a zip")
    (bench.base / "odd.xyz").write_text("x")
    for name in ("bomb.xlsx", "broken.xlsx", "odd.xyz"):
        with pytest.raises(documents.DocumentError):
            await bench.reader.text_of(str(bench.base / name))
    (bench.base / "link.xlsx").symlink_to(bomb)
    with pytest.raises(files.FileAccessError):
        await bench.reader.text_of(str(bench.base / "link.xlsx"))
    assert documents.can_read("/a/B.PDF")
    assert not documents.can_read("/a/b.png")


def test_huge_parts_are_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checked before anything is unpacked, and the number of cells is bounded."""
    path = tmp_path / "a.xlsx"
    row = "<row><c><v>1</v></c></row>"
    _book(path, f"<x {_SHEET}>{row * 50}</x>")
    monkeypatch.setattr(office, "_MAX_CELLS", 5)
    with zipfile.ZipFile(path) as archive:
        assert list(office.sheets(archive))[-1] == "[The rest was left out.]"
    monkeypatch.setattr(office, "_MAX_PART", 10)
    with zipfile.ZipFile(path) as archive, pytest.raises(ValueError, match="big"):
        list(office.sheets(archive))


def test_office_blocks_utf16_dtd_deduplicates_and_caps_total(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """UTF-16 DTDs fail, duplicate ZIP names run once, and total size is capped."""
    utf16 = tmp_path / "utf16.xlsx"
    xml = '<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE x [<!ENTITY a "b">]><x/>'
    with zipfile.ZipFile(utf16, "w") as archive:
        archive.writestr("xl/worksheets/sheet1.xml", xml.encode("utf-16"))
    with zipfile.ZipFile(utf16) as archive, pytest.raises(ValueError, match="clever"):
        list(office.sheets(archive))

    dups = tmp_path / "dups.pptx"
    with zipfile.ZipFile(dups, "w") as archive:
        for _ in range(3):
            archive.writestr("ppt/slides/slide1.xml", "<x><p><t>Hello</t></p></x>")
    with zipfile.ZipFile(dups) as archive:
        assert list(office.slides(archive)) == ["=== Slide 1 ===", "Hello"]

    many = tmp_path / "many.pptx"
    with zipfile.ZipFile(many, "w") as archive:
        for number in (1, 2):
            archive.writestr(
                f"ppt/slides/slide{number}.xml",
                f"<x><p><t>{'a' * 200}</t></p></x>",
            )
    monkeypatch.setattr(office, "_MAX_TOTAL", 300)
    with zipfile.ZipFile(many) as archive, pytest.raises(ValueError, match="big"):
        list(office.slides(archive))


@pytest.mark.macos
@pytest.mark.asyncio
async def test_apples_documents(bench: Bench) -> None:
    """Word, RTF and PDF through the real app, and no way out through its one"
    " service."""
    try:
        app = wake.find_app()
    except wake.WakeError as error:
        pytest.skip(str(error))
    text = bench.base / "a.txt"
    text.write_text("Tea costs 4 euros.")
    for kind in ("docx", "rtf", "odt"):
        target = bench.base / f"a.{kind}"
        made = await asyncio.create_subprocess_exec(
            *("/usr/bin/textutil", "-convert", kind, str(text), "-output", str(target))
        )
        await made.wait()
        assert "Tea costs 4 euros." in await bench.reader.text_of(str(target))
    (bench.base / "bad.pdf").write_bytes(b"%PDF-1.4 nonsense")
    with pytest.raises(documents.DocumentError):
        await bench.reader.text_of(str(bench.base / "bad.pdf"))
    for attack in ("/usr/bin/open -a Calculator", f"/usr/bin/open '{app}'"):
        code, _ = await bench.run(
            f"cp /usr/bin/open o; {attack} || ./o -a Calculator",
            services=documents._SERVICES,
        )
        assert code != 0


# ---------------------------------------------------------------------------
# Testing any project
# ---------------------------------------------------------------------------


def test_the_users_command_comes_first(tmp_path: Path) -> None:
    """Remembered commands win over recipes. Any exit code but 0 means failed."""
    known: dict[str, str] = {}
    choose = suite.chooser(lambda: known)
    with pytest.raises(suite.PlanError, match="not known"):
        choose(str(tmp_path))
    known[str(tmp_path)] = "make test"
    plan = choose(str(tmp_path))
    assert plan.command == ("/bin/sh", "-c", "make test")
    assert (plan.verdicts[0], plan.other) == (
        "The tests passed.",
        "The test command failed.",
    )
