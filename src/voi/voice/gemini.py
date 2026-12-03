"""Gemini Live as a :class:`voi.voice.provider.VoiceProvider`.

This is the only module that imports the Google SDK.

:requirements: R02, R03; ADR-06, ADR-07.
"""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Iterator, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from typing import Any, Final

from google import genai
from google.genai import types
from google.genai.live import AsyncSession
from pydantic import SecretStr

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
    VoiceConnection,
    VoiceEvent,
)

__all__ = ["GeminiConnection", "GeminiProvider", "ToolDeclaration", "translate"]

_log = logging.getLogger(__name__)

ToolDeclaration = Mapping[str, Any]
"""A function's ``name``, ``description`` and JSON-schema ``parameters``."""

_AUDIO_TYPE: Final[str] = "audio/pcm;rate=16000"

_REFUSALS: Final[tuple[tuple[tuple[str, ...], str], ...]] = (
    (
        ("credits", "billing", "quota", "resource_exhausted"),
        "Gemini refused: the account has no credit or quota left",
    ),
    (
        ("api key", "api_key", "unauthenticated", "permission"),
        "Gemini refused: the API key is invalid or lacks access",
    ),
    (("not found", "not supported"), "Gemini refused: the voice model is unavailable"),
)
"""Errors that reconnecting cannot fix, recognised by words in their text."""


def _safe_error(error: Exception) -> ProviderError:
    """Translate any SDK or network error into one that is safe to show.

    :param error: The original error, whose text may contain request details.
    :returns: A provider error with a fixed message.
    """
    _log.warning("Gemini error: %s", type(error).__name__)
    # An OSError is the network sulking, not Gemini saying no, whatever its text
    # says. "Host not found" is not "model not found".
    text = "" if isinstance(error, OSError) else str(error).lower()
    for words, message in _REFUSALS:
        if any(word in text for word in words):
            return ProviderError(message, retryable=False)
    return ProviderError("the connection to Gemini failed", retryable=True)


def translate(message: types.LiveServerMessage) -> Iterator[VoiceEvent]:
    """Yield every event in one server message, which may hold several.

    An interruption comes before any audio, so that audio in the same message
    belongs to the new answer. The end of a turn comes last.

    :param message: The server message.
    :yields: Provider-independent events.
    """
    update = message.session_resumption_update
    if update is not None:
        yield ResumptionHandle(update.new_handle if update.resumable else None)
    if message.go_away is not None:
        yield GoingAway()
    content = message.server_content
    if content is not None:
        if content.interrupted:
            yield Interrupted()
        if content.input_transcription and content.input_transcription.text:
            yield InputText(content.input_transcription.text)
        if content.output_transcription and content.output_transcription.text:
            yield OutputText(content.output_transcription.text)
        for part in (content.model_turn.parts if content.model_turn else None) or ():
            blob = part.inline_data
            if blob and blob.data and (blob.mime_type or "").startswith("audio/pcm"):
                yield AudioOut(blob.data)
    if message.tool_call_cancellation is not None:
        yield ToolCallCancelled(tuple(message.tool_call_cancellation.ids or ()))
    if message.tool_call is not None:
        for call in message.tool_call.function_calls or ():
            if call.id and call.name:
                yield ToolCall(call.id, call.name, call.args or {})
    if message.usage_metadata is not None:
        yield _tokens(message.usage_metadata)
    if content is not None and content.turn_complete:
        yield TurnComplete()


def _tokens(usage: types.UsageMetadata) -> TokensUsed:
    """Sort Google's token counts by kind, because the kinds have different prices.

    Without details, what went in counts as audio and what came out too. That is the
    dearest kind, so the estimate is not too low.
    """

    def count(details: list[types.ModalityTokenCount] | None, kind: str) -> int:
        """Add up one kind."""
        return sum(
            item.token_count or 0
            for item in details or ()
            if item.modality is not None and item.modality.value == kind
        )

    read, wrote = usage.prompt_tokens_details, usage.response_tokens_details
    text_in, image_in = count(read, "TEXT"), count(read, "IMAGE")
    text_out = count(wrote, "TEXT")
    extra = (usage.tool_use_prompt_token_count or 0, usage.thoughts_token_count or 0)
    return TokensUsed(
        text_in=text_in + extra[0],
        image_in=image_in,
        audio_in=max(0, (usage.prompt_token_count or 0) - text_in - image_in),
        text_out=text_out + extra[1],
        audio_out=max(0, (usage.response_token_count or 0) - text_out),
    )


