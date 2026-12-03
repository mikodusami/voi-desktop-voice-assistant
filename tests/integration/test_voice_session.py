"""Tests for :mod:`voi.voice.session` with fake audio and provider.

:requirements: R01.3, R02, R03; properties P07 and P08.
"""

import asyncio
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from typing import Any

import pytest
from fake_voice import FRAME, FakeAudio, FakeConnection, FakeProvider, eventually

from voi.audio import backend
from voi.voice import provider as voice_provider
from voi.voice import session as voice_session

pytestmark = pytest.mark.asyncio

LOST = voice_provider.ProviderError("lost", retryable=True)


class Talk:
    """A running session with its fakes."""

    def __init__(
        self, *failures: voice_provider.ProviderError | None, **limits: Any
    ) -> None:
        """Create a session with short limits."""
        self.audio = FakeAudio()
        self.provider = FakeProvider(*failures)
        self.handled: list[voice_provider.ToolCall] = []
        self.tool_gate = asyncio.Event()
        self.tool_gate.set()
        self.events: list[voice_provider.VoiceEvent | voice_session.SessionState] = []
        defaults: dict[str, Any] = {
            "retry_delays": (0.01, 0.01, 0.01),
            "idle": 5.0,
            "tool": 1.0,
        }
        self.session = voice_session.VoiceSession(
            self.provider,
            self.audio,
            self.handle,
            limits=voice_session.SessionLimits(**(defaults | limits)),
            on_event=self.events.append,
        )
        self.running: asyncio.Task[voice_session.EndReason]

    async def handle(self, call: voice_provider.ToolCall) -> Mapping[str, Any]:
        """Record a tool call and answer once allowed."""
        self.handled.append(call)
        await self.tool_gate.wait()
        if call.name == "broken":
            raise RuntimeError("secret-in-message")
        return {"ok": call.id}

    @property
    def line(self) -> FakeConnection:
        """The newest connection."""
        return self.provider.connections[-1]

    async def connected(self, count: int = 1) -> None:
        """Wait for the ``count``-th connection."""
        await eventually(lambda: len(self.provider.connections) == count)

    async def result(self) -> voice_session.EndReason:
        """Wait for the session to end."""
        async with asyncio.timeout(5):
            return await self.running


@asynccontextmanager
async def talk(
    *failures: voice_provider.ProviderError | None, **limits: Any
) -> AsyncIterator[Talk]:
    """Yield a running session and end it afterwards."""
    made = Talk(*failures, **limits)
    made.running = asyncio.ensure_future(made.session.run())
    try:
        await asyncio.sleep(0)
        yield made
    finally:
        made.session.end()
        await asyncio.gather(made.running, return_exceptions=True)
    assert made.audio.push is None
    assert made.audio.pull is None
    assert all(line.closed for line in made.provider.connections)


# ---------------------------------------------------------------------------
# Audio both ways (R02.1, R02.2)
# ---------------------------------------------------------------------------


async def test_speech_goes_out_and_answers_come_back() -> None:
    """Audio flows in both directions over several turns."""
    async with talk() as t:
        await t.connected()
        for turn in (b"aaaa", b"bbbb"):
            t.audio.speak()
            t.line.emit(
                voice_provider.InputText("hi"),
                voice_provider.AudioOut(turn),
                voice_provider.TurnComplete(),
            )
            await eventually(lambda: t.session._playback.is_playing)
            assert t.audio.pull is not None
            assert t.audio.pull(4) == turn
        await eventually(lambda: t.line.audio == [FRAME, FRAME])


async def test_speech_while_connecting_is_kept() -> None:
    """Words spoken right after activation arrive first, in order (R01.2)."""
    async with talk(live_audio=0.02) as t:
        t.provider.gate.clear()
        for number in range(20):
            t.audio.speak(data=bytes([number]) * 640)
        t.provider.gate.set()
        await t.connected()
        await eventually(lambda: len(t.line.audio) == 20)

        assert [frame[0] for frame in t.line.audio] == list(range(20))


async def test_speech_during_the_backlog_is_kept() -> None:
    """The stricter live limit applies only once the backlog has been sent."""
    async with talk(live_audio=0.02) as t:

        def keep_talking() -> None:
            """Deliver another frame while the backlog is being sent."""
            if len(t.line.audio) <= 10:
                t.audio.speak()

        t.provider.gate.clear()
        t.provider.on_audio = keep_talking
        t.audio.speak(10)
        t.provider.gate.set()
        await t.connected()
        await eventually(lambda: len(t.line.audio) >= 20)
        assert not t.session._input_incomplete


