"""Probe F7: can a Chrome of Voi's own appear at a chosen place without taking focus?

Three ways of starting it are tried, one after another:

- ``direct``: the program itself, as Voi starts its invisible browser today.
- ``open -g``: through Launch Services, asking it to stay in the background.
- ``direct+hidden``: the program itself, started off screen, then moved into place over
  the private pipe (``Browser.setWindowBounds``), the way Voi would really do it.

For each, it records which app was in front before and after, and where Chrome's window
really is. The browser gets a throwaway profile and a proxy that goes nowhere, so it
reaches no website. Nothing is installed or kept.

Run: uv run python experiments/side_window/probe.py
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
HERE = Path(__file__).parent
PAGE = (
    "data:text/html,<title>Voi probe</title>"
    "<h1 style='font:40px system-ui'>Voi's window</h1>"
)
FLAGS = (
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-sync",
    "--disable-extensions",
    "--proxy-server=http://127.0.0.1:9",
)


def screen() -> dict[str, Any]:
    """Ask the Swift lister for displays, windows and the front app."""
    done = subprocess.run(  # noqa: S603 (fixed program, no shell)
        ["/usr/bin/swift", str(HERE / "windows.swift")],
        capture_output=True,
        text=True,
        check=True,
    )
    answer: dict[str, Any] = json.loads(done.stdout)
    return answer


def target(state: dict[str, Any]) -> tuple[int, int, int, int]:
    """The right 40% of the first display's usable area, as x, y, width, height."""
    visible = state["screens"][0]["visible"]
    width = int(visible["width"] * 0.4)
    return (
        int(visible["x"] + visible["width"] - width),
        int(visible["y"]),
        width,
        int(visible["height"]),
    )


def chrome_windows(state: dict[str, Any], pids: set[int]) -> list[dict[str, Any]]:
    """Windows owned by the given processes."""
    return [w["frame"] for w in state["windows"] if w["pid"] in pids]


def new_chrome_pids(before: set[int]) -> set[int]:
    """Chrome processes that showed up since ``before``."""
    found = subprocess.run(
        ["/usr/bin/pgrep", "-x", "Google Chrome"], capture_output=True, text=True
    )
    return {int(p) for p in found.stdout.split()} - before


def pipe_ask(writer: Any, reader: Any, number: int, method: str, **params: Any) -> Any:
    """Send one DevTools message over the pipe and wait for its answer."""
    writer.write(
        json.dumps({"id": number, "method": method, "params": params}).encode() + b"\0"
    )
    writer.flush()
    buffer = b""
    while True:
        part = reader.read(1)
        if not part:
            raise RuntimeError("pipe closed")
        if part != b"\0":
            buffer += part
            continue
        message = json.loads(buffer)
        buffer = b""
        if message.get("id") == number:
            return message.get("result", message.get("error"))


def attempt(how: str) -> dict[str, Any]:
    """Start Chrome one way, look, and stop it again."""
    profile = Path(tempfile.mkdtemp(prefix="voi-probe-"))
    before = screen()
    x, y, width, height = target(before)
    known = new_chrome_pids(set())
    place = (f"--window-position={x},{y}", f"--window-size={width},{height}")
    process: subprocess.Popen[bytes] | None = None
    moved: Any = None
    try:
        if how == "direct":
            process = subprocess.Popen(  # noqa: S603
                [CHROME, f"--user-data-dir={profile}", *FLAGS, *place, PAGE]
            )
        elif how == "open -g":
            subprocess.run(  # noqa: S603
                [
                    "/usr/bin/open",
                    "-g",
                    "-n",
                    "-a",
                    "Google Chrome",
                    "--args",
                    f"--user-data-dir={profile}",
                    *FLAGS,
                    *place,
                    PAGE,
                ],
                check=True,
            )
        else:
            to_chrome, from_chrome = os.pipe(), os.pipe()
            process = subprocess.Popen(  # noqa: S603
                [
                    sys.executable,
                    "-I",
                    str(HERE.parents[1] / "src/voi/browser/launch.py"),
                    str(to_chrome[0]),
                    str(from_chrome[1]),
                    CHROME,
                    f"--user-data-dir={profile}",
                    *FLAGS,
                    "--remote-debugging-pipe",
                    "--window-position=-3000,-3000",
                    f"--window-size={width},{height}",
                    PAGE,
                ],
                pass_fds=(to_chrome[0], from_chrome[1]),
            )
            os.close(to_chrome[0])
            os.close(from_chrome[1])
            writer = os.fdopen(to_chrome[1], "wb", buffering=0)
            reader = os.fdopen(from_chrome[0], "rb", buffering=0)
            time.sleep(2)
            targets = pipe_ask(writer, reader, 1, "Target.getTargets")
            page = next(t for t in targets["targetInfos"] if t["type"] == "page")
            found = pipe_ask(
                writer,
                reader,
                2,
                "Browser.getWindowForTarget",
                targetId=page["targetId"],
            )
            moved = pipe_ask(
                writer,
                reader,
                3,
                "Browser.setWindowBounds",
                windowId=found["windowId"],
                bounds={"left": x, "top": y, "width": width, "height": height},
            )
        time.sleep(4)
        after = screen()
        mine = new_chrome_pids(known)
        return {
            "how": how,
            "asked": {"x": x, "y": y, "width": width, "height": height},
            "front_before": before["front"]["name"],
            "front_after": after["front"]["name"],
            "front_pid_after_is_new_chrome": after["front"]["pid"] in mine,
            "windows": chrome_windows(after, mine),
            # Front to back: is Voi's window above the user's windows, or behind them?
            "stack": [
                {"owner": w["owner"], "voi": w["pid"] in mine}
                for w in after["windows"][:4]
            ],
            "move_answer": moved,
        }
    finally:
        if process is not None:
            process.terminate()
            process.wait(timeout=10)
        for pid in new_chrome_pids(known):
            # Only the throwaway profile's: the user's Chrome is in ``known``.
            subprocess.run(["/bin/kill", str(pid)], check=False)  # noqa: S603
        time.sleep(1)
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    ways = sys.argv[1:] or ["direct", "open -g", "direct+hidden"]
    for way in ways:
        print(json.dumps(attempt(way), indent=1))
