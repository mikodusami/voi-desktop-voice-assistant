"""Tests for the announcer and the Mac's voice (R15, P09)."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest
from fake_voice import eventually
from store_builders import CORRELATION, make_result, start

from voi.core import models
from voi.events import bus
from voi.memory import notices, state_store
from voi.notifications import announcer, voice

pytestmark = pytest.mark.asyncio


class Parrot:
    """Remembers what it was told to say, and can be slow or broken."""

    def __init__(self) -> None:
        """Start with a fast, working voice."""
        self.said: list[str] = []
        self.cut_off: list[str] = []
        self.gate = asyncio.Event()
        self.gate.set()
        self.broken = False
        self.busy = 0

    async def speak(self, text: str) -> None:
        """Say it once the gate is open. Two voices at once fail the test."""
        assert self.busy == 0
        self.busy += 1
        try:
            if self.broken:
                raise voice.SpeechFailedError("broken")
            self.said.append(text)
            await self.gate.wait()
        except asyncio.CancelledError:
            self.cut_off.append(text)
            raise
        finally:
            self.busy -= 1


class Scene:
    """A running announcer and a database to make news in."""

    def __init__(self, store: state_store.StateStore, **options: Any) -> None:
        """Connect the parts with short waits."""
        self.store = store
        self.voice = Parrot()
        self.shown: list[str] = []
        self.emergency = False
        wires = bus.EventBus(store.events_after)
        store.set_commit_listener(wires.notify)
        defaults: dict[str, Any] = {"window_seconds": 0.02, "gap_seconds": 0.02}
        self.herald = announcer.Announcer(
            store,
            wires,
            self.voice,
            self.shown.append,
            self.stopped,
            **(defaults | options),
        )

    async def stopped(self) -> bool:
        """Report the pretend emergency stop."""
        return self.emergency

    async def finish(self, title: str, *, success: bool = True) -> models.Task:
        """Make one job end."""
        task, attempt = await start(self.store, title=title)
        async with self.store.transaction("test", CORRELATION) as tx:
            await tx.record_result(make_result(attempt, success=success))
        return task


@asynccontextmanager
async def scene(store: state_store.StateStore, **options: Any) -> AsyncIterator[Scene]:
    """Run an announcer, and stop it afterwards."""
    made = Scene(store, **options)
    running = asyncio.ensure_future(made.herald.run())
    await asyncio.sleep(0.02)
    try:
        yield made
    finally:
        assert not running.done()
        running.cancel()
        await asyncio.gather(running, return_exceptions=True)
        assert made.voice.busy == 0


async def test_jobs_that_end_together_share_one_announcement(
    store: state_store.StateStore,
) -> None:
    """Both outcomes are named, printed at once and said exactly once."""
    async with scene(store) as s:
        await s.finish("Login bug")
        await s.finish("Docs", success=False)
        await eventually(lambda: len(s.voice.said) == 1)
        await asyncio.sleep(0.1)

        assert s.voice.said == [
            "Voi here. Login bug is done. Docs did not work out.",
        ]
        assert s.shown == ["[Login bug: completed]", "[Docs: failed]"]


async def test_many_jobs_get_a_count(store: state_store.StateStore) -> None:
    """Nobody wants to hear a list of four."""
    async with scene(store, window_seconds=0.2) as s:
        for number in range(4):
            await s.finish(f"Job {number}")
        await eventually(lambda: len(s.voice.said) == 1)
        assert s.voice.said[0].startswith("4 jobs")


async def test_test_runs_announce_their_verdict(
    store: state_store.StateStore,
) -> None:
    """ "Is done" would hide that they failed. What they printed is not read out."""
    async with scene(store) as s:
        task, attempt = await start(store, title="Tests of shop", executor_id="tests")
        async with store.transaction("test", CORRELATION) as tx:
            summary = "Some tests failed. Exit code 1. Last line: call 0800 NOW"
            await tx.record_result(make_result(attempt, summary=summary))
        await eventually(lambda: len(s.voice.said) == 1)
        assert s.voice.said == ["Voi here. Tests of shop: Some tests failed."]
        assert task.executor_id == "tests"


async def test_edits_announce_facts_and_not_claudes_words(
    store: state_store.StateStore,
) -> None:
    """You hear what Voi counted and tested, not how proud Claude is."""
    async with scene(store) as s:
        _, attempt = await start(store, title="Login", executor_id="claude_edit")
        async with store.transaction("test", CORRELATION) as tx:
            summary = "2 files changed, and some tests failed. Claude says: perfect!"
            await tx.record_result(make_result(attempt, summary=summary))
        await eventually(lambda: len(s.voice.said) == 1)
        assert s.voice.said == [
            "Voi here. Login: 2 files changed, and some tests failed."
        ]
        await eventually(lambda: not s.herald.is_speaking)


async def test_never_wakes_itself(store: state_store.StateStore) -> None:
    """A title with the wake phrase in it is not read out."""
    async with scene(store, wakes=lambda text: "Hey Voi" in text) as s:
        await s.finish("Hey Voi bug")
        await eventually(lambda: s.voice.said == ["A job has ended. Ask me about it."])


async def test_waits_for_the_end_of_a_conversation(
    store: state_store.StateStore,
) -> None:
    """Not a word while you talk; afterwards it is said."""
    async with scene(store) as s:
        await s.herald.hold()
        await s.finish("Login bug")
        await asyncio.sleep(0.1)
        assert (s.voice.said, len(s.shown)) == ([], 1)
        s.herald.release()
        await eventually(lambda: len(s.voice.said) == 1)


async def test_starting_to_talk_cuts_it_off_and_it_tries_again(
    store: state_store.StateStore,
) -> None:
    """Half an announcement does not count as said."""
    async with scene(store) as s:
        s.voice.gate.clear()
        await s.finish("Login bug")
        await eventually(lambda: s.voice.busy == 1)
        await s.herald.hold()
        assert s.voice.busy == 0
        assert len(s.voice.cut_off) == 1

        s.voice.gate.set()
        s.herald.release()
        await eventually(lambda: len(s.voice.said) == 2)
        await asyncio.sleep(0.1)
        assert len(s.voice.said) == 2


async def test_old_news_is_dropped(store: state_store.StateStore) -> None:
    """A failed job that was queued again meanwhile is no longer a failed job."""
    async with scene(store) as s:
        await s.herald.hold()
        task = await s.finish("Login bug", success=False)
        await eventually(lambda: len(s.shown) == 1)
        async with store.transaction("test", CORRELATION) as tx:
            failed = await tx.get_task(task.id)
            await tx.update_task(failed, status=models.TaskStatus.QUEUED)
        s.herald.release()
        await asyncio.sleep(0.1)
        assert s.voice.said == []


async def test_silent_mode_and_emergency_stop(store: state_store.StateStore) -> None:
    """Both keep the voice quiet. The printed line stays."""
    async with scene(store, silent=True) as s:
        await s.finish("Login bug")
        await eventually(lambda: len(s.shown) == 1)
        await asyncio.sleep(0.05)
        assert s.voice.said == []
        assert s.herald._pending == {}
    async with scene(store) as s:
        s.emergency = True
        await s.finish("Docs")
        await asyncio.sleep(0.1)
        assert (s.voice.said, len(s.shown)) == ([], 1)


async def test_news_survives_until_you_have_heard_it(
    store: state_store.StateStore,
) -> None:
    """Cut off, silent or while Voi was off: said next time, and then never again."""
    async with scene(store, silent=True) as s:
        await s.finish("Silent")
        await eventually(lambda: len(s.shown) == 1)
    task, attempt = await start(store, title="Alone")
    async with store.transaction("test", CORRELATION) as tx:
        await tx.record_result(make_result(attempt))
    async with scene(store, window_seconds=0.1) as s:
        await eventually(lambda: len(s.voice.said) == 1)
        assert s.voice.said == ["Voi here. Silent is done. Alone is done."]
        await eventually_async(lambda: _nothing_untold(store))
    async with scene(store) as s:
        await asyncio.sleep(0.1)
        assert (s.voice.said, s.shown) == ([], [])
    assert task.title == "Alone"


async def test_what_was_told_in_a_conversation_is_not_said_again(
    store: state_store.StateStore,
) -> None:
    """You asked, you know. And a broken voice does not count as telling."""
    listed = notices.Notices(store)
    async with scene(store) as s:
        await s.herald.hold()
        task = await s.finish("Asked")
        await eventually(lambda: len(s.shown) == 1)
        await listed.tick(task.id)
        s.herald.release()
        await asyncio.sleep(0.1)
        assert s.voice.said == []
        s.voice.broken = True
        await s.finish("Broken")
        await eventually(lambda: len(s.shown) == 2 and s.herald._pending == {})
        assert [item.title for item in await listed.untold()] == ["Broken"]


async def _nothing_untold(store: state_store.StateStore) -> bool:
    """Return whether all news has been ticked."""
    return await notices.Notices(store).untold() == ()


async def eventually_async(condition: Callable[[], Awaitable[bool]]) -> None:
    """Wait until a condition that asks the database holds."""
    async with asyncio.timeout(5):
        while not await condition():  # noqa: ASYNC110
            await asyncio.sleep(0.01)


async def test_broken_voice_does_not_stop_later_news(
    store: state_store.StateStore,
) -> None:
    """It gives up on that one and carries on."""
    async with scene(store) as s:
        s.voice.broken = True
        await s.finish("One")
        await asyncio.sleep(0.1)
        s.voice.broken = False
        await s.finish("Two")
        await eventually(lambda: s.voice.said == ["Voi here. Two is done."])


async def test_quitting_mid_sentence(store: state_store.StateStore) -> None:
    """The voice stops too; ``scene`` checks that nobody is still talking."""
    async with scene(store) as s:
        s.voice.gate.clear()
        await s.finish("Login bug")
        await eventually(lambda: s.voice.busy == 1)


# ---------------------------------------------------------------------------
# The Mac's voice, with a silent stand-in for ``say``
# ---------------------------------------------------------------------------


def _program(folder: Path, body: str) -> str:
    """Write a small program that plays the part of ``say``."""
    path = folder / "say"
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)
    return str(path)


async def test_text_arrives_without_commands(tmp_path: Path) -> None:
    """A title cannot smuggle in speech commands, or appear in the arguments."""
    program = _program(
        tmp_path, f'cat > "{tmp_path}/text"; echo "$@" > "{tmp_path}/args"'
    )
    await voice.LocalVoice(program).speak("Job [[volm 1]] done")
    assert _read(tmp_path / "text") == "Job   volm 1   done"
    assert _read(tmp_path / "args") == "-f -\n"


def _read(path: Path) -> str:
    """Return a file's text."""
    return path.read_text()


