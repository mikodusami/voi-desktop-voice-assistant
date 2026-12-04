"""A fake Google: documents with revisions, an inbox and a Drafts folder."""

import base64
import email
import email.policy
from typing import Any

from pydantic import SecretStr


class Passes:
    """Hands out passes and counts how often one was dropped."""

    def __init__(self) -> None:
        """No pass dropped yet."""
        self.forgotten = 0

    async def access(self) -> SecretStr:
        """Always the same pass."""
        return SecretStr("ya29.fake")

    def forget(self) -> None:
        """Count it."""
        self.forgotten += 1


class FakeGoogle:
    """Answers Docs and Gmail calls the way Google does, from memory."""

    def __init__(self) -> None:
        """No documents, no mail."""
        self.docs: dict[str, dict[str, Any]] = {}
        self.mail: dict[str, dict[str, Any]] = {}
        self.drafts: list[dict[str, Any]] = []
        self.calls: list[tuple[str, str]] = []
        self.refuse_next: list[int] = []
        self.typing: list[str] = []
        """Paragraphs "you" type just before Voi's next change arrives."""

    # --- What the user does ---------------------------------------------------------

    def add_mail(self, number: str, sender: str, subject: str, text: str) -> None:
        """A message arrives."""
        self.mail[number] = {
            "id": number,
            "threadId": f"t-{number}",
            "snippet": text[:40],
            "payload": {
                "mimeType": "multipart/alternative",
                "headers": [
                    {"name": "From", "value": sender},
                    {"name": "To", "value": "me@example.com"},
                    {"name": "Subject", "value": subject},
                    {"name": "Date", "value": "Fri, 4 Dec 2026 09:00:00 +0000"},
                    {"name": "Message-ID", "value": f"<{number}@mail.example>"},
                ],
                "parts": [
                    {
                        "mimeType": "text/plain",
                        "body": {
                            "data": base64.urlsafe_b64encode(text.encode()).decode()
                        },
                    }
                ],
            },
        }

    def paragraphs(self, doc: str) -> list[tuple[str, str, bool]]:
        """The document's paragraphs: text, style, and whether it has a dot."""
        return [(p[0], p[1], p[2]) for p in self.docs[doc]["paragraphs"]]

    # --- The calls ------------------------------------------------------------------

    async def send(
        self,
        method: str,
        url: str,
        _token: SecretStr,
        params: dict[str, Any] | None,
        body: dict[str, Any] | None,
    ) -> tuple[int, dict[str, Any]]:
        """One call."""
        self.calls.append((method, url))
        if self.refuse_next:
            return self.refuse_next.pop(0), {}
        path = url.split("googleapis.com/", 1)[1]
        if path == "v1/documents" and method == "POST":
            doc = f"doc{len(self.docs) + 1}"
            self.docs[doc] = {
                "paragraphs": [],
                "revision": 1,
                "title": (body or {})["title"],
            }
            return 200, {"documentId": doc}
        if path.startswith("v1/documents/") and path.endswith(":batchUpdate"):
            return self._update(path.split("/")[2].split(":")[0], body or {})
        if path.startswith("v1/documents/"):
            return self._document(path.split("/")[2])
        if path == "gmail/v1/users/me/messages":
            listed = [{"id": n, "threadId": f"t-{n}"} for n in self.mail]
            return 200, {"messages": listed[: (params or {}).get("maxResults", 100)]}
        if path.startswith("gmail/v1/users/me/messages/"):
            number = path.rsplit("/", 1)[1]
            return (200, self.mail[number]) if number in self.mail else (404, {})
        if path == "gmail/v1/users/me/drafts":
            letter = (body or {})["message"]
            parsed = email.message_from_bytes(
                base64.urlsafe_b64decode(letter["raw"]), policy=email.policy.default
            )
            self.drafts.append({"message": parsed, "threadId": letter.get("threadId")})
            return 200, {"id": f"draft{len(self.drafts)}"}
        return 404, {}

    def _document(self, doc: str) -> tuple[int, dict[str, Any]]:
        """A document with Google's indexes: a section break, then the paragraphs."""
        if doc not in self.docs:
            return 404, {}
        held = self.docs[doc]
        content: list[dict[str, Any]] = [{"endIndex": 1, "sectionBreak": {}}]
        index = 1
        for text, _style, _dot in held["paragraphs"] or [("", "NORMAL_TEXT", False)]:
            run = f"{text}\n"
            content.append(
                {
                    "startIndex": index,
                    "endIndex": index + len(run),
                    "paragraph": {"elements": [{"textRun": {"content": run}}]},
                }
            )
            index += len(run)
        return 200, {"revisionId": f"r{held['revision']}", "body": {"content": content}}

    def _update(self, doc: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        """Apply Voi's change only to the revision it read, as Google does."""
        held = self.docs[doc]
        if self.typing:
            held["paragraphs"].append([self.typing.pop(0), "NORMAL_TEXT", False])
            held["revision"] += 1
        if body["writeControl"]["requiredRevisionId"] != f"r{held['revision']}":
            return 400, {"error": {"message": "revision"}}
        found = {next(iter(r)): next(iter(r.values())) for r in body["requests"]}
        inserted = found["insertText"]["text"]
        style = found["updateParagraphStyle"]["paragraphStyle"]["namedStyleType"]
        dot = "createParagraphBullets" in found
        held["paragraphs"].append([inserted.removeprefix("\n"), style, dot])
        held["revision"] += 1
        return 200, {}
