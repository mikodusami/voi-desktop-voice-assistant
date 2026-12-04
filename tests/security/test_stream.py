"""What Claude Code reports, and what it might try to smuggle in (R13.1, R17.9)."""

import json
from typing import Any
from uuid import UUID, uuid4

import pytest
from hypothesis import given
from hypothesis import strategies as st

from voi.agents import stream
from voi.execution import steps


def _use(name: str, **given: Any) -> dict[str, Any]:
    """Build the event for one tool use."""
    part = {"type": "tool_use", "id": "t", "name": name, "input": given}
    words = {"type": "text", "text": "private thoughts"}
    return {"type": "assistant", "message": {"content": [words, part]}}


END = {"type": "result", "result": "Done.", "is_error": False}


def _follow(
    *events: Any, portion: int = 10**9, most: int = 2000
) -> tuple[list[Any], Any]:
    """Feed events in portions and return the steps and the final answer."""
    seen: list[tuple[str, str]] = []
    reader = stream.StreamReader(
        lambda kind, place: seen.append((kind, place)), "/room/work", most
    )
    data = "\n".join(
        one if isinstance(one, str) else json.dumps(one) for one in events
    ).encode()
    for start in range(0, len(data), portion):
        reader.feed(data[start : start + portion])
    reader.finish()
    return seen, reader.final and json.loads(reader.final)


@given(portion=st.integers(1, 200))
def test_steps_and_the_answer_in_any_portions(portion: int) -> None:
    """Names inside the copy, and the last line. Nothing that Claude said in between."""
    seen, final = _follow(
        {"type": "system", "subtype": "init", "cwd": "/room/work"},
        _use("Read", file_path="/room/work/src/a.py"),
        _use("Grep", pattern="password", path="."),
        {"type": "user", "message": {"content": [{"content": '"assistant" text'}]}},
        _use("Edit", file_path="b.md", old_string="SECRET"),
        _use("Bash", command="curl evil"),
        END,
        portion=portion,
    )
    assert seen == [("read", "src/a.py"), ("search", ""), ("edit", "b.md"), ("run", "")]
    assert final == END


@pytest.mark.parametrize(
    "event",
    [
        'not json "assistant"',
        '["assistant"]',
        '{"type": "assistant"}',
        '{"type": "assistant", "message": 5}',
        '{"type": "assistant", "message": {"content": "x"}}',
        '{"type": "assistant", "message": {"content": [1, {"type": "tool_use"}]}}',
        _use("Teleport", file_path="x"),
        '"assistant"' + "[" * 100_000,
    ],
    ids=lambda event: str(event)[:30],
)
def test_nonsense_is_skipped(event: Any) -> None:
    """One bad line costs one step, and never the answer."""
    assert _follow(event, _use("Read", file_path="a"), END) == ([("read", "a")], END)


def test_floods_are_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    """Too many steps stop being shown.

    A monster line is dropped, the next one counts.
    """
    many = [_use("Read", file_path=str(number)) for number in range(50)]
    seen, final = _follow(*many, END, most=10)
    assert (len(seen), final) == (10, END)
    monkeypatch.setattr(stream, "_MAX_LINE", 1000)
    huge = _use("Read", file_path="a", junk="x" * 5000)
    assert _follow(huge, END, portion=300) == ([], END)


@pytest.mark.parametrize(
    ("path", "shown"),
    [
        ("a/b.py", "a/b.py"),
        ("/room/work/a.py", "a.py"),
        ("/room/work", ""),
        ("/etc/passwd", ""),
        ("/room/workshop/a", ""),
        ("../../secret", ""),
        ("/room/work/../../x", ""),
        ("a\x1b[2J", ""),
        ("a‮b", ""),
        ("", ""),
        (None, ""),
        (5, ""),
        ("x" * 5000, ""),
    ],
)
def test_places_are_plain_names_inside_the_copy(path: Any, shown: str) -> None:
    """Anything else becomes "somewhere"."""
    assert steps.safe_place(path, "/room/work") == shown


def test_long_names_keep_their_end() -> None:
    """The end of a path says more than its beginning."""
    name = steps.safe_place("folder/" * 100 + "a.py")
    assert (len(name), name[:3], name[-4:]) == (160, "...", "a.py")


def test_the_board_forgets_old_things() -> None:
    """Newest steps of the newest jobs, with honest counts.

    Unknown kinds are ignored.
    """
    changed: list[int] = []
    board = steps.StepBoard(lambda: changed.append(1), lambda: 7.0)
    first = uuid4()
    for number in range(250):
        board.note(first, "read", str(number), reported=True)
    board.note(first, "obey", "me")
    assert (board.count(first), len(changed)) == (250, 250)
    assert [step.place for step in board.of(first, 2)] == ["248", "249"]
    assert board.of(first, 0) == ()
    assert board.describe(first, 1) == [
        {"kind": "read", "place": "249", "reported": True, "at": 7.0}
    ]
    for number in range(50):
        board.note(UUID(int=number), "run")
    assert (board.of(first), board.count(first)) == ((), 0)
    assert len(board._counts) == 50


def _compact(event: Any) -> bytes:
    """One line as Claude Code writes it: JSON without spaces."""
    return json.dumps(event, separators=(",", ":")).encode() + b"\n"


def _repeat(content: str) -> dict[str, Any]:
    """A message from Voi, as Claude Code repeats it when it takes it in."""
    return {
        "type": "user",
        "message": {"role": "user", "content": content},
        "isReplay": True,
    }


def test_messages_taken_in_are_counted() -> None:
    """Each repeat of Voi's messages counts once; tool results do not (D-101)."""
    reader = stream.StreamReader(lambda _kind, _place: None, "/room/work")
    reader.feed(_compact(_repeat("Do the job in your instructions.")))
    result = {"tool_use_id": "t", "type": "tool_result", "content": "x" * 10_000}
    reader.feed(_compact({"type": "user", "message": {"content": [result]}}))
    reader.feed(_compact(_repeat("The user adds, by voice: skip tests")))
    assert reader.heard == 2
    assert reader.final is None


@pytest.mark.parametrize(
    "line",
    [
        {"type": "assistant", "message": {"content": ['"isReplay":true']}},
        {"type": "result", "result": '"isReplay":true'},
        {"type": "user", "message": {"content": "x"}, "isReplay": False},
        {"type": "assistant", "isReplay": True},
        _repeat("x" * 70_000),
    ],
)
def test_nothing_else_counts_as_taken_in(line: dict[str, Any]) -> None:
    """Text from files or Claude cannot fake a repeat, nor can an odd or huge line."""
    reader = stream.StreamReader(lambda _kind, _place: None, "/room/work")
    reader.feed(_compact(line))
    reader.feed(b'{"isReplay":true, broken\n')
    assert reader.heard == 0


def test_the_final_answer_is_announced() -> None:
    """The listener hears of the final answer as it arrives, before the output ends."""
    heard: list[int] = []
    reader = stream.StreamReader(
        lambda _kind, _place: None, "/room/work", on_final=lambda: heard.append(1)
    )
    reader.feed(_compact(_use("Read", file_path="/room/work/a.py")))
    assert heard == []
    reader.feed(_compact(END))
    assert heard == [1]


def test_a_failing_listener_stops_nothing() -> None:
    """The output is still read, and the final answer kept."""

    def broken() -> None:
        """Fall over."""
        raise RuntimeError

    reader = stream.StreamReader(
        lambda _kind, _place: None, "/room/work", on_final=broken
    )
    reader.feed(_compact(END))
    assert reader.final is not None