async def test_interruption_silences_at_once() -> None:
    """Old speech stops, and the new answer in the same batch is played."""
    async with talk() as t:
        await t.connected()
        t.line.emit(voice_provider.AudioOut(b"old" * 1000))
        await eventually(lambda: t.session._playback.is_playing)
        t.line.emit(voice_provider.Interrupted(), voice_provider.AudioOut(b"new!"))
        await eventually(lambda: len(t.session._playback._data) == 4)

        assert t.audio.pull is not None
        assert t.audio.pull(6) == b"new!\0\0"


# ---------------------------------------------------------------------------
# Mute (R01.3, P08)
# ---------------------------------------------------------------------------


async def test_mute_closes_the_microphone_until_unmuted() -> None:
    """Nothing is captured or sent while muted; waiting audio is discarded."""
    async with talk() as t:
        await t.connected()
        t.audio.speak()
        await eventually(lambda: len(t.line.audio) == 1)
        push = t.audio.push
        assert push is not None
        push(FRAME)
        await t.session.mute()
        await t.session.mute()
        push(FRAME)  # A late callback from the driver's thread.
        await asyncio.sleep(0.02)

        assert t.audio.push is None
        assert len(t.line.audio) == 1
        assert t.line.ended_audio == 1

        t.session.unmute()
        t.audio.speak()
        await eventually(lambda: len(t.line.audio) == 2)


async def test_words_before_muting_are_never_sent_later() -> None:
    """Unmuting quickly must not release what muting withheld."""
    async with talk() as t:
        t.provider.gate.clear()
        t.audio.speak(data=b"a" * 640)
        await t.session.mute()
        t.session.unmute()
        t.audio.speak(data=b"b" * 640)
        t.provider.gate.set()
        await t.connected()
        await eventually(lambda: t.line.audio != [])

        assert t.line.audio == [b"b" * 640]


async def test_mute_survives_reconnection() -> None:
    """A dropped connection must not reopen the microphone."""
    async with talk() as t:
        await t.connected()
        await t.session.mute()
        t.line.emit(voice_provider.TurnComplete(), None)
        await t.connected(2)
        await asyncio.sleep(0.02)

        assert t.audio.push is None
        assert t.session.is_muted


async def test_unmute_failure_stays_muted() -> None:
    """If the microphone cannot be opened, the session does not claim it is."""
    async with talk() as t:
        await t.connected()
        await t.session.mute()
        t.audio.broken = "microphone"
        with pytest.raises(backend.AudioUnavailableError):
            t.session.unmute()
        assert t.session.is_muted


# ---------------------------------------------------------------------------
# Lost audio (R03.2)
# ---------------------------------------------------------------------------


async def test_instruction_with_lost_audio_is_not_executed() -> None:
    """After an overflow nothing is done until the next complete turn."""
    async with talk(connecting_audio=0.02) as t:
        t.provider.gate.clear()
        t.audio.speak(5)  # Room for one frame only.
        t.provider.gate.set()
        await t.connected()
        await eventually(lambda: len(t.line.audio) == 1)
        t.line.emit(voice_provider.ToolCall("1", "delete_everything"))
        await eventually(lambda: len(t.line.responses) == 1)
        assert "lost" in t.line.responses[0][1]["error"]
        assert t.handled == []

        t.line.emit(voice_provider.TurnComplete(), voice_provider.ToolCall("2", "list"))
        await eventually(lambda: len(t.line.responses) == 2)
        assert [call.id for call in t.handled] == ["2"]


