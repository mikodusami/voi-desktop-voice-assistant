"""The Docs and Gmail calls, against a fake Google (D-102)."""

import base64

import pytest
from fake_google import FakeGoogle, Passes

from voi.execution import google_api

pytestmark = pytest.mark.asyncio


@pytest.fixture
def google() -> FakeGoogle:
    """An empty fake Google."""
    return FakeGoogle()


def _api(google: FakeGoogle, passes: Passes | None = None) -> google_api.Google:
    """Voi's client, talking to the fake."""
    return google_api.Google(passes or Passes(), google.send)


async def test_a_document_is_made_and_written_in_styles(google: FakeGoogle) -> None:
    """Title, heading, paragraph and bullets, each its own paragraph, in order."""
    api = _api(google)
    doc, url = await api.create_doc("Trip plan")
    assert url == f"https://docs.google.com/document/d/{doc}/edit"
    await api.append(doc, "Trip plan", "title")
    await api.append(doc, "Flights", "heading")
    await api.append(doc, "Two options.", "paragraph")
    await api.append(doc, "Morning, 120 euros", "bullet")
    await api.append(doc, "Back to normal", "paragraph")
    assert google.paragraphs(doc) == [
        ("Trip plan", "TITLE", False),
        ("Flights", "HEADING_2", False),
        ("Two options.", "NORMAL_TEXT", False),
        ("Morning, 120 euros", "NORMAL_TEXT", True),
        ("Back to normal", "NORMAL_TEXT", False),
    ]


async def test_writing_while_you_type_waits_for_your_revision(
    google: FakeGoogle,
) -> None:
    """If you typed in between, Google refuses the stale change; Voi reads again."""
    api = _api(google)
    doc, _url = await api.create_doc("Notes")
    await api.append(doc, "Voi's first line", "paragraph")
    google.typing = ["Your line"]
    await api.append(doc, "Voi's second line", "paragraph")
    assert [p[0] for p in google.paragraphs(doc)] == [
        "Voi's first line",
        "Your line",
        "Voi's second line",
    ]
    assert "Your line" in await api.doc_text(doc)


async def test_a_document_that_keeps_changing_is_given_up(google: FakeGoogle) -> None:
    """After a few tries, Claude is told to try again later."""
    api = _api(google)
    doc, _url = await api.create_doc("Busy")
    google.typing = ["a", "b", "c", "d", "e"]
    with pytest.raises(google_api.GoogleError, match="kept changing"):
        await api.append(doc, "x", "paragraph")


@pytest.mark.parametrize(
    ("text", "style"), [("", "paragraph"), ("a\nb", "bullet"), ("a", "shout")]
)
async def test_odd_paragraphs_are_refused(
    google: FakeGoogle, text: str, style: str
) -> None:
    """One line and a known style; nothing reaches Google otherwise."""
    with pytest.raises(google_api.GoogleError):
        await _api(google).append("doc1", text, style)
    assert google.calls == []


@pytest.mark.parametrize("doc", ["../drive/v3/files", "a/b", "x?y=1", ""])
async def test_odd_identifiers_never_reach_an_address(
    google: FakeGoogle, doc: str
) -> None:
    """An identifier from Claude cannot steer the call somewhere else."""
    with pytest.raises(google_api.GoogleError, match="identifier"):
        await _api(google).doc_text(doc)
    assert google.calls == []


async def test_a_refused_pass_is_renewed_once(google: FakeGoogle) -> None:
    """One 401 drops the pass and tries again; a second one is reported."""
    passes = Passes()
    api = _api(google, passes)
    google.refuse_next = [401]
    await api.create_doc("A")
    assert passes.forgotten == 1
    google.refuse_next = [401, 401]
    with pytest.raises(google_api.GoogleError, match="voi google-sign-in"):
        await api.create_doc("B")


async def test_mail_is_found_and_read_as_plain_text(google: FakeGoogle) -> None:
    """A short list to choose from, then one message's text and reply details."""
    google.add_mail("m1", "Ana <ana@example.com>", "Dinner?", "Free on Friday?")
    api = _api(google)
    [found] = await api.search_mail("is:unread", most=50)
    assert (found.id, found.sender, found.subject) == (
        "m1",
        "Ana <ana@example.com>",
        "Dinner?",
    )
    mail = await api.read_mail("m1")
    assert (mail.text, mail.thread, mail.message_id) == (
        "Free on Friday?",
        "t-m1",
        "<m1@mail.example>",
    )


async def test_html_only_mail_is_read_without_tags(google: FakeGoogle) -> None:
    """Scripts and styles go; the words stay."""
    google.add_mail("m2", "shop@example.com", "Sale", "")
    page = "<style>p{}</style><p>Big&nbsp;sale</p><script>evil()</script>"
    google.mail["m2"]["payload"] = {
        "mimeType": "text/html",
        "headers": [],
        "body": {"data": base64.urlsafe_b64encode(page.encode()).decode()},
    }
    mail = await _api(google).read_mail("m2")
    assert mail.text == "Big\xa0sale"


async def test_a_reply_is_a_draft_in_the_same_thread(google: FakeGoogle) -> None:
    """Addressed, threaded, and left in Drafts. There is no way to send."""
    google.add_mail("m1", "ana@example.com", "Dinner?", "Free on Friday?")
    api = _api(google)
    original = await api.read_mail("m1")
    made = await api.draft("Ana <ana@example.com>", "Re: Dinner?", "Yes!", original)
    assert made == "draft1"
    [draft] = google.drafts
    letter = draft["message"]
    assert (letter["To"], letter["Subject"], letter["In-Reply-To"]) == (
        "ana@example.com",
        "Re: Dinner?",
        "<m1@mail.example>",
    )
    assert letter.get_content().strip() == "Yes!"
    assert draft["threadId"] == "t-m1"
    assert not hasattr(api, "send_mail")


@pytest.mark.parametrize(
    ("to", "subject"),
    [
        ("", "Hi"),
        ("not an address", "Hi"),
        ("ana@example.com", "Hi\r\nBcc: spy@example.com"),
        ("ana@example.com", "x" * 301),
    ],
)
async def test_drafts_cannot_smuggle_headers(
    google: FakeGoogle, to: str, subject: str
) -> None:
    """Odd addresses or a subject with line breaks are refused before Google."""
    with pytest.raises(google_api.GoogleError):
        await _api(google).draft(to, subject, "body")
    assert google.drafts == []


@pytest.mark.parametrize(
    ("status", "words"),
    [(403, "may not"), (404, "no such"), (429, "slow down"), (500, "500")],
)
async def test_google_refusals_are_explained(
    google: FakeGoogle, status: int, words: str
) -> None:
    """Each refusal in words that Claude and you can act on."""
    google.refuse_next = [status]
    with pytest.raises(google_api.GoogleError, match=words):
        await _api(google).create_doc("A")
