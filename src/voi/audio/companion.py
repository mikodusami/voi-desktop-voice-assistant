"""Uses the Swift app's microphone if it is there, and the ordinary one if not.

Why not always the ordinary one? Because the app already heard the words right after
"Hey Voi", and opening a second microphone would miss them.

Requirements: R01.2, R17.7.
"""

import logging
from collections.abc import Callable

from voi.audio import backend
from voi.ipc import companion

__all__ = ["CompanionAudio"]

_log = logging.getLogger(__name__)


class CompanionAudio:
    """An ``AudioBackend`` with two microphones and one speaker."""

    def __init__(
        self,
        line: companion.Companion,
        usual: backend.AudioBackend,
        wanted: Callable[[], bool] = lambda: True,
    ) -> None:
        """Remember the line to the app, the usual hardware, and when to use the app.

        ``wanted`` says whether wake listening is on now. Without it, the app's
        microphone is left alone, so macOS never has to ask about it.
        """
        self._line = line
        self._usual = usual
        self._wanted = wanted

    def start_capture(self, push: Callable[[bytes], None]) -> None:
        """Listen through the app, or through the usual microphone without it."""
        self.stop_capture()

        def lost() -> None:
            """The app vanished mid-sentence. Carry on with the usual microphone."""
            try:
                self._usual.start_capture(push)
            except backend.AudioUnavailableError:
                _log.error("no microphone is left")

        if not (self._wanted() and self._line.start_capture(push, lost)):
            self._usual.start_capture(push)

    def stop_capture(self) -> None:
        """Stop both. One of them is always already stopped."""
        self._line.stop_capture()
        self._usual.stop_capture()

    def start_playback(self, pull: Callable[[int], bytes]) -> None:
        """Play through the usual speaker."""
        self._usual.start_playback(pull)

    def stop_playback(self) -> None:
        """Stop the usual speaker."""
        self._usual.stop_playback()
