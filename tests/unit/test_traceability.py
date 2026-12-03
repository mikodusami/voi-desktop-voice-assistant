"""Every requirement and property is named by at least one test (T13).

This only finds gaps on paper. Whether a test proves enough is for people to judge, in
``docs/ACCEPTANCE.md``.
"""

import re
from pathlib import Path

ROOT = Path(__file__).parents[2]
PLANNED = {"R18", "R20", "P16"}
"""Not built yet: the background browser (T17) and any kind of work (T19)."""


def _numbers(letter: str, text: str) -> set[str]:
    """Return every number that a text names, ranges such as R01-R03 included."""
    found = set(re.findall(rf"\b{letter}\d\d\b", text))
    ranges = re.findall(rf"\b{letter}(\d\d)\s*(?:to|-|\u2013)\s*{letter}?(\d\d)", text)
    for first, last in ranges:
        found |= {f"{letter}{n:02}" for n in range(int(first), int(last) + 1)}
    return found


def test_everything_promised_is_named_by_a_test() -> None:
    """A new requirement without a test shows up here at once."""
    specs = ROOT / ".claude/specs/voi-mvp"
    tests = "\n".join(
        path.read_text()
        for path in (ROOT / "tests").rglob("test_*.py")
        if path != Path(__file__)
    )
    for letter, file, pattern in (
        ("R", "requirements.md", r"^## (R\d\d)"),
        ("P", "design.md", r"^\| (P\d\d) "),
    ):
        promised = set(re.findall(pattern, (specs / file).read_text(), re.M))
        assert len(promised) >= 17
        assert promised - PLANNED <= _numbers(letter, tests)
