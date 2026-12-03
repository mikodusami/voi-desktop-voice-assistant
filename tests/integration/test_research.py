"""Web research with a fake Google. Nothing here can be billed (R08, P14)."""

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from google import genai
from google.genai import errors, types
from pydantic import SecretStr
from store_builders import CORRELATION, make_attempt, make_task

from voi import config
from voi.core import models
from voi.execution import research
from voi.memory import ledger, state_store
from voi.orchestration import executor
from voi.security import engine
from voi.security import models as security_models

pytestmark = pytest.mark.asyncio

KEY = "google-REAL-KEY"
GOOD = research.Findings(
    "Yes. Caf\u00e9s open.",
    (
        research.Source("Guide [2026]", "https://example.com/a"),
        research.Source("News", "https://example.org/b>x"),
    ),
    ((4, (0,)), (17, (0, 1, 9))),
    ("cafes open",),
    "<div>suggestions</div>",
)


class Desk:
    """A researcher with a running task."""

    def __init__(self, store: state_store.StateStore, reports: Path) -> None:
        """Create it."""
        self.store = store
        self.reports = reports
        self.token = executor.CancellationToken()
        self.questions: list[str] = []
        self.limit = 20.0
        self.book = ledger.Ledger(store, lambda: self.limit)
        self.permissions = engine.PermissionEngine(
            store,
            security_models.GrantTemplate(
                allowed_tools=research.ALLOWANCE.tools,
                allowed_domains=research.ALLOWANCE.domains,
            ),
        )

    async def run(
        self, answer: research.Findings | Callable[[], Awaitable[research.Findings]]
    ) -> models.ExecutionResult:
        """Do one job with a scripted search."""
        grant = self.permissions.new_grant(uuid4(), None, research.ALLOWANCE)
        task = make_task(
            id=grant.task_id,
            permission_grant_id=grant.id,
            title="Cafes",
            objective="Are cafes open?",
            constraints=("In Lagos",),
        )
        attempt = make_attempt(task)
        async with self.store.transaction("test", CORRELATION) as tx:
            await tx.add_task(task)
            await self.permissions.add_grant(tx, grant)
            task = await tx.start_attempt(task, attempt)

        async def search(question: str) -> research.Findings:
            """Answer as scripted."""
            self.questions.append(question)
            return answer if isinstance(answer, research.Findings) else await answer()

        return await research.Researcher(
            lambda: self.permissions,
            self.reports,
            search,
            self.book,
            config.ModelSettings(),
        ).execute(task, attempt, self.token)


@pytest.fixture
def desk(store: state_store.StateStore, tmp_path: Path) -> Desk:
    """Return a desk."""
    return Desk(store, tmp_path / "reports")


def _read(result: models.ExecutionResult) -> str:
    """Return the saved report."""
    return Path(result.artifacts[0].path).read_text()


async def test_report_has_numbered_receipts(desk: Desk) -> None:
    """Marks land in the right place, counted in bytes, and links cannot be broken."""
    result = await desk.run(GOOD)
    report = _read(result)
    assert result.success
    assert "Yes.[1] Caf\u00e9s open.[1][2]" in report
    assert "1. [Guide (2026)](<https://example.com/a>)" in report
    assert "2. [News](<https://example.org/bx>)" in report
    assert "https://www.google.com/search?q=cafes+open" in report
    assert "<div>suggestions</div>" in report
    assert "Are cafes open?" in desk.questions[0]
    assert "In Lagos" in desk.questions[0]
    assert "Nobody has checked" in (result.verification or "")


async def test_only_https_sources_become_links(desk: Desk) -> None:
    """A script or file address among good sources keeps its number, not its link."""
    odd = (
        research.Source("Click", "javascript:alert(1)"),
        research.Source("Disk", "file:///etc/passwd"),
        research.Source("Broken", "https://[::1"),
    )
    result = await desk.run(
        research.Findings("Yes.", (*GOOD.sources, *odd), support=((4, (2,)),))
    )
    report = _read(result)
    assert "Yes.[3]" in report
    assert "3. Click (left out: not an https address)" in report
    assert "4. Disk (left out" in report
    assert "5. Broken (left out" in report
    assert "javascript:" not in report
    assert "file:" not in report


@pytest.mark.parametrize(
    "found",
    [
        research.Findings("I just know.", ()),
        research.Findings(" ", GOOD.sources),
        research.Findings("Yes.", (research.Source("x", "http://example.com"),)),
        research.Findings("Yes.", (research.Source("x", "javascript:alert(1)"),)),
    ],
    ids=["no-sources", "no-text", "not-https", "script"],
)
async def test_no_receipts_no_report(desk: Desk, found: research.Findings) -> None:
    """A confident answer without real sources is a failure (R08.2)."""
    result = await desk.run(found)
    assert not result.success
    assert "no real sources" in (result.error or "")
    assert not _exists(desk.reports)


def _exists(path: Path) -> bool:
    """Return whether a path exists."""
    return path.exists()


