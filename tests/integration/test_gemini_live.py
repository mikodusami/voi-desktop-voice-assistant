"""F1: a real Gemini Live conversation with generated speech.

Deselected by default because it uses the network, the Keychain and paid API
credit. It uses neither the microphone nor the speaker. Run it with::

    VOI_SPEND_MONEY=yes uv run pytest -m real_provider -s

Set ``VOI_TEST_MODEL`` to try another model.
"""

import asyncio
import os
import subprocess
import time
import wave
from collections import deque
from pathlib import Path

import pytest
from fake_voice import FakeAudio

from voi.runtime.foreground import TOOLS, load_instruction
from voi.security.credentials import read_credential
from voi.voice.gemini import GeminiProvider
from voi.voice.provider import AudioOut, Interrupted, ToolCall, TurnComplete, VoiceEvent
from voi.voice.session import SessionState, VoiceSession

pytestmark = [pytest.mark.real_provider, pytest.mark.macos, pytest.mark.asyncio]


def _speech(folder: Path, text: str) -> bytes:
    """Return generated speech as 16 kHz PCM."""
    path = folder / "speech.wav"
    subprocess.run(  # noqa: S603 (fixed program; text is a test constant)
        ["/usr/bin/say", "-o", str(path), "--data-format=LEI16@16000", "--", text],
        check=True,
    )
    with wave.open(str(path)) as audio:
        speech = bytes(audio.readframes(audio.getnframes()))
    return speech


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

    words: deque[bytes] = deque()

    async def microphone() -> None:
        """Stream without pause, as a real microphone does.

        Gemini needs the silence after the words to notice that they ended.
        """
        while True:
            audio.speak(data=words.popleft() if words else bytes(640))
            await asyncio.sleep(0.02)

    async def say(text: str) -> float:
        """Speak and return when the words ended."""
        data = await asyncio.to_thread(_speech, tmp_path, text)
        words.extend(
            data[start : start + 640].ljust(640, b"\0")
            for start in range(0, len(data), 640)
        )
        while words:  # noqa: ASYNC110
            await asyncio.sleep(0.005)
        return time.perf_counter()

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
    await asyncio.sleep(0)
    talking = asyncio.ensure_future(microphone())
    try:
        ended = await say("Hello. Please count slowly from one to thirty.")
        answered = await wait_for(AudioOut, 0.0)
        print(f"answer began {answered - ended:.2f} s after the speech ended")
        began = time.perf_counter()
        await say("Stop. Please list my tasks.")
        interrupted = await wait_for(Interrupted, began)
        print(f"interrupted {interrupted - began:.2f} s after speech began")
        # The interrupted answer also ends with a TurnComplete, so wait for the call.
        called = await wait_for(ToolCall, interrupted)
        await wait_for(AudioOut, called)
        await wait_for(TurnComplete, called)
        assert calls == ["list_tasks"]
    finally:
        talking.cancel()
        session.end()
        await asyncio.gather(running, return_exceptions=True)
