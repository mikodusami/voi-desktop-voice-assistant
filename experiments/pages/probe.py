"""Probe F8: can Pages be written to, visibly, without taking focus?

It makes one new Pages document with a heading and three lines, shows its window at a
chosen spot, adds one more line while it is visible, saves it into a throwaway folder
and closes it. It records which app was in front before and after each step.

What the first runs on 2026-12-04 taught, and this script now does:

- The first run makes macOS ask whether the program running this (Terminal or VS
  Code) may control Pages. Until that is answered, scripts wait or fail with -1743.
- Pages started by a script is hidden, with its windows. ``unhide.swift`` shows them
  without bringing Pages to the front.
- While a permission prompt was open, Pages saved the file but did not answer the
  save. The save is now sent without waiting, and the file is checked instead.

Run: uv run python experiments/pages/probe.py
"""

import json
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent
LISTER = HERE.parent / "side_window" / "windows.swift"
PAGES = 'tell application id "com.apple.Pages"'


def tell(script: str, *arguments: str) -> str:
    """Run one AppleScript; a stuck one is reported, not waited for."""
    try:
        done = subprocess.run(  # noqa: S603 (fixed program, no shell)
            ["/usr/bin/osascript", "-e", script, *arguments],
            capture_output=True,
            text=True,
            timeout=20,
        )
    except subprocess.TimeoutExpired:
        return "stuck"
    return done.stdout.strip() if done.returncode == 0 else f"error: {done.stderr}"


def look() -> dict[str, Any]:
    """The front app, and where Pages' windows are on the screen."""
    done = subprocess.run(  # noqa: S603
        ["/usr/bin/swift", str(LISTER)], capture_output=True, text=True, check=True
    )
    state: dict[str, Any] = json.loads(done.stdout)
    return {
        "front": state["front"]["name"],
        "pages_windows": [
            w["frame"] for w in state["windows"] if w["owner"].startswith("Pages")
        ],
    }


def main() -> None:
    """Write one document visibly and report every step."""
    target = Path(tempfile.mkdtemp(prefix="voi-pages-")) / "probe.pages"
    report: dict[str, Any] = {"before": look()}
    made = tell(f"{PAGES} to get id of (make new document)")
    report["made"] = made
    where = f'(first document whose id is "{made}")'
    report["write"] = tell(
        f"{PAGES} to set body text of {where} to "
        '"Voi probe summary" & return & "First paragraph, written beside you." '
        '& return & "Second paragraph, with a source: example.org." '
        '& return & "• A bulleted line"'
    )
    report["heading"] = tell(
        f"{PAGES} to set size of paragraph 1 of body text of {where} to 24"
    )
    # Windows cannot be found by their document, only by its name.
    report["place"] = tell(
        f"{PAGES}\n  set called to name of {where}\n"
        "  set bounds of (first window whose name is called)"
        " to {1200, 40, 1900, 1000}\n"
        "end tell"
    )
    subprocess.run(  # noqa: S603
        ["/usr/bin/swift", str(HERE / "unhide.swift"), "com.apple.Pages"], check=True
    )
    report["shown"] = look()
    report["append"] = tell(
        f"{PAGES} to set body text of {where} to (body text of {where}) "
        '& return & "A line added while you watched."'
    )
    report["save"] = tell(
        "on run a\n"
        f"  {PAGES} to ignoring application responses\n"
        f"    save {where} in POSIX file (item 1 of a)\n"
        "  end ignoring\n"
        "end run",
        str(target),
    )
    for _ in range(50):
        if target.exists():
            break
        time.sleep(0.1)
    report["saved"] = target.exists()
    report["close"] = tell(f"{PAGES} to close {where} saving no")
    report["after"] = look()
    report["file"] = str(target)
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