async def test_trouble_is_explained(
    desk: Desk, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Errors, waiting too long, being stopped and the emergency stop."""

    async def broken() -> research.Findings:
        """Fail like Google having a day off."""
        raise research.ResearchError("Google did not answer the search")

    async def forever() -> research.Findings:
        """Never answer."""
        await asyncio.Event().wait()
        raise AssertionError

    assert "did not answer" in ((await desk.run(broken)).error or "")
    with monkeypatch.context() as patch:
        patch.setattr(research, "_SECONDS", 0.01)
        assert "too long" in ((await desk.run(forever)).error or "")
    desk.token.cancel()
    assert "stopped" in ((await desk.run(forever)).error or "")
    await desk.permissions.engage_emergency()
    before = len(desk.questions)
    with pytest.raises(engine.PermissionDeniedError):
        await desk.run(GOOD)
    assert len(desk.questions) == before


# ---------------------------------------------------------------------------
# Understanding Google's answer
# ---------------------------------------------------------------------------


def _client(answer: Any) -> tuple[Any, list[dict[str, Any]]]:
    """Return a pretend Google client and what it was asked."""
    asked: list[dict[str, Any]] = []

    async def generate_content(**arguments: Any) -> Any:
        """Note the request and answer or fail."""
        asked.append(arguments)
        if isinstance(answer, Exception):
            raise answer
        return answer

    made = SimpleNamespace(generate_content=generate_content)
    return SimpleNamespace(aio=SimpleNamespace(models=made)), asked


def _answer(**facts: Any) -> types.GenerateContentResponse:
    """Build a real answer object with grounding facts."""
    return types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                content=types.Content(parts=[types.Part(text="Yes.")]),
                grounding_metadata=types.GroundingMetadata(**facts) if facts else None,
            )
        ]
    )


async def _located(url: str) -> str:
    """Pretend to follow Google's redirect."""
    return url.replace("redirect", "real")


async def _ask(answer: Any) -> tuple[research.Findings, list[dict[str, Any]]]:
    """Search with a pretend client."""
    client, asked = _client(answer)
    search = research.GoogleSearch(SecretStr(KEY), "m", client=client, locate=_located)
    return await search("Q?"), asked


async def test_google_answer_is_understood() -> None:
    """Sources, marks, searches and suggestions, with Google Search switched on."""
    found, asked = await _ask(
        _answer(
            grounding_chunks=[
                types.GroundingChunk(
                    web=types.GroundingChunkWeb(uri="https://redirect/1", title="One")
                ),
                types.GroundingChunk(),
            ],
            grounding_supports=[
                types.GroundingSupport(
                    segment=types.Segment(end_index=4), grounding_chunk_indices=[0]
                ),
                types.GroundingSupport(),
            ],
            web_search_queries=["q"],
            search_entry_point=types.SearchEntryPoint(rendered_content="<b>s</b>"),
        )
    )
    assert found.sources[0] == research.Source("One", "https://real/1")
    assert found.support == ((4, (0,)), (0, ()))
    assert (found.searches, found.suggestions) == (("q",), "<b>s</b>")
    assert asked[0]["model"] == "m"
    assert asked[0]["config"].tools[0].google_search is not None


async def test_bare_answers_and_errors(caplog: pytest.LogCaptureFixture) -> None:
    """No grounding means no sources, and an error never shows the key."""
    assert (await _ask(_answer()))[0] == research.Findings("Yes.", ())
    assert (await _ask(types.GenerateContentResponse()))[0].sources == ()
    with pytest.raises(research.ResearchError) as raised:
        await _ask(RuntimeError(f"bad {KEY}"))
    assert KEY not in str(raised.value) + caplog.text


async def test_only_refusals_are_free(monkeypatch: pytest.MonkeyPatch) -> None:
    """Error 400 means "no". Error 503 may come after the work has been done.

    A client that Voi opened for one search is closed again.
    """
    details = {"error": {"message": "x", "status": "y"}}
    for error, free in (
        (errors.ClientError(429, details), True),
        (errors.ServerError(503, details), False),
        (OSError("x"), False),
    ):
        with pytest.raises(research.ResearchError) as raised:
            await _ask(error)
        assert raised.value.free is free

    closed: list[str] = []
    client, _ = _client(_answer())

    async def aclose() -> None:
        """Note that the connections were closed."""
        closed.append("async")

    client.aio.aclose = aclose
    client.close = lambda: closed.append("sync")
    monkeypatch.setattr(genai, "Client", lambda **_options: client)
    await research.GoogleSearch(SecretStr(KEY), "m", locate=_located)("Q?")
    assert closed == ["async", "sync"]


async def test_redirects_are_resolved_at_google_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Other addresses are never contacted, and odd answers change nothing."""
    contacted: list[str] = []

    async def refuse(host: str, *_args: object, **_options: object) -> None:
        """Note the host and fail."""
        contacted.append(host)
        raise OSError("offline")

    monkeypatch.setattr(asyncio, "open_connection", refuse)
    google = "https://vertexaisearch.cloud.google.com/grounding-api-redirect/x"
    for url in ("https://example.com/", "http://127.0.0.1/", "", google):
        assert await research.real_address(url) == url
    assert contacted == ["vertexaisearch.cloud.google.com"]
    found = research._location_in
    assert (
        found(b"HTTP/1.1 302 x\r\nLocation: https://a.b/c\r\n\r\n") == "https://a.b/c"
    )
    assert found(b"HTTP/1.1 302 x\r\nLocation: http://127.0.0.1/\r\n\r\n") is None
    assert found(b"HTTP/1.1 200 x\r\n\r\n") is None


@pytest.mark.asyncio
async def test_costs_come_from_googles_numbers(desk: Desk) -> None:
    """Counted if Google counted, held back if not, free if Google refused."""
    sources = (research.Source("a", "https://a.example"),)
    found = research.Findings(
        "Yes.", sources, searches=("x",), read=100_000, written=10_000
    )
    await desk.run(found)
    month = await desk.book.month()
    assert month.known == pytest.approx(0.15 + 0.075 + 0.014)

    await desk.run(research.Findings("Yes.", sources))
    assert (await desk.book.month()).held == pytest.approx(0.25)

    async def refuse() -> research.Findings:
        """Be refused."""
        raise research.ResearchError("no", free=True)

    await desk.run(refuse)
    assert (await desk.book.month()).held == pytest.approx(0.25)

    desk.limit = 0.5
    asked = len(desk.questions)
    assert "monthly limit" in ((await desk.run(found)).error or "")
    assert len(desk.questions) == asked
