"""Finds a spot for Voi's window without getting in your way.

When Voi shows you its work, its window has to go somewhere. Picture a colleague pulling
up a chair: they sit beside you if there is room, at the empty desk next door if there
is one, and otherwise they stand quietly behind you until you turn round.

So, in this order:

1. **Beside** the window you are working in, in the biggest gap on the same display,
   if a usable window fits there.
2. **Another display**, if one has room.
3. **Behind** your window, exactly its size, so it is hidden until you look.

Only the window you are working in is protected. Other windows on the screen are in the
background, and Voi's window may cover them, as any new window would.

All rectangles use top-left coordinates, the ones window positions use on macOS: x grows
to the right, y grows downwards, and (0, 0) is the top-left corner of the main display.
Displays left of or above the main one have negative coordinates.

This file only does arithmetic. It moves nothing and asks macOS nothing.

Requirements: R17 (never takes focus), R18 (the browser works in its own space).
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

__all__ = ["Placement", "Rect", "Side", "Size", "Where", "place"]


@dataclass(frozen=True)
class Size:
    """A width and a height, both above zero."""

    width: float
    height: float

    def __post_init__(self) -> None:
        """Refuse sizes of zero, below zero, or not a real number."""
        for number in (self.width, self.height):
            # "not above zero" is also true for NaN, which compares false with anything.
            if not math.isfinite(number) or not number > 0:
                raise ValueError(f"a window size needs room both ways, not {self}")


@dataclass(frozen=True)
class Rect:
    """A rectangle on the screen, in top-left coordinates.

    Width and height may be zero (a rectangle with no room in it), never below zero.
    """

    x: float
    y: float
    width: float
    height: float

    def __post_init__(self) -> None:
        """Refuse negative sizes and anything that is not a real number."""
        numbers = (self.x, self.y, self.width, self.height)
        if not all(math.isfinite(number) for number in numbers):
            raise ValueError(f"a rectangle needs real numbers, not {self}")
        if self.width < 0 or self.height < 0:
            raise ValueError(f"a rectangle cannot be smaller than nothing: {self}")

    @property
    def right(self) -> float:
        """Where the rectangle ends on the right."""
        return self.x + self.width

    @property
    def bottom(self) -> float:
        """Where the rectangle ends at the bottom."""
        return self.y + self.height

    @property
    def area(self) -> float:
        """How much room is inside."""
        return self.width * self.height

    def overlap(self, other: "Rect") -> float:
        """How much area the two rectangles share. Touching edges share nothing."""
        wide = min(self.right, other.right) - max(self.x, other.x)
        high = min(self.bottom, other.bottom) - max(self.y, other.y)
        return max(0.0, wide) * max(0.0, high)

    def contains(self, other: "Rect") -> bool:
        """Whether ``other`` lies completely inside this rectangle, edges included."""
        return (
            other.x >= self.x
            and other.y >= self.y
            and other.right <= self.right
            and other.bottom <= self.bottom
        )

    def fits(self, size: Size) -> bool:
        """Whether a window of ``size`` fits inside."""
        return self.width >= size.width and self.height >= size.height

    def pixels(self) -> tuple[int, int, int, int]:
        """Whole pixels for a window position: left, top, width, height.

        The edges are rounded inwards, so the result never sticks out of this rectangle.
        """
        left, top = math.ceil(self.x), math.ceil(self.y)
        return (
            left,
            top,
            max(0, math.floor(self.right) - left),
            max(0, math.floor(self.bottom) - top),
        )


class Where(StrEnum):
    """Which of the three kinds of spot was found."""

    BESIDE = "beside"
    OTHER_DISPLAY = "other display"
    BEHIND = "behind"


class Side(StrEnum):
    """Which side of your window a spot beside it is on."""

    RIGHT = "right"
    LEFT = "left"
    BELOW = "below"
    ABOVE = "above"


@dataclass(frozen=True)
class Placement:
    """Where Voi's window should go.

    ``side`` is set only for a spot beside your window. Without a window of yours, a
    spot on the empty display counts as beside, with no side.
    """

    where: Where
    frame: Rect
    side: Side | None = None


GAP: float = 8.0
"""Space left between your window and Voi's, so the two do not look glued together."""


