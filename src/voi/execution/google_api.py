"""The few Google Docs and Gmail calls Voi makes, and nothing that sends mail.

- Docs: make a document (Voi's own, so ``drive.file`` suffices), read it as you edit it,
  and add paragraphs at its end while you write in it too.
- Gmail: search, read one message as plain text, and make a draft. There is no call that
  sends, on purpose: drafts wait in your Drafts folder for you.

Adding at the end is safe while you type in the same document: Voi reads the document's
revision first and asks Google to apply the change only to that revision. If you typed
in between, Google says no, and Voi reads again and retries.

Passes come from ``security.google_account``; Claude never sees them. Every answer is
checked before use, and identifiers are checked before they become part of an address.

Requirements: R09, R13; D-096.
"""

import asyncio
import base64
import email.message
import email.policy
import email.utils
import html
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Final, Protocol

from pydantic import SecretStr

from voi.security import google_account

__all__ = [
    "STYLES",
    "Google",
    "GoogleError",
    "Mail",
    "Send",
    "Summary",
]

_DOCS: Final[str] = "https://docs.googleapis.com/v1/documents"
_GMAIL: Final[str] = "https://gmail.googleapis.com/gmail/v1/users/me"
_ID: Final[re.Pattern[str]] = re.compile(r"[A-Za-z0-9_-]{1,200}")
_ADDRESS: Final[re.Pattern[str]] = re.compile(r"[^@\s<>,;]+@[^@\s<>,;]+\.[^@\s<>,;]+")
_MOST_TEXT: Final[int] = 50_000
"""Characters of a document or a message handed back at most."""
_TRIES: Final[int] = 4

STYLES: Final[dict[str, str]] = {
    "title": "TITLE",
    "heading": "HEADING_2",
    "paragraph": "NORMAL_TEXT",
    "bullet": "NORMAL_TEXT",
}
"""Google's paragraph style for each of Voi's styles. Bullets also get a dot."""

Send = Callable[
    [str, str, SecretStr, dict[str, Any] | None, dict[str, Any] | None],
    Awaitable[tuple[int, dict[str, Any]]],
]
"""Makes one call: method, address, pass, query and JSON body; returns status and
JSON answer."""


class GoogleError(Exception):
    """Google did not do it. The message is safe to show and to give Claude."""


class Passes(Protocol):
    """Where hour-long passes come from. In real life, ``google_account.Tokens``."""

    async def access(self) -> SecretStr:
        """A pass, or ``GoogleSignInError``."""
        ...

    def forget(self) -> None:
        """Drop the current pass."""
        ...


@dataclass(frozen=True)
class Summary:
    """One message in a list: enough to choose, not the whole text."""

    id: str
    sender: str
    subject: str
    date: str
    snippet: str


@dataclass(frozen=True)
class Mail:
    """One message as plain text, with what a reply needs."""

    id: str
    thread: str
    sender: str
    to: str
    subject: str
    date: str
    message_id: str
    text: str


