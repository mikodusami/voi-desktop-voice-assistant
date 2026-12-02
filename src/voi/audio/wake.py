"""Recognition of the wake phrase in locally transcribed speech.

This is pure text matching. The audio that produced the text must have been
transcribed on the device (R01.1).

:requirements: R01.2; ADR-22.
"""

import re
from typing import Final

__all__ = ["WakePhrase"]

_WORD: Final[re.Pattern[str]] = re.compile(r"[^\W_]+(?:['\u2019][^\W_]+)*")

_HEARD_AS: Final[dict[str, frozenset[str]]] = {"voi": frozenset({"voy", "boy"})}
"""Words that Apple's recogniser writes instead of a wake word (D-035)."""


class WakePhrase:
    """A configurable phrase, normally ``audio.wake_word``.

    Matching ignores case and punctuation and needs the words in order with
    nothing between them. Known mishearings count as the word itself.
    """

    def __init__(self, phrase: str) -> None:
        """Prepare a phrase.

        :param phrase: The phrase to listen for, such as ``"Hey Voi"``.
        :raises ValueError: If it contains no words, which would always match.
        """
        words = _WORD.findall(phrase.lower())
        if not words:
            raise ValueError("the wake phrase contains no words")
        self._accepted = [{word} | _HEARD_AS.get(word, frozenset()) for word in words]

    @property
    def words(self) -> list[list[str]]:
        """The phrase word by word, each with its accepted mishearings."""
        return [sorted(accepted) for accepted in self._accepted]

    def command_in(self, heard: str) -> str | None:
        """Return what follows the first wake phrase in ``heard``.

        :param heard: Transcribed speech.
        :returns: The text after the phrase, which is empty if nothing
            followed, or ``None`` if the phrase was not spoken.
        """
        words = list(_WORD.finditer(heard))
        size = len(self._accepted)
        for first in range(len(words) - size + 1):
            candidate = words[first : first + size]
            if all(
                word.group().lower() in accepted
                for word, accepted in zip(candidate, self._accepted, strict=True)
            ):
                return heard[candidate[-1].end() :].lstrip(" ,.!?;:-\t\n").rstrip()
        return None