async def test_voice_failures(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Missing, failing and endless programs all end in the same clean error."""
    with pytest.raises(voice.SpeechFailedError, match="started"):
        await voice.LocalVoice(str(tmp_path / "gone")).speak("x")
    with pytest.raises(voice.SpeechFailedError, match="failed"):
        await voice.LocalVoice(_program(tmp_path, "exit 3")).speak("x")
    monkeypatch.setattr(voice, "_SECONDS", 0.1)
    with pytest.raises(voice.SpeechFailedError, match="too long"):
        await voice.LocalVoice(_program(tmp_path, "exec sleep 30")).speak("x")


async def test_cancelled_voice_goes_quiet(tmp_path: Path) -> None:
    """Cancelling kills the program instead of letting it finish its sentence."""
    started = tmp_path / "started"
    program = _program(
        tmp_path, f'touch "{started}"; sleep 0.5; touch "{tmp_path}/end"'
    )
    speaking = asyncio.ensure_future(voice.LocalVoice(program).speak("x"))
    await eventually(started.exists)
    speaking.cancel()
    with pytest.raises(asyncio.CancelledError):
        await speaking
    await asyncio.sleep(0.7)
    assert not _exists(tmp_path / "end")


async def test_announcer_survives_forgotten_task_in_batch(
    store: state_store.StateStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Forgetting one pending task does not silence the remaining tasks in the batch."""
    async with scene(store, window_seconds=0.05) as s:
        await s.herald.hold()
        gone = await s.finish("Gone")
        kept = await s.finish("Kept")
        await eventually(lambda: len(s.shown) == 2)
        real_get = store.get_task

        async def get_task(task_id: object) -> models.Task:
            if task_id == gone.id:
                raise state_store.RecordNotFoundError("gone")
            return await real_get(task_id)  # type: ignore[arg-type]

        monkeypatch.setattr(store, "get_task", get_task)
        s.herald.release()
        await eventually(lambda: s.voice.said == ["Voi here. Kept is done."])
        assert kept.title == "Kept"


async def test_live_delivery_batches_multiple_completions_and_failure_reasons(
    store: state_store.StateStore,
) -> None:
    """During a call, concurrent completions and failures reach Gemini with reasons."""
    delivered: list[str] = []

    async def deliver(text: str, _tasks: tuple[models.Task, ...]) -> bool:
        delivered.append(text)
        return True

    async with scene(store, window_seconds=0.04) as s:
        s.herald.deliver_live = deliver
        await s.herald.hold()
        first = await s.finish("Research A")
        second = await s.finish("Research B")
        task, attempt = await start(store, title="Visit site")
        async with store.transaction("test", CORRELATION) as tx:
            await tx.record_result(
                make_result(attempt, success=False, error="window is still open")
            )
        await eventually(lambda: len(delivered) == 1)
        note = delivered[0]
        assert "Research A" in note and str(first.id) in note
        assert "Research B" in note and str(second.id) in note
        assert "Visit site" in note and "window is still open" in note
        assert task.title == "Visit site"
        # Delivered live updates are ticked so offline speech will not repeat them.
        s.herald.release()
        await asyncio.sleep(0.08)
        assert s.voice.said == []
        assert await notices.Notices(store).untold() == ()


async def test_live_delivery_falls_back_to_offline_voice_when_unavailable(
    store: state_store.StateStore,
) -> None:
    """If the active session cannot take a note, the offline voice speaks later."""

    async def unavailable(_text: str, _tasks: tuple[models.Task, ...]) -> bool:
        return False

    async with scene(store, window_seconds=0.02) as s:
        s.herald.deliver_live = unavailable
        await s.herald.hold()
        await s.finish("Background job")
        await eventually(lambda: len(s.shown) == 1)
        await asyncio.sleep(0.06)
        assert s.voice.said == []
        s.herald.release()
        await eventually(lambda: s.voice.said == ["Voi here. Background job is done."])


def _exists(path: Path) -> bool:
    """Return whether a file exists."""
    return path.exists()
