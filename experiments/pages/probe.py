"""Probe F8: can Pages be written to without taking focus?

It makes one new Pages document with a heading, two paragraphs and a bulleted line,
places its window at a chosen spot, saves it into a throwaway folder and closes it. It
records which app was in front before and after, and what macOS answered.

The first run makes macOS ask whether the program running this (Terminal or VS Code)
may control Pages. Without a yes, the answer is error -1743.

Run: uv run python experiments/pages/probe.py
"""

import json
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

LISTER = Path(__file__).parents[1] / "side_window" / "windows.swift"

# Pages is told what to do, never to "activate", which would bring it to the front.
SCRIPT = """
on run argv
    set savePath to item 1 of argv
    tell application id "com.apple.Pages"
        set made to make new document
        tell made
            set body text to "Voi probe summary" & return & ¬
                "First paragraph, written while you kept working." & return & ¬
                "Second paragraph, with a source: example.org." & return & ¬
                "• A bulleted line"
            set font of paragraph 1 of body text to "Helvetica Neue Bold"
            set size of paragraph 1 of body text to 24
        end tell
        try
            set bounds of front window to {1152, 30, 1920, 1080}
        end try
        save made in POSIX file savePath
        close made saving no
    end tell
    return "ok"
end run
"""


def front() -> str:
    """The name of the front app, through the Swift lister (no permission needed)."""
    done = subprocess.run(  # noqa: S603
        ["/usr/bin/swift", str(LISTER)], capture_output=True, text=True, check=True
    )
    answer: dict[str, Any] = json.loads(done.stdout)
    return str(answer["front"]["name"])


def main() -> None:
    """Write one document and report."""
    folder = Path(tempfile.mkdtemp(prefix="voi-pages-"))
    target = folder / "probe.pages"
    before = front()
    started = time.monotonic()
    done = subprocess.run(  # noqa: S603
        ["/usr/bin/osascript", "-e", SCRIPT, str(target)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    print(
        json.dumps(
            {
                "front_before": before,
                "front_after": front(),
                "seconds": round(time.monotonic() - started, 1),
                "answer": done.stdout.strip(),
                "error": done.stderr.strip(),
                "saved": target.exists(),
                "folder": str(folder),
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
