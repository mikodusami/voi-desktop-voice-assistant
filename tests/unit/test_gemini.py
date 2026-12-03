"""Tests for :mod:`voi.voice.gemini` using the SDK's own message types.

No test connects to Google.
"""

from collections.abc import AsyncIterator
from typing import Any

import pytest
from google.genai import types
from pydantic import SecretStr

from voi.voice.gemini import GeminiProvider, translate
from voi.voice.provider import (
    AudioOut,
    GoingAway,
    InputText,
    Interrupted,
    OutputText,
    ProviderError,
    ResumptionHandle,
    TokensUsed,
    ToolCall,
    ToolCallCancelled,
    TurnComplete,
    VoiceEvent,
)

KEY = "AIza-test-SECRET"


def _message(**fields: Any) -> types.LiveServerMessage:
    """Build a server message from JSON-like fields."""
    return types.LiveServerMessage.model_validate(fields)


def _audio(data: bytes, mime_type: str = "audio/pcm;rate=24000") -> dict[str, Any]:
    """Return a model turn holding one audio part."""
    return {"parts": [{"inline_data": {"data": data, "mime_type": mime_type}}]}


def test_one_message_can_hold_every_kind_of_event() -> None:
    """Nothing is dropped, interruptions come first and turn ends last."""
    message = _message(
        session_resumption_update={"new_handle": "h", "resumable": True},
        go_away={"time_left": "5s"},
        server_content={
            "interrupted": True,
            "turn_complete": True,
            "input_transcription": {"text": "hi"},
            "output_transcription": {"text": "hello"},
            "model_turn": _audio(b"pcm"),
        },
        tool_call={"function_calls": [{"id": "1", "name": "f", "args": {"a": 1}}]},
        tool_call_cancellation={"ids": ["0"]},
    )

    assert list(translate(message)) == [
        ResumptionHandle("h"),
        GoingAway(),
        Interrupted(),
        InputText("hi"),
        OutputText("hello"),
        AudioOut(b"pcm"),
        ToolCallCancelled(("0",)),
        ToolCall("1", "f", {"a": 1}),
        TurnComplete(),
    ]


@pytest.mark.parametrize(
    "fields",
    [
        {},
        {"server_content": {}},
        {"server_content": {"model_turn": {}}},
        {"server_content": {"model_turn": {"parts": [{"text": "thought"}]}}},
        {"server_content": {"model_turn": _audio(b"x", "image/png")}},
        {"tool_call": {}},
        {"tool_call": {"function_calls": [{"name": "no id"}, {"id": "no name"}]}},
    ],
)
def test_empty_or_unusable_messages_give_no_events(fields: dict[str, Any]) -> None:
    """Missing parts, text, images and incomplete calls are ignored."""
    assert list(translate(_message(**fields))) == []


def test_unusable_handle_is_cleared() -> None:
    """A conversation that cannot be resumed right now has no handle."""
    update = {"session_resumption_update": {"new_handle": "", "resumable": False}}
    assert list(translate(_message(**update))) == [ResumptionHandle(None)]


class _Session:
    """Stands in for the SDK's session."""

    def __init__(self, *turns: list[Any]) -> None:
        """Script the turns; an exception in a turn is raised."""
        self.turns = list(turns)
        self.sent: list[dict[str, Any]] = []
        self.error: Exception | None = None

    async def receive(self) -> AsyncIterator[types.LiveServerMessage]:
        """Yield one turn, as the SDK does."""
        for item in self.turns.pop(0) if self.turns else []:
            if isinstance(item, Exception):
                raise item
            yield item

    async def _record(self, **fields: Any) -> None:
        """Record a call or fail."""
        if self.error is not None:
            raise self.error
        self.sent.append(fields)

    send_realtime_input = _record
    send_tool_response = _record
    send_client_content = _record


class _Client:
    """Stands in for ``genai.Client``; it is also its ``aio.live`` manager."""

    def __init__(self, session: _Session, error: Exception | None = None) -> None:
        """Return ``session`` or raise ``error`` when entered."""
        self.session = session
        self.error = error
        self.options: dict[str, Any] = {}
        self.exits = 0
        self.closed: list[str] = []
        self.aio = self
        self.live = self

    def connect(self, **options: Any) -> "_Client":
        """Record the connection options."""
        self.options = options
        return self

    async def aclose(self) -> None:
        """Let go of the async connections."""
        self.closed.append("async")

    def close(self) -> None:
        """Let go of the rest."""
        self.closed.append("sync")

    async def __aenter__(self) -> _Session:
        """Open."""
        if self.error is not None:
            raise self.error
        return self.session

    async def __aexit__(self, *_details: object) -> None:
        """Close."""
        self.exits += 1


def _provider(client: _Client) -> GeminiProvider:
    """Return a provider that uses a fake client."""
    tool = {"name": "f", "description": "d", "parameters": {"type": "object"}}
    fake: Any = client
    return GeminiProvider(SecretStr(KEY), "m", "be brief", [tool], client=fake)


@pytest.mark.asyncio
async def test_closing_the_provider_closes_the_client() -> None:
    """Both halves of Google's client hold connections."""
    client = _Client(_Session())
    await _provider(client).close()
    assert client.closed == ["async", "sync"]


