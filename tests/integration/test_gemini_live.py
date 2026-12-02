"""F1: a real Gemini Live conversation with generated speech.

Deselected by default because it uses the network, the Keychain and paid API
credit. It uses neither the microphone nor the speaker. Run it with::

    uv run pytest -m real_provider -s

Set ``VOI_TEST_MODEL`` to try another model.
"""

import asyncio
import os
import subprocess
import time
import wave
from pathlib import Path

import pytest
from fake_voice import FakeAudio

from voi.audio.buffers import INPUT_BYTES_PER_SECOND
from voi.runtime.foreground import TOOLS, load_instruction
from voi.security.credentials import read_credential
from voi.voice.gemini import GeminiProvider
from voi.voice.provider import AudioOut, Interrupted, ToolCall, TurnComplete, VoiceEvent
from voi.voice.session import SessionState, VoiceSession

pytestmark = [pytest.mark.real_provider, pytest.mark.macos, pytest.mark.asyncio]


def _speech(folder: Path, text: str) -> bytes:
    """Return generated speech as 16 kHz PCM, followed by a second of silence."""
    path = folder / "speech.wav"
    subprocess.run(  # noqa: S603 (fixed program; text is a test constant)
        ["/usr/bin/say", "-o", str(path), "--data-format=LEI16@16000", "--", text],
        check=True,
    )
    with wave.open(str(path)) as audio:
        speech = bytes(audio.readframes(audio.getnframes()))
    return speech + bytes(INPUT_BYTES_PER_SECOND)


async def test_answer_interruption_and_tool_call(tmp_path: Path) -> None:
    """The model answers aloud, stops when interrupted and calls a function."""
    seen: list[tuple[float, VoiceEvent | SessionState]] = []
    calls: list[str] = []

    async def handle(call: ToolCall) -> dict[str, object]:
        """Record the call."""
        calls.append(call.name)
        return {"tasks": []}

    audio = FakeAudio()
    session = VoiceSession(
        GeminiProvider(
            read_credential("GEMINI_API_KEY"),
            os.environ.get("VOI_TEST_MODEL", "gemini-3.8-live"),
            load_instruction(),
            TOOLS,
        ),
        audio,
        handle,
        on_event=lambda event: seen.append((time.perf_counter(), event)),
    )

    async def say(text: str) -> float:
        """Send speech at its natural pace and return when the words ended."""
        data = await asyncio.to_thread(_speech, tmp_path, text)
        ended = 0.0
        for start in range(0, len(data), 640):
            audio.speak(data=data[start : start + 640].ljust(640, b"\0"))
            await asyncio.sleep(0.02)
            if start <= len(data) - INPUT_BYTES_PER_SECOND:
                ended = time.perf_counter()
        return ended

    async def wait_for(kind: type, since: float) -> float:
        """Return when an event of ``kind`` first arrived after ``since``."""
        async with asyncio.timeout(20):
            while True:
                for moment, event in seen:
                    if moment >= since and isinstance(event, kind):
                        return moment
                if running.done():
                    await running
                await asyncio.sleep(0.01)

    running = asyncio.ensure_future(session.run())
    try:
        await asyncio.sleep(0)
        ended = await say("Hello. Please count slowly from one to thirty.")
        answered = await wait_for(AudioOut, 0.0)
        print(f"answer began {answered - ended:.2f} s after the speech ended")
        began = time.perf_counter()
        await say("Stop. Please list my tasks.")
        interrupted = await wait_for(Interrupted, began)
        print(f"interrupted {interrupted - began:.2f} s after speech began")
        await wait_for(TurnComplete, interrupted)
        assert calls == ["list_tasks"]
    finally:
        session.end()
        await asyncio.gather(running, return_exceptions=True)