async def test_audio_lost_while_sending_is_stuck_blocks_tools(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A jammed network hides the loss from the sender, but not from the bouncer."""
    async with talk(live_audio=0.02) as t:
        await t.connected()
        jam = asyncio.Event()
        stuck = asyncio.Event()

        async def send(_frame: bytes) -> None:
            """Get stuck until the jam clears."""
            stuck.set()
            await jam.wait()

        monkeypatch.setattr(t.line, "send_audio", send)
        t.audio.speak()
        await stuck.wait()
        t.audio.speak(5)  # Room for one frame only.
        t.line.emit(voice_provider.ToolCall("1", "delete_everything"))
        await eventually(lambda: len(t.line.responses) == 1)
        jam.set()

        assert "lost" in t.line.responses[0][1]["error"]
        assert t.handled == []


async def test_lost_audio_does_not_hide_an_earlier_answer() -> None:
    """A call that already ran gets its real answer, not "nothing was done"."""
    async with talk() as t:
        await t.connected()
        t.line.emit(voice_provider.ToolCall("1", "create"))
        await eventually(lambda: len(t.line.responses) == 1)
        t.session._input_incomplete = True
        t.line.emit(voice_provider.ToolCall("1", "create"))
        await eventually(lambda: len(t.line.responses) == 2)

        assert t.line.responses == [("1", {"ok": "1"})] * 2
        assert len(t.handled) == 1


# ---------------------------------------------------------------------------
# Tool calls
# ---------------------------------------------------------------------------


async def test_slow_tool_does_not_block_the_conversation() -> None:
    """Audio keeps arriving while a handler works."""
    async with talk() as t:
        await t.connected()
        t.tool_gate.clear()
        t.line.emit(
            voice_provider.ToolCall("1", "slow"), voice_provider.AudioOut(b"still here")
        )
        await eventually(lambda: t.session._playback.is_playing)
        assert t.line.responses == []
        t.tool_gate.set()
        await eventually(lambda: t.line.responses == [("1", {"ok": "1"})])


async def test_redelivered_call_is_answered_without_repeating_it() -> None:
    """The same call after a reconnection gets the recorded answer."""
    async with talk() as t:
        await t.connected()
        t.line.emit(voice_provider.ToolCall("1", "create"))
        await eventually(lambda: len(t.line.responses) == 1)
        t.line.emit(None)
        await t.connected(2)
        t.line.emit(voice_provider.ToolCall("1", "create"))
        await eventually(lambda: t.line.responses == [("1", {"ok": "1"})])

        assert len(t.handled) == 1


async def test_answer_is_not_sent_to_another_connection() -> None:
    """A call from a lost connection is finished but not answered elsewhere."""
    async with talk() as t:
        await t.connected()
        t.tool_gate.clear()
        t.line.emit(voice_provider.ToolCall("1", "create"))
        await eventually(lambda: len(t.handled) == 1)
        t.line.emit(None)
        await t.connected(2)
        t.tool_gate.set()
        await asyncio.sleep(0.02)

        assert [line.responses for line in t.provider.connections] == [[], []]


async def test_cancelled_call_is_not_answered_but_not_undone() -> None:
    """Cancelling the wait leaves a handler that has started to finish."""
    async with talk() as t:
        await t.connected()
        t.tool_gate.clear()
        t.line.emit(voice_provider.ToolCall("1", "create"))
        await eventually(lambda: len(t.handled) == 1)
        t.line.emit(voice_provider.ToolCallCancelled(("1", "unknown")))
        await eventually(lambda: t.session._calls == {})
        t.tool_gate.set()
        await eventually(lambda: t.session._answers["1"].done())

        assert t.line.responses == []
        assert t.session._answers["1"].result() == {"ok": "1"}


@pytest.mark.parametrize("name", ["broken", "stuck"])
async def test_failing_tool_is_an_error_answer(
    name: str, caplog: pytest.LogCaptureFixture
) -> None:
    """An exception or a timeout becomes a refusal without details."""
    async with talk(tool=0.02) as t:
        await t.connected()
        if name == "stuck":
            t.tool_gate.clear()
        t.line.emit(voice_provider.ToolCall("1", name))
        await eventually(lambda: len(t.line.responses) == 1)

        assert "failed" in t.line.responses[0][1]["error"]
        assert "secret-in-message" not in caplog.text + str(t.line.responses)


async def test_flood_of_calls_is_bounded() -> None:
    """Only a few handlers run at once. The others hear "no" instead of nothing."""
    async with talk() as t:
        await t.connected()
        t.tool_gate.clear()
        t.line.emit(
            *(voice_provider.ToolCall(str(number), "x") for number in range(50))
        )
        t.line.emit(voice_provider.TurnComplete())
        await eventually(lambda: voice_provider.TurnComplete() in t.events)

        assert len(t.session._calls) == 8
        await eventually(lambda: len(t.line.responses) == 42)
        assert all("Too many" in answer["error"] for _, answer in t.line.responses)
        assert len(t.handled) == 8
        t.tool_gate.set()


async def test_begun_requests_finish_before_the_session_is_over() -> None:
    """Otherwise the database could be closed under a half-saved request."""
    async with talk() as t:
        await t.connected()
        t.tool_gate.clear()
        t.line.emit(voice_provider.ToolCall("1", "x"))
        await eventually(lambda: len(t.handled) == 1)
        t.session.end()
        await eventually(lambda: t.events[-1] is voice_session.SessionState.CLOSED)
        await asyncio.sleep(0.01)
        assert not t.running.done()
        t.tool_gate.set()
        assert await t.result() is voice_session.EndReason.REQUESTED


async def test_end_of_audio_never_overtakes_the_next_words() -> None:
    """Mute, unmute at once, talk: "the microphone is closed" must come first."""
    async with talk() as t:
        await t.connected()
        order: list[str] = []
        gate = asyncio.Event()

        async def slow_end() -> None:
            """Take a while to say that the microphone is closed."""
            await gate.wait()
            order.append("closed")

        t.line.end_audio = slow_end  # type: ignore[method-assign]
        t.line.on_audio = lambda: order.append("words")
        muting = asyncio.ensure_future(t.session.mute())
        await asyncio.sleep(0)
        t.session.unmute()
        t.audio.speak()
        await asyncio.sleep(0.01)
        assert order == []
        gate.set()
        await muting
        await eventually(lambda: order == ["closed", "words"])


# ---------------------------------------------------------------------------
# Connection loss (R03.1)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("loss", [None, LOST], ids=["closed", "error"])
async def test_reconnects_with_the_latest_handle(
    loss: voice_provider.ProviderError | None,
) -> None:
    """The conversation is resumed, and speech in between is kept."""
    async with talk() as t:
        await t.connected()
        t.line.emit(
            voice_provider.ResumptionHandle("a"),
            voice_provider.ResumptionHandle("b"),
            voice_provider.GoingAway(),
            loss,
        )
        await eventually(lambda: t.provider.connections[0].closed)
        t.audio.speak()
        await t.connected(2)
        await eventually(lambda: t.line.audio == [FRAME])

        assert t.provider.handles == [None, "b"]


async def test_bad_handle_falls_back_to_a_fresh_session() -> None:
    """A handle that fails once is not tried again."""
    async with talk(None, LOST) as t:
        await t.connected()
        t.line.emit(voice_provider.ResumptionHandle("a"), None)
        await t.connected(2)

        assert t.provider.handles == [None, "a", None]


async def test_gives_up_after_three_retries() -> None:
    """Recovery is bounded, and the result says what happened."""
    async with talk(LOST, LOST, LOST, LOST, LOST) as t:
        assert await t.result() is voice_session.EndReason.CONNECTION_LOST
        assert len(t.provider.handles) == 4


async def test_successful_connection_resets_the_retry_count() -> None:
    """Occasional drops in a long conversation do not add up."""
    async with talk() as t:
        for number in range(1, 8):
            await t.connected(number)
            t.line.emit(voice_provider.TurnComplete(), None)
        await t.connected(8)
        assert not t.running.done()


async def test_connection_that_never_delivers_counts_as_failure() -> None:
    """Connecting and dropping at once is not progress."""
    async with talk() as t:
        for number in range(1, 5):
            await t.connected(number)
            t.line.emit(None)
        assert await t.result() is voice_session.EndReason.CONNECTION_LOST


async def test_connecting_has_a_time_limit() -> None:
    """A provider that never answers is given up on."""
    async with talk(connect=0.01) as t:
        t.provider.gate.clear()
        assert await t.result() is voice_session.EndReason.CONNECTION_LOST


@pytest.mark.parametrize("when", ["connecting", "connected"])
async def test_permanent_refusal_is_reported_immediately(when: str) -> None:
    """Retrying cannot fix an empty account, so the reason is raised at once."""
    refusal = voice_provider.ProviderError("no credit", retryable=False)
    async with talk(*([refusal] if when == "connecting" else [])) as t:
        if when == "connected":
            await t.connected()
            t.line.emit(refusal)
        with pytest.raises(voice_provider.ProviderError, match="no credit"):
            await t.result()
        assert len(t.provider.handles) == 1


async def test_lost_connection_discards_old_speech() -> None:
    """The rest of an answer is dropped at once, not after reconnecting."""
    async with talk(retry_delays=(60.0,)) as t:
        await t.connected()
        t.line.emit(voice_provider.AudioOut(b"x" * 10_000))
        await eventually(lambda: t.session._playback.is_playing)
        t.line.emit(None)
        await eventually(lambda: t.line.closed)
        assert not t.session._playback.is_playing


# ---------------------------------------------------------------------------
# Ending (R02.3)
# ---------------------------------------------------------------------------


async def test_idle_session_closes() -> None:
    """Silence ends the session."""
    async with talk(idle=0.03) as t:
        assert await t.result() is voice_session.EndReason.IDLE


async def test_redialling_is_not_your_silence() -> None:
    """A dead line is reported as a dead line, even if redialling takes a while."""
    lost = [LOST] * 4
    async with talk(*lost, idle=0.05, retry_delays=(0.05, 0.05, 0.05)) as t:
        assert await t.result() is voice_session.EndReason.CONNECTION_LOST


async def test_flapping_line_still_goes_idle() -> None:
    """A line that keeps coming back for a moment cannot hold a session open forever."""
    async with talk(idle=0.05, connect=0.01, retry_delays=(0.001,)) as t:

        async def flap() -> None:
            """Say something meaningless and hang up, again and again."""
            while not t.running.done():
                for line in t.provider.connections:
                    line.emit(voice_provider.ResumptionHandle("a"), None)
                await asyncio.sleep(0.005)

        flapping = asyncio.ensure_future(flap())
        assert await t.result() is voice_session.EndReason.IDLE
        await flapping


async def test_activity_postpones_the_idle_limit() -> None:
    """Speech being played and running tools keep the session open."""
    async with talk(idle=0.05) as t:
        await t.connected()
        t.line.emit(voice_provider.AudioOut(b"x" * 100))
        await asyncio.sleep(0.15)
        assert not t.running.done()
        t.tool_gate.clear()
        t.line.emit(voice_provider.ToolCall("1", "slow"), voice_provider.Interrupted())
        await asyncio.sleep(0.15)
        assert not t.running.done()
        t.tool_gate.set()
        assert await t.result() is voice_session.EndReason.IDLE


async def test_ending_while_connecting_or_waiting() -> None:
    """The user can always stop, whatever the network does."""
    async with talk() as t:
        t.provider.gate.clear()
        t.session.end()
        assert await t.result() is voice_session.EndReason.REQUESTED
    async with talk(LOST, retry_delays=(60.0,)) as t:
        await eventually(lambda: voice_session.SessionState.CONNECTING in t.events)
        await asyncio.sleep(0.01)
        t.session.end()
        assert await t.result() is voice_session.EndReason.REQUESTED


@pytest.mark.parametrize("broken", ["microphone", "speaker"])
async def test_missing_hardware_is_reported_and_released(broken: str) -> None:
    """Nothing is connected, and whatever did open is closed."""
    audio, provider = FakeAudio(broken=broken), FakeProvider()
    handler = Talk().handle
    with pytest.raises(backend.AudioUnavailableError, match=broken):
        await voice_session.VoiceSession(provider, audio, handler).run()

    assert (audio.push, audio.pull, provider.handles) == (None, None, [])


async def test_cancelling_the_session_closes_everything() -> None:
    """Cancellation releases the microphone and the connection."""
    async with talk() as t:
        await t.connected()
        t.running.cancel()
        with pytest.raises(asyncio.CancelledError):
            await t.running
        assert t.audio.push is None
        assert t.line.closed


async def test_ended_before_run_never_opens_hardware_or_network() -> None:
    """Ending a session before run() starts never opens the mic, speaker or line."""
    audio, provider = FakeAudio(), FakeProvider()
    session = voice_session.VoiceSession(provider, audio, Talk().handle)
    session.end()
    assert await session.run() is voice_session.EndReason.REQUESTED
    assert (audio.push, audio.pull, provider.handles) == (None, None, [])


async def test_unmute_during_mute_does_not_send_stale_end_audio() -> None:
    """Unmuting while mute() waits on the send lock suppresses stale end_audio()."""
    async with talk() as t:
        await t.connected()
        gate = asyncio.Event()
        sending = asyncio.Event()

        async def slow_audio(frame: bytes) -> None:
            sending.set()
            await gate.wait()
            t.line.audio.append(frame)

        ended_audio = 0

        async def count_end_audio() -> None:
            nonlocal ended_audio
            ended_audio += 1

        t.line.send_audio = slow_audio  # type: ignore[method-assign]
        t.line.end_audio = count_end_audio  # type: ignore[method-assign]
        t.audio.speak()
        await sending.wait()
        muting = asyncio.ensure_future(t.session.mute())
        await asyncio.sleep(0)
        t.session.unmute()
        gate.set()
        await muting
        assert ended_audio == 0


async def test_reconnect_clears_input_incomplete() -> None:
    """Audio lost before a dropped turn does not poison tool calls after reconnect."""
    async with talk() as t:
        await t.connected()
        t.session._input_incomplete = True
        t.line.emit(None)
        await t.connected(2)
        assert not t.session._input_incomplete
