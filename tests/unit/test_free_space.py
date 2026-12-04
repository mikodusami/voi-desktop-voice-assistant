"""Tests for finding a spot for Voi's window.

The main display in most examples is the developer's own, as the Swift lister
reported it on 2026-12-04: 1920 by 1080, with the menu bar taking the top 30 points,
so the usable area starts at y = 30.
"""

import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from voi.context import free_space

MAIN = free_space.Rect(0, 30, 1920, 1050)
"""The usable area of a 1920 by 1080 display under a 30-point menu bar."""
WANTED = free_space.Size(900, 1000)
SMALLEST = free_space.Size(480, 400)


def spot(
    front: free_space.Rect | None,
    displays: tuple[free_space.Rect, ...] = (MAIN,),
) -> free_space.Placement:
    """Place a window of the usual sizes."""
    return free_space.place(displays, front, WANTED, SMALLEST)


# --- Size -------------------------------------------------------------------------


def test_size_keeps_its_numbers() -> None:
    """A normal size is stored as given."""
    size = free_space.Size(640, 480.5)
    assert (size.width, size.height) == (640, 480.5)


@pytest.mark.parametrize(
    ("width", "height"),
    [(0, 10), (10, 0), (-1, 10), (10, -5), (math.nan, 10), (10, math.inf)],
)
def test_size_refuses_nothing_negative_and_unreal(width: float, height: float) -> None:
    """A window needs room in both directions, measured in real numbers."""
    with pytest.raises(ValueError, match="size"):
        free_space.Size(width, height)


# --- Rect -------------------------------------------------------------------------


def test_rect_edges_and_area() -> None:
    """Right, bottom and area follow from position and size."""
    rect = free_space.Rect(-100, 30, 400, 200)
    assert (rect.right, rect.bottom, rect.area) == (300, 230, 80_000)


def test_rect_may_be_empty() -> None:
    """A rectangle with no room is allowed, and holds nothing."""
    empty = free_space.Rect(5, 5, 0, 0)
    assert empty.area == 0
    assert not empty.fits(free_space.Size(1, 1))


@pytest.mark.parametrize(
    "numbers",
    [
        (0, 0, -1, 10),
        (0, 0, 10, -1),
        (math.nan, 0, 10, 10),
        (0, math.inf, 10, 10),
        (0, 0, math.nan, 10),
        (0, 0, 10, -math.inf),
    ],
)
def test_rect_refuses_negative_and_unreal(numbers: tuple[float, ...]) -> None:
    """Negative sizes and numbers that are not real are mistakes, not rectangles."""
    with pytest.raises(ValueError, match="rectangle"):
        free_space.Rect(*numbers)


@pytest.mark.parametrize(
    ("other", "shared"),
    [
        (free_space.Rect(200, 0, 50, 50), 0),  # far away
        (free_space.Rect(100, 0, 50, 50), 0),  # touching the right edge
        (free_space.Rect(0, 100, 50, 50), 0),  # touching the bottom edge
        (free_space.Rect(50, 50, 100, 100), 2_500),  # one corner
        (free_space.Rect(10, 10, 20, 20), 400),  # inside
        (free_space.Rect(-10, -10, 200, 200), 10_000),  # all around
    ],
)
def test_rect_overlap(other: free_space.Rect, shared: float) -> None:
    """Shared area, the same from both sides; touching edges share nothing."""
    square = free_space.Rect(0, 0, 100, 100)
    assert square.overlap(other) == shared
    assert other.overlap(square) == shared


@pytest.mark.parametrize(
    ("other", "inside"),
    [
        (free_space.Rect(0, 0, 100, 100), True),  # the same
        (free_space.Rect(10, 10, 5, 5), True),
        (free_space.Rect(0, 0, 0, 0), True),  # an empty corner
        (free_space.Rect(90, 90, 11, 5), False),  # one point over
        (free_space.Rect(-1, 0, 10, 10), False),
    ],
)
def test_rect_contains(other: free_space.Rect, inside: bool) -> None:
    """Containment includes the edges and nothing beyond them."""
    assert free_space.Rect(0, 0, 100, 100).contains(other) is inside


def test_rect_fits_exactly_and_not_a_point_more() -> None:
    """A window fits if it is as big as the rectangle, and not if it is bigger."""
    rect = free_space.Rect(0, 0, 480, 400)
    assert rect.fits(free_space.Size(480, 400))
    assert not rect.fits(free_space.Size(481, 400))
    assert not rect.fits(free_space.Size(480, 400.5))


def test_rect_pixels_round_inwards() -> None:
    """Fractions are rounded towards the inside, so the window never sticks out."""
    assert free_space.Rect(0.5, 0.2, 10.9, 5.5).pixels() == (1, 1, 10, 4)
    assert free_space.Rect(-3.5, 30, 100, 50).pixels() == (-3, 30, 99, 50)