@pytest.mark.asyncio
async def test_connection_uses_the_configured_session() -> None:
    """Model, instruction, functions, transcripts and handle are all passed on."""
    client = _Client(_Session())
    connection = await _provider(client).connect("old")
    await connection.close()
    await connection.close()

    config = client.options["config"]
    assert client.options["model"] == "m"
    assert config.system_instruction == "be brief"
    assert config.session_resumption.handle == "old"
    assert config.input_audio_transcription is not None
    assert config.tools[0].function_declarations[0].name == "f"
    assert client.exits == 1


@pytest.mark.asyncio
async def test_sending() -> None:
    """Audio has its format, and an answer names its call."""
    session = _Session()
    connection = await _provider(_Client(session)).connect(None)
    await connection.send_audio(b"pcm")
    await connection.end_audio()
    await connection.send_tool_response(ToolCall("1", "f"), {"ok": True})

    audio, end, answer = session.sent
    assert (audio["audio"].data, audio["audio"].mime_type) == (
        b"pcm",
        "audio/pcm;rate=16000",
    )
    assert end == {"audio_stream_end": True}
    response = answer["function_responses"]
    assert (response.id, response.name, response.response) == ("1", "f", {"ok": True})


@pytest.mark.asyncio
async def test_events_continue_over_turns_until_the_connection_closes() -> None:
    """The SDK stops after each turn; the connection does not."""
    done = _message(server_content={"turn_complete": True})
    connection = await _provider(_Client(_Session([done], [done, done]))).connect(None)

    events: list[VoiceEvent] = [event async for event in connection.events()]
    assert events == [TurnComplete()] * 3


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("text", "words", "retryable"),
    [
        ("1011 None. Your prepayment credits are depleted.", "no credit", False),
        ("429 RESOURCE_EXHAUSTED", "no credit", False),
        ("400 API key not valid", "API key", False),
        ("1008 models/x is not found", "unavailable", False),
        ("1006 abnormal closure", "connection", True),
    ],
)
@pytest.mark.parametrize("where", ["connect", "receive", "send"])
async def test_errors_are_safe_and_classified(
    text: str, words: str, retryable: bool, where: str, caplog: pytest.LogCaptureFixture
) -> None:
    """The key and provider text never appear; only hopeful errors are retried."""
    original = RuntimeError(f"{text} {KEY}")
    session = _Session([original])
    client = _Client(session, original if where == "connect" else None)
    with pytest.raises(ProviderError, match=words) as raised:
        connection = await _provider(client).connect(None)
        if where == "receive":
            async for _event in connection.events():
                pass
        session.error = original
        await connection.send_audio(b"")

    assert raised.value.retryable is retryable
    assert raised.value.__cause__ is None
    assert KEY not in str(raised.value) + caplog.text


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error", [OSError("host not found"), PermissionError("permission denied")]
)
async def test_network_trouble_is_always_retried(error: OSError) -> None:
    """Dodgy Wi-Fi must not be reported as a missing model or a bad key."""
    with pytest.raises(ProviderError, match="connection") as raised:
        await _provider(_Client(_Session([]), error)).connect(None)

    assert raised.value.retryable


@pytest.mark.asyncio
async def test_sending_a_picture() -> None:
    """It goes out as one JPEG frame, and errors stay safe."""
    session = _Session([])
    connection = await _provider(_Client(session, None)).connect(None)
    await connection.send_picture(b"jpeg")
    blob = session.sent[-1]["video"]
    assert (blob.data, blob.mime_type) == (b"jpeg", "image/jpeg")
    session.error = RuntimeError(KEY)
    with pytest.raises(ProviderError) as raised:
        await connection.send_picture(b"jpeg")
    assert KEY not in str(raised.value)


@pytest.mark.asyncio
async def test_sending_a_note() -> None:
    """A live update goes out via send_client_content, and errors stay safe."""
    session = _Session([])
    connection = await _provider(_Client(session, None)).connect(None)
    await connection.send_note("Job finished.")
    sent = session.sent[-1]
    assert sent["turn_complete"] is True
    assert sent["turns"].parts[0].text == "Job finished."
    session.error = RuntimeError(KEY)
    with pytest.raises(ProviderError) as raised:
        await connection.send_note("Job finished.")
    assert KEY not in str(raised.value)


def test_token_counts_are_sorted_by_price() -> None:
    """Unexplained tokens count as audio, the dearest kind."""
    usage = {
        "prompt_token_count": 100,
        "prompt_tokens_details": [
            {"modality": "TEXT", "token_count": 60},
            {"modality": "IMAGE", "token_count": 10},
        ],
        "response_token_count": 50,
        "response_tokens_details": [{"modality": "TEXT", "token_count": 20}],
        "thoughts_token_count": 5,
        "tool_use_prompt_token_count": 7,
    }
    assert list(translate(_message(usage_metadata=usage))) == [
        TokensUsed(text_in=67, audio_in=30, image_in=10, text_out=25, audio_out=30)
    ]
    assert list(translate(_message(usage_metadata={}))) == [TokensUsed()]
