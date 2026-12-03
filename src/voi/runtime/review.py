"""The signature desk: nothing Claude changed reaches your project without a yes.

A yes can come from four places: a button in the review window, your voice as understood
by this Mac, the terminal, or an arrangement you made earlier for one project. The voice
model is not on the list. It can open the window and read out the summary, and that is
all. It has no function for saying yes.

Every yes names one change set and its fingerprint, and works once.

Requirements: R09.2, R09.3, R10.4, R12.2, R13.1, R14.2; ADR-42.
"""

import asyncio
import json
import logging
from collections.abc import Callable, Collection, Sequence
from typing import Any, Final, Protocol
from uuid import UUID

from voi.execution import changes
from voi.security import engine
from voi.security import models as security_models

__all__ = ["Reviewer", "Window"]

_log = logging.getLogger(__name__)

_MOST_TEXT: Final[int] = 150_000
"""Most characters of a diff in the window. The terminal shows the rest."""

_MOST_FILES: Final[int] = 60
_MOST_LINE: Final[int] = 2_000
_MOST_HEAD: Final[int] = 50_000
_NOT_FITTING: Final[str] = "Not everything fits here. See: voi changes"
_NOT_ALLOWED: Final[str] = (
    "not allowed: the emergency stop is active, or the folder is not one of your places"
)


class Window(Protocol):
    """What draws the review. Normally the Swift app."""

    async def show_review(self, head: dict[str, Any], text: str) -> bool:
        """Show a review, or return ``False`` if nobody can."""
        ...


