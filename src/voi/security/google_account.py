"""Signing in to Google once, and the short-lived passes that follow from it.

You make your own Google Cloud project with a "Desktop app" sign-in key, and run
``voi google-sign-in`` with the key's file. Your browser shows Google's own page, where
you say yes to three narrow permissions:

- ``drive.file``: only the files Voi itself makes, such as the shared document. Voi
  cannot see any other file in your Drive.
- ``gmail.readonly``: reading mail.
- ``gmail.compose``: making drafts. Google has no "drafts only" permission, so this one
  would also allow sending. Voi simply has no way to send: no tool, no code.

Google then sends the answer to a little listener of Voi's on this Mac only
(``127.0.0.1``), guarded by a random ``state`` and a PKCE secret, so no other program
can take the answer over. What comes back is a long-lived pass (the refresh token). It
goes to the Keychain, with the key, and nowhere else. From it, Voi gets passes that last
an hour, and keeps those in memory only. Claude never sees any of them: Claude asks Voi,
and Voi asks Google.

In Google's "Testing" mode, a pass lasts seven days; then sign in again.

Requirements: R13.3, R13.4; ``docs/SECURITY.md`` (Keychain only); D-096.
"""

import asyncio
import base64
import hashlib
import json
import secrets
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Final
from urllib.parse import parse_qs, urlencode, urlsplit

from pydantic import SecretStr

from voi.security import credentials

__all__ = [
    "SCOPES",
    "GoogleSignInError",
    "OAuthClient",
    "Post",
    "Tokens",
    "load",
    "sign_in",
]

SCOPES: Final[tuple[str, ...]] = (
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
)
_AUTH_URL: Final[str] = "https://accounts.google.com/o/oauth2/v2/auth"
_TOKEN_URL: Final[str] = "https://oauth2.googleapis.com/token"  # noqa: S105 (an address)
_MOST_REQUEST: Final[int] = 16 * 1024
_EARLY: Final[float] = 60.0
"""A pass is renewed this many seconds before it runs out."""
_THANKS: Final[bytes] = (
    b"HTTP/1.1 200 OK\r\ncontent-type: text/html; charset=utf-8\r\n"
    b"connection: close\r\n\r\n"
    b"<!doctype html><title>Voi</title><p style='font:20px system-ui'>"
    b"Done. You can close this tab and go back to Voi."
)

Post = Callable[[str, dict[str, str]], Awaitable[tuple[int, dict[str, Any]]]]
"""Sends a form to an address; returns the status and the JSON answer."""


class GoogleSignInError(Exception):
    """Signing in or renewing a pass did not work. The message is safe to show."""


@dataclass(frozen=True)
class OAuthClient:
    """Your project's sign-in key, from the file Google lets you download."""

    client_id: str
    client_secret: SecretStr

    @classmethod
    def from_json(cls, text: str) -> "OAuthClient":
        """Read Google's file. Only a "Desktop app" key will do."""
        try:
            found = json.loads(text)
        except ValueError:
            raise GoogleSignInError("That file is not a Google sign-in key.") from None
        installed = found.get("installed") if isinstance(found, dict) else None
        if not isinstance(installed, dict):
            raise GoogleSignInError(
                'That key is not for a "Desktop app". Make one of that type.'
            )
        client_id, secret = installed.get("client_id"), installed.get("client_secret")
        if not isinstance(client_id, str) or not client_id.endswith(
            ".apps.googleusercontent.com"
        ):
            raise GoogleSignInError("The key has no usable client ID.")
        if not isinstance(secret, str) or not secret:
            raise GoogleSignInError("The key has no client secret.")
        return cls(client_id, SecretStr(secret))

    def as_secret(self) -> SecretStr:
        """The key as one line, for the Keychain."""
        return SecretStr(
            json.dumps(
                {
                    "installed": {
                        "client_id": self.client_id,
                        "client_secret": self.client_secret.get_secret_value(),
                    }
                }
            )
        )