def place(
    displays: Sequence[Rect],
    front: Rect | None,
    wanted: Size,
    smallest: Size,
) -> Placement:
    """Choose a spot for a window of size ``wanted``.

    ``displays`` are the usable areas of the displays (without the menu bar and Dock),
    the main display first. ``front`` is the window you are working in, or ``None`` if
    there is none; a window that overlaps no display counts as none. Beside you or on
    another display, the window is never bigger than ``wanted``, and the spot is only
    taken if at least ``smallest`` fits there. Behind you, it is exactly the part of
    your window that is on your display, so it is hidden; without a window of yours,
    it is the top left of the main display, at most ``wanted``.

    Your display is the one your window overlaps most, or the first one if it overlaps
    none. The gap that holds the biggest window wins; on equal windows the order is
    right, left, below, above, because reading side by side is most natural. Of the
    other displays, the one with the biggest window wins, the first on equal ones.

    Raises ``ValueError`` if there are no displays, or ``smallest`` is bigger than
    ``wanted`` in either direction.
    """
    if not displays:
        raise ValueError("there is no display to put a window on")
    if smallest.width > wanted.width or smallest.height > wanted.height:
        raise ValueError(f"the smallest window {smallest} is bigger than {wanted}")
    mine = _your_display(displays, front)
    if mine is None:
        front, mine = None, 0
    home = displays[mine]
    beside = _best_spot(home, front, wanted, smallest)
    if beside is not None:
        return Placement(Where.BESIDE, *beside)
    elsewhere: tuple[Rect, Side | None] | None = None
    for number, display in enumerate(displays):
        if number == mine:
            continue
        found = _best_spot(display, front, wanted, smallest)
        if found is not None and (elsewhere is None or _bigger(found[0], elsewhere[0])):
            elsewhere = found
    if elsewhere is not None:
        return Placement(Where.OTHER_DISPLAY, *elsewhere)
    if front is not None:
        return Placement(Where.BEHIND, _clip(front, home))
    return Placement(
        Where.BEHIND,
        Rect(
            home.x,
            home.y,
            min(wanted.width, home.width),
            min(wanted.height, home.height),
        ),
    )


def _your_display(displays: Sequence[Rect], front: Rect | None) -> int | None:
    """The number of the display your window overlaps most, or ``None`` for none."""
    if front is None:
        return None
    best, most = None, 0.0
    for number, display in enumerate(displays):
        shared = display.overlap(front)
        if shared > most:
            best, most = number, shared
    return best


def _clip(rect: Rect, display: Rect) -> Rect:
    """The part of ``rect`` that is on ``display``. Only called when they overlap."""
    x, y = max(rect.x, display.x), max(rect.y, display.y)
    return Rect(
        x, y, min(rect.right, display.right) - x, min(rect.bottom, display.bottom) - y
    )


def _bigger(one: Rect, other: Rect) -> bool:
    """Whether ``one`` holds strictly more than ``other``, so ties keep the earlier."""
    return one.area > other.area


def _best_spot(
    display: Rect, front: Rect | None, wanted: Size, smallest: Size
) -> tuple[Rect, Side | None] | None:
    """The biggest window that fits next to your window on ``display``, if any.

    Without your window on this display, the whole display is free, and the window goes
    to its top right.
    """
    if front is None or display.overlap(front) == 0:
        gaps: list[tuple[Rect, Side | None]] = [(display, None)]
        yours = display
    else:
        yours = _clip(front, display)
        gaps = [
            (_gap(display, yours, side), side)
            for side in (Side.RIGHT, Side.LEFT, Side.BELOW, Side.ABOVE)
        ]
    best: tuple[Rect, Side | None] | None = None
    for gap, side in gaps:
        if not gap.fits(smallest):
            continue
        window = _fit(gap, side, yours, wanted)
        if best is None or _bigger(window, best[0]):
            best = (window, side)
    return best


def _gap(display: Rect, yours: Rect, side: Side) -> Rect:
    """The free strip of ``display`` on one side of your window, a ``GAP`` away.

    Strips on the left and right are as tall as the display, those above and below as
    wide; they may share corners. A side without room gives an empty strip.
    """
    if side is Side.RIGHT:
        start = yours.right + GAP
        return Rect(start, display.y, max(0.0, display.right - start), display.height)
    if side is Side.LEFT:
        return Rect(
            display.x, display.y, max(0.0, yours.x - GAP - display.x), display.height
        )
    if side is Side.BELOW:
        start = yours.bottom + GAP
        return Rect(display.x, start, display.width, max(0.0, display.bottom - start))
    return Rect(
        display.x, display.y, display.width, max(0.0, yours.y - GAP - display.y)
    )


def _fit(gap: Rect, side: Side | None, yours: Rect, wanted: Size) -> Rect:
    """Voi's window inside ``gap``: as big as wanted allows, close to your window.

    Next to you, it lines up with your window's top or left edge, moved only as far as
    the gap needs. On an empty display it takes the top right.
    """
    width, height = min(wanted.width, gap.width), min(wanted.height, gap.height)
    along_x = _between(yours.x, gap.x, gap.right - width)
    along_y = _between(yours.y, gap.y, gap.bottom - height)
    if side is Side.RIGHT:
        return Rect(gap.x, along_y, width, height)
    if side is Side.LEFT:
        return Rect(gap.right - width, along_y, width, height)
    if side is Side.BELOW:
        return Rect(along_x, gap.y, width, height)
    if side is Side.ABOVE:
        return Rect(along_x, gap.bottom - height, width, height)
    return Rect(gap.right - width, gap.y, width, height)


def _between(value: float, lowest: float, highest: float) -> float:
    """``value``, moved into the range from ``lowest`` to ``highest``."""
    return min(max(value, lowest), highest)