class Reviewer:
    """Asks the permission engine and then lets the change store do its work."""

    def __init__(
        self,
        store: changes.ChangeStore,
        permissions: Callable[[], engine.PermissionEngine],
        places: Sequence[str],
        *,
        arranged: Callable[[], Collection[str]] = tuple,
        arrange: Callable[[str, bool], None] = lambda _folder, _on: None,
        show: Callable[[str], None] = lambda _text: None,
    ) -> None:
        """Collect the parts.

        - ``store``: keeps the changes and is the only code that applies them.
        - ``permissions``: returns the permission engine.
        - ``places``: where files may be changed at all.
        - ``arranged``: reads the folders with a standing approval, fresh each time, so
          that taking one back works at once.
        - ``arrange``: saves or removes a standing approval.
        - ``show``: prints one line.
        """
        self._store = store
        self._permissions = permissions
        self._places = places
        self._arranged = arranged
        self._arrange = arrange
        self._show = show
        self._open: tuple[UUID, str] | None = None
        self._can_hear = True
        self._window_lock = asyncio.Lock()
        self._jobs: set[asyncio.Task[None]] = set()
        self.window: Window | None = None
        self.was_quiet: Callable[[float, float], bool] = lambda _began, _ended: False
        """Whether Voi was silent around a moment, given as seconds ago. If nobody
        knows, the answer is no, because Voi's own voice must never approve anything."""

    # ------------------------------------------------------------------
    # Saying yes and no
    # ------------------------------------------------------------------

    async def apply(
        self, change_id: UUID, digest: str, by: security_models.Approval
    ) -> changes.ChangeSet:
        """Apply exactly these changes. Raises ``ChangeError`` if that cannot be."""
        await self._allow(change_id, by)
        return await asyncio.to_thread(self._store.apply, change_id, digest)

    async def undo(
        self, change_id: UUID, by: security_models.Approval
    ) -> changes.ChangeSet:
        """Put the old files back. Raises ``ChangeError`` if that cannot be."""
        await self._allow(change_id, by)
        return await asyncio.to_thread(self._store.undo, change_id)

    async def discard(self, change_id: UUID) -> None:
        """Throw changes away. That touches no project, so it is always allowed."""
        await asyncio.to_thread(self._store.discard, change_id)

    async def _allow(self, change_id: UUID, by: security_models.Approval) -> None:
        """Ask the permission engine about the folder."""
        found, _ = await asyncio.to_thread(self._store.get, change_id)
        if not await self._permissions().may_change(found.folder, self._places, by):
            raise changes.ChangeError(_NOT_ALLOWED)

    async def settle(self, found: changes.ChangeSet) -> bool:
        """Apply fresh changes by standing approval, if there is one and all is calm.

        Returns whether they are applied now. If not, they simply wait for you.
        """
        try:
            arranged = await asyncio.to_thread(self._arranged)
            if found.folder not in arranged or not found.is_calm:
                return False
            await self.apply(found.id, found.digest, security_models.Approval.STANDING)
        except changes.ChangeError as error:
            self._show(f"Not applied automatically: {error}.")
            return False
        except Exception as error:
            _log.error("standing approval failed: %s", type(error).__name__)
            return False
        self._show(f"Applied automatically: {found.title}. Undo: voi undo")
        return True

    async def state_of(self, change_id: UUID) -> str | None:
        """Return the state of a change set now, or ``None`` if there is none."""
        try:
            return (await asyncio.to_thread(self._store.get, change_id))[1].value
        except changes.ChangeError:
            return None

    # ------------------------------------------------------------------
    # The window
    # ------------------------------------------------------------------

    async def open(self, change_id: UUID | None = None) -> dict[str, Any]:
        """Show one change set, or the newest one that waits, and return the facts."""
        if change_id is None:
            recent = await asyncio.to_thread(self._store.recent)
            waiting = [
                found.id
                for found, state in recent
                if state is changes.ChangeState.WAITING
            ]
            # Nothing waits? Then the last one, for an undo.
            ids = waiting or [found.id for found, _ in recent]
            if not ids:
                return {"error": "There are no changes yet."}
            change_id = ids[0]
        try:
            found, state = await asyncio.to_thread(self._store.get, change_id)
            text, complete = await asyncio.to_thread(
                changes.diff_of, self._store, found
            )
        except changes.ChangeError as error:
            return {"error": f"The changes cannot be shown: {error}."}
        async with self._window_lock:
            shown = await self._present(found, state, text, complete)
        return {
            "title": found.title,
            "state": state.value,
            "facts_from_voi": changes.facts_about(found),
            "files": [change.path for change in found.files[:20]],
            "window_is_open": shown,
        }

    async def _present(
        self,
        found: changes.ChangeSet,
        state: changes.ChangeState,
        text: str,
        complete: bool,
        note: str = "",
    ) -> bool:
        """Fill the window. From then on it may ask about this change set only."""
        if self.window is None:
            return False
        lines = [line[:_MOST_LINE] for line in text.split("\n")]
        short = "\n".join(lines)
        arranged = await asyncio.to_thread(self._arranged)
        warnings = changes.warnings_about(found)
        paths = [changes.visible(change.path) for change in found.files]
        complete = (
            complete
            and short == text
            and len(short) <= _MOST_TEXT
            and len(found.files) <= _MOST_FILES
            and len(warnings) <= 8
            and all(len(path) <= 200 for path in paths)
        )
        if not complete:
            warnings = (*warnings, _NOT_FITTING)
        head = {
            "id": str(found.id),
            "digest": found.digest,
            "title": changes.visible(found.title),
            "folder": changes.visible(found.folder),
            "state": state.value,
            "verdict": changes.visible(found.tests)[:500],
            "passed": found.tests_passed,
            "warnings": [changes.visible(line)[:300] for line in warnings][:8],
            "files": [
                {
                    "path": path[:200],
                    "kind": change.kind.value,
                    "added": change.added,
                    "removed": change.removed,
                }
                for change, path in zip(found.files[:_MOST_FILES], paths, strict=False)
            ],
            "total": len(found.files),
            "always": found.folder in arranged,
            "can_hear": complete,
            "note": changes.visible(note)[:500],
        }
        if _shorten(head):
            complete = False
        # Set before sending, because a fast finger can answer before we are back.
        self._open = (found.id, found.digest)
        self._can_hear = complete
        shown = await self.window.show_review(head, short[:_MOST_TEXT])
        if not shown:
            self._open = None
        return shown

    def hear(
        self,
        action: str,
        change_id: str,
        digest: str,
        spoken: tuple[float, float] | None,
    ) -> None:
        """Take a wish from the window. Returns at once; the work follows.

        ``spoken`` is ``None`` for a button. For speech it says how many seconds ago the
        phrase began and ended. Whether it counts is decided right here, because a
        moment later the seconds would be wrong.
        """
        counts = spoken is None or (self._can_hear and self.was_quiet(*spoken))
        job = asyncio.create_task(
            self._hear(action, change_id, digest, spoken is not None, counts)
        )
        self._jobs.add(job)
        job.add_done_callback(self._jobs.discard)

    async def finish(self) -> None:
        """Let work that has begun come to its end. Half an apply helps nobody."""
        await asyncio.gather(*self._jobs, return_exceptions=True)

    async def _hear(
        self, action: str, change_id: str, digest: str, voice: bool, counts: bool
    ) -> None:
        """Do what the window asked, if it is about what the window shows."""
        async with self._window_lock:
            if self._open is None or (change_id, digest) != (
                str(self._open[0]),
                self._open[1],
            ):
                return
            if action == "close":
                self._open = None
                return
            which = self._open[0]
            if not counts:
                # Shown again, because the window waits for a result after each answer.
                note = "A spoken answer did not count. Use the buttons."
                self._show(note)
                await self._show_again(which, note)
                return
            channel = (
                security_models.Approval.VOICE
                if voice
                else security_models.Approval.BUTTON
            )
            try:
                note = await self._do(action, which, digest, channel)
            except changes.ChangeError as error:
                note = f"Not done: {error}."
            except Exception as error:
                _log.error("a review action failed: %s", type(error).__name__)
                note = "That did not work."
            if not note:
                return
            self._show(note)
            await self._show_again(which, note)

    async def _show_again(self, which: UUID, note: str) -> None:
        """Show the truth from the store, not what was hoped for."""
        try:
            found, state = await asyncio.to_thread(self._store.get, which)
            text, complete = await asyncio.to_thread(
                changes.diff_of, self._store, found
            )
        except changes.ChangeError:
            return
        if self._open is not None and self._open[0] == which:
            await self._present(found, state, text, complete, note)

    async def _do(
        self, action: str, which: UUID, digest: str, by: security_models.Approval
    ) -> str:
        """Carry out one action and return what to say, or nothing if unknown."""
        match action:
            case "apply":
                found = await self.apply(which, digest, by)
                return f"Applied: {found.title}."
            case "undo":
                found = await self.undo(which, by)
                return f"Undone: {found.title}."
            case "discard":
                await self.discard(which)
                return "Discarded. Your project was never touched."
            case "always" | "ask" if by is security_models.Approval.BUTTON:
                found, _ = await asyncio.to_thread(self._store.get, which)
                on = action == "always"
                if not await self._permissions().may_arrange(
                    found.folder, self._places, on=on
                ):
                    raise changes.ChangeError(_NOT_ALLOWED)
                await asyncio.to_thread(self._arrange, found.folder, on)
                return (
                    "From now on, tested and unsuspicious changes in this project are"
                    " applied at once."
                    if on
                    else "Voi asks about every change in this project again."
                )
            case _:
                return ""


def _shorten(head: dict[str, Any]) -> bool:
    """Cut the file list until the message fits. Returns whether anything was cut.

    Then speech does not count, because the user cannot see what a yes would cover.
    """
    cut = False
    while (
        len(json.dumps(head, ensure_ascii=False).encode("utf-8", "replace"))
        > _MOST_HEAD
        and head["files"]
    ):
        head["files"] = head["files"][: len(head["files"]) // 2]
        cut = True
    if cut:
        head["can_hear"] = False
        if _NOT_FITTING not in head["warnings"]:
            head["warnings"] = [*head["warnings"][:7], _NOT_FITTING]
    return cut