async def sign_in(
    client: OAuthClient,
    open_browser: Callable[[str], object],
    post: Post | None = None,
    seconds: float = 300.0,
) -> SecretStr:
    """Let you sign in in your browser; return the long-lived pass.

    Raises ``GoogleSignInError`` if you say no, leave out a permission, take longer
    than ``seconds``, or the answer is not the one Voi asked for.
    """
    verifier = secrets.token_urlsafe(64)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .rstrip(b"=")
        .decode()
    )
    state = secrets.token_urlsafe(24)
    answer: asyncio.Future[dict[str, str]] = asyncio.get_running_loop().create_future()

    async def hear(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """Take Google's answer from the address line, and thank the browser."""
        try:
            line = await reader.readline()
            parts = line.decode("latin-1").split(" ")
            if len(line) <= _MOST_REQUEST and len(parts) == 3 and parts[0] == "GET":
                given = {k: v[0] for k, v in parse_qs(urlsplit(parts[1]).query).items()}
                if given.get("state") == state and not answer.done():
                    answer.set_result(given)
            writer.write(_THANKS)
            await writer.drain()
        except (OSError, UnicodeError, ValueError):
            pass
        finally:
            writer.close()

    server = await asyncio.start_server(hear, "127.0.0.1", 0)
    try:
        port = server.sockets[0].getsockname()[1]
        redirect = f"http://127.0.0.1:{port}/"
        open_browser(
            f"{_AUTH_URL}?"
            + urlencode(
                {
                    "client_id": client.client_id,
                    "redirect_uri": redirect,
                    "response_type": "code",
                    "scope": " ".join(SCOPES),
                    "code_challenge": challenge,
                    "code_challenge_method": "S256",
                    "state": state,
                    "access_type": "offline",
                    "prompt": "consent",
                }
            )
        )
        try:
            async with asyncio.timeout(seconds):
                given = await answer
        except TimeoutError:
            raise GoogleSignInError("Nobody signed in in time.") from None
    finally:
        server.close()
    if "error" in given or "code" not in given:
        raise GoogleSignInError("Google said no, or the sign-in was cancelled.")
    status, found = await (post or _post_form)(
        _TOKEN_URL,
        {
            "code": given["code"],
            "client_id": client.client_id,
            "client_secret": client.client_secret.get_secret_value(),
            "redirect_uri": redirect,
            "grant_type": "authorization_code",
            "code_verifier": verifier,
        },
    )
    refresh = found.get("refresh_token")
    if status != 200 or not isinstance(refresh, str) or not refresh:
        raise GoogleSignInError("Google did not hand out a pass.")
    granted = set(str(found.get("scope", "")).split())
    missing = [scope.rsplit("/", 1)[1] for scope in SCOPES if scope not in granted]
    if missing:
        raise GoogleSignInError(
            "These permissions were left out: " + ", ".join(missing) + ". Sign in again"
            " and tick every box."
        )
    return SecretStr(refresh)


class Tokens:
    """Hands out an hour-long pass, renewing it from the long-lived one when needed."""

    def __init__(
        self,
        client: OAuthClient,
        refresh: SecretStr,
        post: Post | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Remember the key and the long-lived pass. Nothing is asked yet."""
        self._client = client
        self._refresh = refresh
        self._post = post or _post_form
        self._clock = clock
        self._pass: SecretStr | None = None
        self._until = 0.0
        self._renewing = asyncio.Lock()

    async def access(self) -> SecretStr:
        """Return a pass that lasts at least another minute.

        Raises ``GoogleSignInError`` if Google no longer accepts the sign-in.
        """
        async with self._renewing:
            if self._pass is not None and self._clock() < self._until:
                return self._pass
            status, found = await self._post(
                _TOKEN_URL,
                {
                    "client_id": self._client.client_id,
                    "client_secret": self._client.client_secret.get_secret_value(),
                    "refresh_token": self._refresh.get_secret_value(),
                    "grant_type": "refresh_token",
                },
            )
            token, lasts = found.get("access_token"), found.get("expires_in")
            if status != 200 or not isinstance(token, str) or not token:
                self._pass = None
                raise GoogleSignInError(
                    "Google no longer accepts Voi's sign-in. Run: voi google-sign-in"
                )
            seconds = lasts if isinstance(lasts, int) and lasts > 0 else 3600
            self._pass = SecretStr(token)
            self._until = self._clock() + max(seconds - _EARLY, 0)
            return self._pass

    def forget(self) -> None:
        """Drop the current pass, so the next one is fresh. After Google refused it."""
        self._pass = None


def load(
    read: Callable[[str], SecretStr] = credentials.read_credential,
) -> Tokens | None:
    """Return passes from the Keychain, or ``None`` if nobody has signed in."""
    try:
        client = OAuthClient.from_json(read("GOOGLE_OAUTH_CLIENT").get_secret_value())
        refresh = read("GOOGLE_REFRESH_TOKEN")
    except (credentials.CredentialError, GoogleSignInError):
        return None
    return Tokens(client, refresh)


async def _post_form(url: str, form: dict[str, str]) -> tuple[int, dict[str, Any]]:
    """Send a form with ``requests``, off the event loop."""
    import requests

    def send() -> tuple[int, dict[str, Any]]:
        """Post once; an answer that is not JSON counts as empty."""
        try:
            response = requests.post(url, data=form, timeout=30)
        except requests.RequestException:
            raise GoogleSignInError("Google could not be reached.") from None
        try:
            found = response.json()
        except ValueError:
            found = {}
        return response.status_code, found if isinstance(found, dict) else {}

    return await asyncio.to_thread(send)
