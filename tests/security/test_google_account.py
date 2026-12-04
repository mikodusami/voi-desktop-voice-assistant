"""Signing in to Google, with a fake Google and a real local listener (D-102)."""

import asyncio
import base64
import hashlib
import json
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from pydantic import SecretStr

from voi.security import credentials, google_account

KEY_FILE = json.dumps(
    {
        "installed": {
            "client_id": "123-abc.apps.googleusercontent.com",
            "client_secret": "GOCSPX-secret",
        }
    }
)
CLIENT = google_account.OAuthClient.from_json(KEY_FILE)
ALL = " ".join(google_account.SCOPES)


class Google:
    """Google's sign-in page and token desk, played by the test."""

    def __init__(self, answer: dict[str, str] | None = None, scope: str = ALL) -> None:
        """Answer with ``answer``, or with a good code and the right state."""
        self.answer = answer
        self.scope = scope
        self.forms: list[dict[str, str]] = []
        self.asked: dict[str, str] = {}

    def open_browser(self, url: str) -> None:
        """The user's browser: sign in, and let Google call Voi's listener."""
        self.asked = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        given = self.answer or {"code": "the-code", "state": self.asked["state"]}
        query = "&".join(f"{k}={v}" for k, v in given.items())
        asyncio.get_running_loop().create_task(self._call(query))

    async def _call(self, query: str) -> None:
        """Send the browser back to Voi with the answer."""
        place = urlsplit(self.asked["redirect_uri"])
        reader, writer = await asyncio.open_connection(place.hostname, place.port)
        writer.write(f"GET /?{query} HTTP/1.1\r\nHost: x\r\n\r\n".encode())
        await writer.drain()
        assert b"close this tab" in await reader.read()
        writer.close()

    async def post(self, _url: str, form: dict[str, str]) -> tuple[int, dict[str, Any]]:
        """The token desk."""
        self.forms.append(form)
        if form["grant_type"] == "authorization_code":
            return 200, {"refresh_token": "1//long", "scope": self.scope}
        return 200, {"access_token": f"ya29.{len(self.forms)}", "expires_in": 3600}


@pytest.mark.asyncio
async def test_signing_in_returns_the_long_pass() -> None:
    """Narrow permissions, PKCE, a state check, and a pass at the end."""
    google = Google()
    found = await google_account.sign_in(CLIENT, google.open_browser, google.post)
    assert found.get_secret_value() == "1//long"
    asked = google.asked
    assert asked["scope"] == ALL
    assert asked["redirect_uri"].startswith("http://127.0.0.1:")
    assert asked["code_challenge_method"] == "S256"
    [form] = google.forms
    digest = hashlib.sha256(form["code_verifier"].encode()).digest()
    assert (
        base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
        == (asked["code_challenge"])
    )
    assert form["code"] == "the-code"


@pytest.mark.asyncio
async def test_an_answer_with_the_wrong_state_is_ignored() -> None:
    """Another program cannot slip in its own code."""
    google = Google({"code": "evil", "state": "guessed"})
    with pytest.raises(google_account.GoogleSignInError, match="in time"):
        await google_account.sign_in(
            CLIENT, google.open_browser, google.post, seconds=0.5
        )
    assert google.forms == []


@pytest.mark.asyncio
async def test_saying_no_is_an_error() -> None:
    """Google's refusal arrives with the right state and no code."""
    google = Google()

    def refuse(url: str) -> None:
        """Say no on Google's page."""
        state = parse_qs(urlsplit(url).query)["state"][0]
        google.answer = {"error": "access_denied", "state": state}
        google.open_browser(url)

    with pytest.raises(google_account.GoogleSignInError, match="said no"):
        await google_account.sign_in(CLIENT, refuse, google.post)


@pytest.mark.asyncio
async def test_a_permission_left_out_is_named() -> None:
    """Every box must be ticked, and Voi says which one was not."""
    google = Google(scope=google_account.SCOPES[0])
    with pytest.raises(google_account.GoogleSignInError, match=r"gmail\.compose"):
        await google_account.sign_in(CLIENT, google.open_browser, google.post)


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        json.dumps({"web": {"client_id": "x.apps.googleusercontent.com"}}),
        json.dumps({"installed": {"client_id": "x", "client_secret": "s"}}),
        json.dumps(
            {
                "installed": {
                    "client_id": "x.apps.googleusercontent.com",
                    "client_secret": "",
                }
            }
        ),
    ],
)
def test_only_a_desktop_key_will_do(text: str) -> None:
    """A web key, a broken file or a key without a secret is refused."""
    with pytest.raises(google_account.GoogleSignInError):
        google_account.OAuthClient.from_json(text)


def test_the_key_goes_into_the_keychain_as_one_line() -> None:
    """And comes back the same."""
    line = CLIENT.as_secret().get_secret_value()
    assert "\n" not in line
    assert google_account.OAuthClient.from_json(line) == CLIENT


@pytest.mark.asyncio
async def test_a_short_pass_is_kept_until_it_nearly_runs_out() -> None:
    """One renewal per hour, not one per question."""
    google = Google()
    now = [0.0]
    tokens = google_account.Tokens(
        CLIENT, SecretStr("1//long"), google.post, lambda: now[0]
    )
    first = await tokens.access()
    assert (await tokens.access()) is first
    now[0] = 3600 - 59
    assert (await tokens.access()).get_secret_value() != first.get_secret_value()
    assert len(google.forms) == 2
    assert google.forms[0]["refresh_token"] == "1//long"  # noqa: S105 (a fake)


@pytest.mark.asyncio
async def test_a_withdrawn_sign_in_says_what_to_do() -> None:
    """Google refuses the long pass; the message names the command."""

    async def refuse(_url: str, _form: dict[str, str]) -> tuple[int, dict[str, Any]]:
        """Say the pass is no good."""
        return 400, {"error": "invalid_grant"}

    tokens = google_account.Tokens(CLIENT, SecretStr("1//old"), refuse)
    with pytest.raises(google_account.GoogleSignInError, match="voi google-sign-in"):
        await tokens.access()


def test_without_a_sign_in_there_are_no_passes() -> None:
    """Nothing in the Keychain means no Google, and no error."""

    def missing(_name: str) -> SecretStr:
        """The Keychain has nothing."""
        raise credentials.CredentialError("missing")

    assert google_account.load(missing) is None
    stored = {
        "GOOGLE_OAUTH_CLIENT": CLIENT.as_secret(),
        "GOOGLE_REFRESH_TOKEN": SecretStr("1//long"),
    }
    assert isinstance(google_account.load(stored.__getitem__), google_account.Tokens)