def test_rect_pixels_of_a_sliver_is_empty_not_negative() -> None:
    """Rounding a rectangle thinner than a pixel inwards leaves nothing, not less."""
    assert free_space.Rect(0.2, 0.2, 0.5, 0.5).pixels() == (1, 1, 0, 0)


@given(
    st.floats(-5000, 5000),
    st.floats(-5000, 5000),
    st.floats(0, 5000),
    st.floats(0, 5000),
)
def test_rect_pixels_stay_inside(
    x: float, y: float, width: float, height: float
) -> None:
    """Whatever the fractions, the whole-pixel window is inside the rectangle."""
    rect = free_space.Rect(x, y, width, height)
    left, top, wide, high = rect.pixels()
    assert wide >= 0 and high >= 0
    if wide and high:
        assert rect.contains(free_space.Rect(left, top, wide, high))


# --- place: refusals ---------------------------------------------------------------


def test_place_needs_a_display() -> None:
    """Without a display there is nowhere to put anything."""
    with pytest.raises(ValueError, match="display"):
        free_space.place((), None, WANTED, SMALLEST)


@pytest.mark.parametrize(
    "smallest", [free_space.Size(901, 400), free_space.Size(480, 1001)]
)
def test_place_refuses_a_smallest_bigger_than_wanted(smallest: free_space.Size) -> None:
    """The smallest usable window cannot be bigger than the window wanted."""
    with pytest.raises(ValueError, match="smallest"):
        free_space.place((MAIN,), None, WANTED, smallest)


# --- place: beside your window -----------------------------------------------------


def test_window_on_the_left_half_gets_voi_on_the_right() -> None:
    """Voi sits to your right, a gap away, at the height of your window."""
    found = spot(free_space.Rect(0, 30, 960, 1050))
    assert found == free_space.Placement(
        free_space.Where.BESIDE,
        free_space.Rect(968, 30, 900, 1000),
        free_space.Side.RIGHT,
    )


def test_bigger_gap_on_the_left_wins() -> None:
    """With little room on the right, Voi goes left, against your window."""
    found = spot(free_space.Rect(1000, 30, 900, 1050))
    assert found.where is free_space.Where.BESIDE
    assert found.side is free_space.Side.LEFT
    assert found.frame == free_space.Rect(92, 30, 900, 1000)


def test_equal_gaps_prefer_the_right() -> None:
    """A window in the middle leaves two equal gaps; the right one is taken."""
    found = spot(free_space.Rect(660, 30, 600, 1050))
    assert found.side is free_space.Side.RIGHT
    assert found.frame == free_space.Rect(1268, 30, 652, 1000)


def test_short_wide_window_at_the_top_gets_voi_below() -> None:
    """Under a wide, short window, Voi sits below it, aligned with its left edge."""
    found = spot(free_space.Rect(0, 30, 1920, 500))
    assert found.side is free_space.Side.BELOW
    assert found.frame == free_space.Rect(0, 538, 900, 542)


def test_window_at_the_bottom_gets_voi_above() -> None:
    """Above a window resting at the bottom, Voi ends a gap above it."""
    found = spot(free_space.Rect(100, 600, 1820, 480))
    assert found.side is free_space.Side.ABOVE
    assert found.frame == free_space.Rect(100, 30, 900, 562)


def test_voi_follows_your_window_down_but_stays_on_the_display() -> None:
    """Beside a low window, Voi starts at its top, moved up only as far as needed."""
    found = spot(free_space.Rect(0, 500, 960, 300))
    assert found.side is free_space.Side.RIGHT
    assert found.frame == free_space.Rect(968, 80, 900, 1000)


def test_window_partly_off_screen_counts_only_its_visible_part() -> None:
    """A window pushed past the left edge leaves the gap after its visible part."""
    found = spot(free_space.Rect(-200, 30, 800, 1050))
    assert found.side is free_space.Side.RIGHT
    assert found.frame.x == 608


def test_no_window_of_yours_means_the_whole_display_is_free() -> None:
    """With nothing in front, Voi takes the top right of the main display, no side."""
    found = spot(None)
    assert found == free_space.Placement(
        free_space.Where.BESIDE, free_space.Rect(1020, 30, 900, 1000), None
    )


def test_window_on_no_display_counts_as_no_window() -> None:
    """A window somewhere off every display protects nothing on them."""
    assert spot(free_space.Rect(5000, 5000, 400, 400)) == spot(None)


# --- place: another display ----------------------------------------------------------


SECOND = free_space.Rect(1920, 0, 1440, 900)
"""A second display to the right of the main one, without a menu bar."""


