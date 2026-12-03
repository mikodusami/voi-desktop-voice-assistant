"""Answers the terminal's questions for the Voi that is running.

It only offers what you can do at the keyboard anyway: look, mute, cancel and stop.

Requirements: R05.3, R06.1, R14.1, R14.3; ADR-45.
"""

from collections.abc import Callable, Mapping
from typing import Any, Final
from uuid import UUID

from voi.conversation import tools
from voi.runtime import foreground

__all__ = ["Switchboard"]

_UNKNOWN: Final[Mapping[str, Any]] = {"error": "This Voi does not know that command."}


class Switchboard:
    """Connects each question with whoever can answer it."""

    def __init__(
        self,
        stage: foreground.Foreground,
        tasks: tools.TaskTools,
        stop: Callable[[], None],
    ) -> None:
        """Remember the conversation, the jobs and how to end Voi."""
        self._stage = stage
        self._tasks = tasks
        self._stop = stop

    async def handle(self, question: dict[str, Any]) -> dict[str, Any]:
        """Answer one question. Anything unknown is refused."""
        match question.get("type"):
            case "status":
                return dict(self._stage.status())
            case "mute":
                return await self._stage.mute(True)
            case "unmute":
                return await self._stage.mute(False)
            case "stop":
                self._stop()
                return {"ok": True}
            case "cancel_all":
                return await self._cancel(None)
            case "cancel":
                try:
                    return await self._cancel(UUID(str(question.get("task"))))
                except ValueError:
                    return dict(_UNKNOWN)
            case _:
                return dict(_UNKNOWN)

    async def _cancel(self, task_id: UUID | None) -> dict[str, Any]:
        """Cancel one job or all, and say what was decided.

        "Accepted" means that stopping has begun, not that everything has stopped.
        """
        result = await self._tasks.stop_job(task_id)
        return {
            "ok": result.accepted,
            "reason": result.reason,
            "status": result.status.value if result.status else None,
            "affected": len(result.affected),
        }