class Google:
    """Your Google account, as far as Voi may use it."""

    def __init__(self, passes: Passes, send: Send | None = None) -> None:
        """Remember where passes come from. ``send`` is replaced in tests."""
        self._passes = passes
        self._send = send or _send

    # --- Docs -------------------------------------------------------------------

    async def create_doc(self, title: str) -> tuple[str, str]:
        """Make an empty document; return its identifier and its address."""
        found = await self._call("POST", _DOCS, body={"title": title})
        doc = _checked_id(found.get("documentId"))
        return doc, f"https://docs.google.com/document/d/{doc}/edit"

    async def doc_text(self, doc: str) -> str:
        """The document's text as it is now, also what you typed."""
        text, _revision, _end = await self._read_doc(doc)
        return text[:_MOST_TEXT]

    async def append(self, doc: str, text: str, style: str) -> None:
        """Add one paragraph at the end, in one of ``STYLES``.

        Retries if you changed the document between Voi's look and its change.
        """
        if style not in STYLES or not text or "\n" in text:
            raise GoogleError("One line of text and a known style, please.")
        for _ in range(_TRIES):
            _text, revision, end = await self._read_doc(doc)
            # An empty document holds one line break; text goes before it. Otherwise a
            # line break first starts a new paragraph after the last one.
            empty = end <= 2
            start = 1 if empty else end
            inserted = text if empty else f"\n{text}"
            span = {"startIndex": start, "endIndex": start + len(text)}
            requests: list[dict[str, Any]] = [
                {"insertText": {"location": {"index": end - 1}, "text": inserted}},
                {
                    "updateParagraphStyle": {
                        "range": span,
                        "paragraphStyle": {"namedStyleType": STYLES[style]},
                        "fields": "namedStyleType",
                    }
                },
                # A new paragraph takes over the dot of the one before. Only bullets
                # keep one.
                {"deleteParagraphBullets": {"range": span}},
            ]
            if style == "bullet":
                requests.append(
                    {
                        "createParagraphBullets": {
                            "range": span,
                            "bulletPreset": "BULLET_DISC_CIRCLE_SQUARE",
                        }
                    }
                )
            status, _found = await self._try(
                "POST",
                f"{_DOCS}/{doc}:batchUpdate",
                body={
                    "requests": requests,
                    "writeControl": {"requiredRevisionId": revision},
                },
            )
            if status == 200:
                return
            if status != 400:
                raise GoogleError(_explain(status))
            # The document changed meanwhile, very likely by you. Look again.
        raise GoogleError("The document kept changing. Try again in a moment.")

    async def _read_doc(self, doc: str) -> tuple[str, str, int]:
        """The text, the revision and the index just past the end."""
        doc = _checked_id(doc)
        found = await self._call("GET", f"{_DOCS}/{doc}")
        revision = found.get("revisionId")
        content = (found.get("body") or {}).get("content") or []
        if (
            not isinstance(revision, str)
            or not isinstance(content, list)
            or not content
        ):
            raise GoogleError("Google sent a document Voi cannot read.")
        end = content[-1].get("endIndex") if isinstance(content[-1], dict) else None
        if not isinstance(end, int) or end < 2:
            raise GoogleError("Google sent a document Voi cannot read.")
        parts: list[str] = []
        for block in content:
            paragraph = block.get("paragraph") if isinstance(block, dict) else None
            for element in (paragraph or {}).get("elements") or []:
                run = element.get("textRun") if isinstance(element, dict) else None
                if isinstance(run, dict) and isinstance(run.get("content"), str):
                    parts.append(run["content"])
        return "".join(parts), revision, end

    # --- Gmail ------------------------------------------------------------------

    async def search_mail(self, query: str, most: int = 10) -> list[Summary]:
        """Messages that match a Gmail search, newest first, at most ``most`` (1-20)."""
        most = max(1, min(most, 20))
        found = await self._call(
            "GET", f"{_GMAIL}/messages", params={"q": query, "maxResults": most}
        )
        listed = found.get("messages") or []
        summaries = []
        for one in listed[:most] if isinstance(listed, list) else []:
            number = _checked_id(one.get("id") if isinstance(one, dict) else None)
            meta = await self._call(
                "GET",
                f"{_GMAIL}/messages/{number}",
                params={
                    "format": "metadata",
                    "metadataHeaders": ["From", "Subject", "Date"],
                },
            )
            heads = _headers(meta)
            summaries.append(
                Summary(
                    number,
                    heads.get("from", ""),
                    heads.get("subject", ""),
                    heads.get("date", ""),
                    html.unescape(str(meta.get("snippet", ""))),
                )
            )
        return summaries

    async def read_mail(self, number: str) -> Mail:
        """One message as plain text, cut at a length Claude can read."""
        number = _checked_id(number)
        found = await self._call(
            "GET", f"{_GMAIL}/messages/{number}", params={"format": "full"}
        )
        heads = _headers(found)
        return Mail(
            number,
            _checked_id(found.get("threadId")),
            heads.get("from", ""),
            heads.get("to", ""),
            heads.get("subject", ""),
            heads.get("date", ""),
            heads.get("message-id", ""),
            _plain(found.get("payload"))[:_MOST_TEXT],
        )

    async def draft(
        self, to: str, subject: str, body: str, reply_to: Mail | None = None
    ) -> str:
        """Make a draft and return its identifier. Nothing is sent.

        Raises ``GoogleError`` for addresses or a subject that could smuggle in
        headers.
        """
        addresses = [address for _name, address in email.utils.getaddresses([to])]
        if not addresses or not all(_ADDRESS.fullmatch(a) for a in addresses):
            raise GoogleError("Give one or more plain email addresses.")
        if any(c in subject for c in "\r\n") or len(subject) > 300:
            raise GoogleError("The subject must be one short line.")
        message = email.message.EmailMessage(policy=email.policy.SMTP)
        message["To"] = ", ".join(addresses)
        message["Subject"] = subject
        if reply_to is not None and reply_to.message_id:
            message["In-Reply-To"] = reply_to.message_id
            message["References"] = reply_to.message_id
        message.set_content(body)
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        letter: dict[str, Any] = {"raw": raw}
        if reply_to is not None:
            letter["threadId"] = reply_to.thread
        found = await self._call("POST", f"{_GMAIL}/drafts", body={"message": letter})
        return _checked_id(found.get("id"))

    # --- Calls ------------------------------------------------------------------

    async def _call(
        self,
        method: str,
        url: str,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """One call that must succeed."""
        status, found = await self._try(method, url, params, body)
        if status != 200:
            raise GoogleError(_explain(status))
        return found

    async def _try(
        self,
        method: str,
        url: str,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
    ) -> tuple[int, dict[str, Any]]:
        """One call; a refused pass is renewed once."""
        try:
            for attempt in range(2):
                status, found = await self._send(
                    method, url, await self._passes.access(), params, body
                )
                if status != 401 or attempt:
                    return status, found
                self._passes.forget()
        except google_account.GoogleSignInError as error:
            raise GoogleError(str(error)) from None
        raise AssertionError("unreachable")  # pragma: no cover


def _checked_id(value: object) -> str:
    """An identifier from Google or Claude, safe to put into an address."""
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise GoogleError("That is not a valid identifier.")
    return value


def _headers(message: dict[str, Any]) -> dict[str, str]:
    """A message's headers by lower-case name."""
    payload = message.get("payload")
    listed = payload.get("headers") if isinstance(payload, dict) else None
    return {
        str(h.get("name", "")).lower(): str(h.get("value", ""))[:500]
        for h in listed or []
        if isinstance(h, dict)
    }


def _plain(part: object, depth: int = 0) -> str:
    """The plain text of a message, or its HTML without tags if there is none."""
    if not isinstance(part, dict) or depth > 10:
        return ""
    kind = str(part.get("mimeType", ""))
    data = (part.get("body") or {}).get("data")
    if kind == "text/plain" and isinstance(data, str):
        return _decode(data)
    pieces = [_plain(child, depth + 1) for child in part.get("parts") or []]
    if any(pieces):
        return "\n".join(piece for piece in pieces if piece)
    if kind == "text/html" and isinstance(data, str):
        without = re.sub(r"(?s)<(style|script).*?</\1>|<[^>]+>", " ", _decode(data))
        return re.sub(r"[ \t]+", " ", html.unescape(without)).strip()
    return ""


def _decode(data: str) -> str:
    """Gmail's base64 for addresses, padded and decoded."""
    try:
        raw = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))
    except ValueError:
        return ""
    return raw.decode("utf-8", "replace")


def _explain(status: int) -> str:
    """Google's status in words fit for Claude and for you."""
    return {
        400: "Google refused the request as malformed.",
        401: "Google no longer accepts Voi's sign-in. Run: voi google-sign-in",
        403: "Google says Voi may not do that. The document may not be Voi's own.",
        404: "Google has no such document or message.",
        429: "Google says to slow down. Try again in a minute.",
    }.get(status, f"Google did not do it ({status}).")


async def _send(
    method: str,
    url: str,
    token: SecretStr,
    params: dict[str, Any] | None,
    body: dict[str, Any] | None,
) -> tuple[int, dict[str, Any]]:
    """Make one call with ``requests``, off the event loop."""
    import requests

    def call() -> tuple[int, dict[str, Any]]:
        """Send once; an answer that is not JSON counts as empty."""
        try:
            response = requests.request(
                method,
                url,
                params=params,
                json=body,
                headers={"Authorization": f"Bearer {token.get_secret_value()}"},
                timeout=30,
            )
        except requests.RequestException:
            raise GoogleError("Google could not be reached.") from None
        try:
            found = response.json()
        except ValueError:
            found = {}
        return response.status_code, found if isinstance(found, dict) else {}

    return await asyncio.to_thread(call)