class GeminiConnection:
    """One open Gemini Live session."""

    def __init__(
        self,
        session: AsyncSession,
        manager: AbstractAsyncContextManager[AsyncSession],
    ) -> None:
        """Wrap an entered SDK session.

        :param session: The SDK session.
        :param manager: The context manager that closes it.
        """
        self._session = session
        self._manager: AbstractAsyncContextManager[AsyncSession] | None = manager

    async def send_audio(self, frame: bytes) -> None:
        """Send microphone audio."""
        try:
            await self._session.send_realtime_input(
                audio=types.Blob(data=frame, mime_type=_AUDIO_TYPE)
            )
        except Exception as error:
            raise _safe_error(error) from None

    async def send_picture(self, jpeg: bytes) -> None:
        """Show Gemini one picture. The library calls it video, with a single frame."""
        try:
            await self._session.send_realtime_input(
                video=types.Blob(data=jpeg, mime_type="image/jpeg")
            )
        except Exception as error:
            raise _safe_error(error) from None

    async def send_note(self, text: str) -> None:
        """Send a short text update from Voi during an active conversation."""
        try:
            await self._session.send_client_content(
                turns=types.Content(role="user", parts=[types.Part(text=text)]),
                turn_complete=True,
            )
        except Exception as error:
            raise _safe_error(error) from None

    async def end_audio(self) -> None:
        """Say that the microphone has been closed for now."""
        try:
            await self._session.send_realtime_input(audio_stream_end=True)
        except Exception as error:
            raise _safe_error(error) from None

    async def send_tool_response(
        self, call: ToolCall, response: Mapping[str, Any]
    ) -> None:
        """Answer a tool call."""
        try:
            await self._session.send_tool_response(
                function_responses=types.FunctionResponse(
                    id=call.id, name=call.name, response=dict(response)
                )
            )
        except Exception as error:
            raise _safe_error(error) from None

    async def events(self) -> AsyncIterator[VoiceEvent]:
        """Yield events from every turn until the connection ends.

        The SDK's ``receive`` covers one turn only. One that yields nothing
        means that the connection has closed.
        """
        try:
            received = True
            while received:
                received = False
                async for message in self._session.receive():
                    received = True
                    for event in translate(message):
                        yield event
        except Exception as error:
            raise _safe_error(error) from None

    async def close(self) -> None:
        """Close the session."""
        manager, self._manager = self._manager, None
        if manager is not None:
            await manager.__aexit__(None, None, None)


class GeminiProvider:
    """Opens Gemini Live sessions with Voi's instruction and functions."""

    def __init__(
        self,
        api_key: SecretStr,
        model: str,
        instruction: str,
        tools: Sequence[ToolDeclaration] = (),
        *,
        client: genai.Client | None = None,
    ) -> None:
        """Configure a provider. Nothing is sent yet.

        :param api_key: The key, from the Keychain.
        :param model: ``voice.model`` from the configuration.
        :param instruction: The system instruction.
        :param tools: The functions offered to the model.
        :param client: Replaces the real client in tests.
        """
        self._client = client or genai.Client(
            api_key=api_key.get_secret_value(),
            http_options=types.HttpOptions(api_version="v1beta"),
        )
        self._model = model
        self._instruction = instruction
        self._tools = [
            types.Tool(
                function_declarations=[
                    types.FunctionDeclaration(
                        name=tool["name"],
                        description=tool["description"],
                        parameters_json_schema=tool["parameters"],
                    )
                    for tool in tools
                ]
            )
        ]

    async def close(self) -> None:
        """Let go of the client's connections. After this, the provider is done."""
        with contextlib.suppress(Exception):
            await self._client.aio.aclose()
            self._client.close()

    async def connect(self, handle: str | None) -> VoiceConnection:
        """Open a session (see :class:`voi.voice.provider.VoiceProvider`)."""
        config = types.LiveConnectConfig(
            response_modalities=[types.Modality.AUDIO],
            system_instruction=self._instruction,
            input_audio_transcription=types.AudioTranscriptionConfig(),
            output_audio_transcription=types.AudioTranscriptionConfig(),
            session_resumption=types.SessionResumptionConfig(handle=handle),
            context_window_compression=types.ContextWindowCompressionConfig(
                sliding_window=types.SlidingWindow()
            ),
            tools=list(self._tools),
        )
        manager = self._client.aio.live.connect(model=self._model, config=config)
        try:
            session = await manager.__aenter__()
        except asyncio.CancelledError:
            raise
        except Exception as error:
            raise _safe_error(error) from None
        return GeminiConnection(session, manager)
