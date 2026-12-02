"""Tests for the voice demo in ``experiments/voice_demo``.

Utterances are text, so no microphone or speaker is used. The task engine and
database are real; the work is simulated.
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from demo import DemoAssistant, SimulatedExecutor

from voi.config import OrchestrationSettings
from voi.core.models import TaskStatus
from voi.events.bus import EventBus
from voi.memory.state_store import StateStore
from voi.orchestration.executor import ExecutorPolicy
from voi.orchestration.orchestrator import Orchestrator
from voi.security.engine import PermissionEngine

pytestmark = pytest.mark.asyncio


@asynccontextmanager
async def _demo(
    store: StateStore, seconds: float = 60
) -> AsyncIterator[tuple[DemoAssistant, list[str]]]:
    """Yield an assistant and the list of sentences it has spoken."""
    spoken: list[str] = []

    async def speak(text: str) -> None:
        """Record a sentence."""
        spoken.append(text)

    bus = EventBus(store.events_after)
    store.set_commit_listener(bus.notify)
    orchestrator = Orchestrator(
        store,
        {"simulated": ExecutorPolicy(SimulatedExecutor(seconds))},
        "simulated",
        OrchestrationSettings(),
        PermissionEngine(store),
        grace_seconds=0.2,
        force_seconds=0.2,
    )
    assistant = DemoAssistant(orchestrator, bus, "Hey Voi", speak)
    announcer = asyncio.ensure_future(assistant.announce())
    try:
        yield assistant, spoken
    finally:
        announcer.cancel()
        await asyncio.gather(announcer, return_exceptions=True)
        await orchestrator.shutdown()


async def _until_spoken(spoken: list[str], text: str) -> None:
    """Wait until a sentence containing ``text`` has been spoken."""
    async with asyncio.timeout(5):
        while not any(text in line for line in spoken):  # noqa: ASYNC110
            await asyncio.sleep(0.001)


async def test_request_runs_and_completion_is_announced(store: StateStore) -> None:
    """A request starts a task, and the end is announced as simulated."""
    async with _demo(store, seconds=0.01) as (assistant, spoken):
        await assistant.hear("Hey boy, research speech models.")
        await _until_spoken(spoken, "finished")

    assert spoken[0] == "Started: research speech models."
    assert spoken[1] == "The simulated task, research speech models, has finished."
    (task,) = await store.list_tasks()
    assert task.status is TaskStatus.COMPLETED


async def test_speech_without_wake_phrase_is_ignored(store: StateStore) -> None:
    """Nothing is created, and nothing is said."""
    async with _demo(store) as (assistant, spoken):
        await assistant.hear("Research speech models")

    assert spoken == []
    assert await store.list_tasks() == ()


async def test_wake_phrase_alone_waits_for_the_next_utterance(
    store: StateStore,
) -> None:
    """The command may follow after a pause, once."""
    async with _demo(store) as (assistant, spoken):
        await assistant.hear("Hey Voi")
        await assistant.hear("Compare databases")
        await assistant.hear("Compare editors")

    assert spoken == ["Yes?", "Started: compare databases."]


async def test_own_voice_is_not_a_command(store: StateStore) -> None:
    """Without headphones the microphone hears "Yes?"; Voi must keep waiting."""
    async with _demo(store) as (assistant, spoken):
        await assistant.hear("Hey Voi")
        await assistant.hear("Yes.")
        await assistant.hear("Compare databases")

    assert spoken == ["Yes?", "Started: compare databases."]


async def test_thinking_aloud_creates_nothing(store: StateStore) -> None:
    """Only an explicit request starts work (R04.2)."""
    async with _demo(store) as (assistant, spoken):
        await assistant.hear("Hey Voi, maybe we should use Redis some day")

    assert "did not start" in spoken[0]
    assert await store.list_tasks() == ()


async def test_fourth_task_is_reported_as_queued(store: StateStore) -> None:
    """The reply is honest about what is running and what waits."""
    async with _demo(store) as (assistant, spoken):
        for topic in ("one", "two", "three", "four"):
            await assistant.hear(f"Hey Voi, research {topic}")
        await assistant.hear("Hey Voi, what's the status?")

    assert spoken[3] == "Queued: research four."
    assert spoken[4].startswith("3 running, 1 queued.")


async def test_cancel_by_name_is_exact_or_asks(store: StateStore) -> None:
    """One match is cancelled; several or none lead to a question (R04.3)."""
    async with _demo(store) as (assistant, spoken):
        await assistant.hear("Hey Voi, research red cars")
        await assistant.hear("Hey Voi, research red bikes")
        await assistant.hear("Hey Voi, cancel red")
        await assistant.hear("Hey Voi, cancel boats")
        assert "Which one" in spoken[2]
        assert "no unfinished task" in spoken[3]
        await assistant.hear("Hey Voi, cancel the bikes")
        await _until_spoken(spoken, "red bikes, was cancelled")

    cancelled = await store.list_tasks({TaskStatus.CANCELLED})
    assert [task.title for task in cancelled] == ["research red bikes"]


async def test_cancel_everything(store: StateStore) -> None:
    """Every unfinished task is cancelled."""
    async with _demo(store) as (assistant, spoken):
        await assistant.hear("Hey Voi, research one")
        await assistant.hear("Hey Voi, research two")
        await assistant.hear("Hey Voi, stop everything")
        await _until_spoken(spoken, "two, was cancelled")
        await _until_spoken(spoken, "one, was cancelled")

    assert len(await store.list_tasks({TaskStatus.CANCELLED})) == 2


async def test_actually_redirects_the_only_task(store: StateStore) -> None:
    """A correction restarts the task with the new instruction."""
    async with _demo(store) as (assistant, spoken):
        await assistant.hear("Hey Voi, research speech models")
        await assistant.hear("Hey Voi, actually only open source ones")
        await _until_spoken(spoken, "Restarted")
        (task,) = await store.list_tasks()

    assert (task.revision, task.constraints) == (2, ("only open source ones",))


async def test_actually_with_several_tasks_asks(store: StateStore) -> None:
    """A correction is never applied to a guess (R04.3)."""
    async with _demo(store) as (assistant, spoken):
        await assistant.hear("Hey Voi, research one")
        await assistant.hear("Hey Voi, research two")
        await assistant.hear("Hey Voi, actually make it short")

    assert "Which one" in spoken[-1]
    assert {task.revision for task in await store.list_tasks()} == {1}