def test_full_main_display_sends_voi_to_the_empty_second_one() -> None:
    """When your window fills the main display, the second display is free."""
    found = spot(MAIN, (MAIN, SECOND))
    assert found == free_space.Placement(
        free_space.Where.OTHER_DISPLAY, free_space.Rect(2460, 0, 900, 900), None
    )


def test_your_display_is_the_one_your_window_mostly_covers() -> None:
    """Your window on the second display makes the main one the other display."""
    on_second = free_space.Rect(1920, 0, 1440, 900)
    found = spot(on_second, (MAIN, SECOND))
    assert found.where is free_space.Where.OTHER_DISPLAY
    assert MAIN.contains(found.frame)


def test_room_beside_you_beats_another_display() -> None:
    """Beside you comes first, even when a whole empty display waits elsewhere."""
    found = spot(free_space.Rect(0, 30, 960, 1050), (MAIN, SECOND))
    assert found.where is free_space.Where.BESIDE


def test_window_across_two_displays_is_kept_clear_on_both() -> None:
    """A window reaching onto the other display is not covered there either."""
    across = free_space.Rect(0, 30, 2500, 1050)
    found = spot(across, (MAIN, SECOND))
    assert found.where is free_space.Where.OTHER_DISPLAY
    assert found.frame.overlap(across) == 0
    assert found.side is free_space.Side.RIGHT


def test_the_roomiest_other_display_wins() -> None:
    """Of two other displays, the one with the bigger spot is chosen."""
    small = free_space.Rect(-800, 0, 800, 600)
    found = spot(MAIN, (MAIN, small, SECOND))
    assert SECOND.contains(found.frame)


def test_too_small_other_display_is_ignored() -> None:
    """A display smaller than the smallest window is no use."""
    tiny = free_space.Rect(1920, 0, 300, 300)
    assert spot(MAIN, (MAIN, tiny)).where is free_space.Where.BEHIND


# --- place: behind your window -------------------------------------------------------


def test_the_developers_real_screen_puts_voi_behind() -> None:
    """The real case from 2026-12-04: Chrome nearly fills the screen, so Voi hides."""
    chrome = free_space.Rect(259, 101, 1355, 941)
    assert spot(chrome) == free_space.Placement(free_space.Where.BEHIND, chrome, None)


def test_behind_takes_only_the_visible_part_of_your_window() -> None:
    """Behind a window that sticks out, Voi takes the part on the display."""
    found = spot(free_space.Rect(-100, 30, 2100, 1050))
    assert found == free_space.Placement(free_space.Where.BEHIND, MAIN, None)


def test_tiny_display_and_no_window_leaves_voi_behind_at_the_top_left() -> None:
    """A display smaller than the smallest window: Voi uses what is there, hidden."""
    tiny = free_space.Rect(0, 0, 300, 200)
    found = free_space.place((tiny,), None, WANTED, SMALLEST)
    assert found == free_space.Placement(free_space.Where.BEHIND, tiny, None)


# --- place: properties ---------------------------------------------------------------


def rects(least: float = 0) -> st.SearchStrategy[free_space.Rect]:
    """Rectangles in whole points, as macOS reports them."""
    return st.builds(
        free_space.Rect,
        st.integers(-3000, 3000),
        st.integers(-3000, 3000),
        st.integers(int(least), 3000),
        st.integers(int(least), 3000),
    )


@st.composite
def sizes(draw: st.DrawFn) -> tuple[free_space.Size, free_space.Size]:
    """A wanted size and a smallest size no bigger than it."""
    width = draw(st.integers(1, 2500))
    height = draw(st.integers(1, 2500))
    least_width = draw(st.integers(1, width))
    least_height = draw(st.integers(1, height))
    return (
        free_space.Size(width, height),
        free_space.Size(least_width, least_height),
    )


@given(
    st.lists(rects(least=1), min_size=1, max_size=3),
    st.none() | rects(),
    sizes(),
)
def test_placement_promises(
    displays: list[free_space.Rect],
    front: free_space.Rect | None,
    wanted_and_smallest: tuple[free_space.Size, free_space.Size],
) -> None:
    """Whatever the screens: inside a display, never on your window, never too big.

    Behind your window, Voi's window is exactly as big as yours, which may be bigger
    than the wanted size: it is hidden there anyway.
    """
    wanted, smallest = wanted_and_smallest
    found = free_space.place(displays, front, wanted, smallest)
    assert any(display.contains(found.frame) for display in displays)
    assert found == free_space.place(displays, front, wanted, smallest)
    if found.where is free_space.Where.BEHIND:
        return
    assert found.frame.width <= wanted.width
    assert found.frame.height <= wanted.height
    assert found.frame.fits(smallest)
    if front is not None:
        assert found.frame.overlap(front) == 0
