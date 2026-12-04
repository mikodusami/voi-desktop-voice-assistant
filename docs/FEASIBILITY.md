# Feasibility gates — run on target Mac
These are timeboxes for engineering experiments, not delivery estimates or measured results. Run independent probes in parallel only if hardware and credentials permit. Keep notes, SDK versions, exact commands, sanitized logs and observations; mark each PASS/FAIL/BLOCKED.

| Gate | Timebox | Evidence / exit |
|---|---:|---|
| F1 Voice | 30 min | Connect actual authorised Gemini Live model; audio in/out; interrupt response; follow-up; record latency |
| F2 Wake | 20 min | Compare on-device candidates (ADR-22) on the developer's own voice: misses, false triggers, latency, CPU; settle the wake phrase; test local detection and immediate command, no standby network audio |
| F3 Claude | 30 min | Real SDK/CLI invocation with separate runtime access; inspect stream, cancel, verify managed stop; no ambient tool access |
| F4 Concurrency | 30 min | Three independent jobs + ongoing conversation; fourth queues, one cancelled, others continue |
| F5 macOS context | 30 min | App/window metadata, allowed screenshot, no focus changes; denied permissions degrade |
| F6 Containment | 30 min | Test denied out-of-scope read/write, disallowed tools, descendant termination and credential isolation; disable unsafe capabilities |
| F7 Side window | 20 min | Voi's own Chrome shown at a chosen spot without taking focus (D-096) |
| F8 Pages | 20 min | A Pages document written, shown at a chosen spot, saved and closed without taking focus (D-096) |

F1/F2 failure: validate headset first, supported model/endpoint, alternate compatible wake engine if needed; explicit manual activation only as disclosed reduced scope. F3 failure: validate API key/account, CLI fallback within provider terms; mock for tests only. F5 failure: configured workspace and explicit context with disclosure. F6 failure: no unrestricted execution; isolated disposable environment only after verifying its isolation, else disable agent execution. F4 failure: simplify scheduler before adding capabilities.

Record provider versions, actual API billing access and limits. Development credits do not establish runtime API access. Confirm target macOS version, microphone/screen permissions and supported app identity. Do not spend the remaining hackathon time on unbounded debugging; make a documented scope decision when a gate fails.

## F7 and F8 results (2026-12-04, macOS 26.7.3, Chrome on a 1920 by 1080 display)

**F7 Side window: PASS** (`experiments/side_window/probe.py`, `windows.swift`).

- Started directly with `--window-position`, Chrome lands exactly where asked but
  **takes focus**. Through `open -g` it does not.
- The way Voi would use it: start Chrome off screen with `--remote-debugging-pipe`, then
  move it with `Browser.setWindowBounds`. It landed exactly where asked and did not take
  focus in three runs out of three. It sits directly behind the active window and above
  the others, so a spot in free space is visible and a spot behind is hidden.
- Displays, window frames and the front app are read without any permission
  (`NSScreen`, `CGWindowListCopyWindowInfo`, `NSWorkspace`). Titles are not read.

**F7 correction (same day, D-101).** The check above looked only after the move. Asked
at each step, a Chrome started directly with a window took focus at launch in six runs
out of six, with or without the pipe, and gave it back only sometimes. What works: start
Chrome with `--no-startup-window` (no window at all), then open the window through the
pipe with `Target.createTarget(newWindow, background, left, top, width, height)`. It
landed exactly in place and focus did not move, in three runs out of three, and again in
the real tests (`tests/security/test_browser.py`, `test_browser_worker.py`), which ask
macOS (`lsappinfo front`) which app is in front. A start position off screen is clamped
by macOS to the top-left of the display, so it is no hiding place.

**F8 Pages: PASS** (`experiments/pages/probe.py`, `unhide.swift`). Pages here is "Pages
Creator Studio" 16.0, bundle `com.apple.Pages`.

- macOS asks once whether the program running the script may control Pages. While that
  prompt was open, scripts waited, and one save wrote the file without answering.
- A document is made, written, given a 24-point heading, saved and closed by script, and
  focus stays where it was.
- Pages started by a script is hidden. `NSRunningApplication.unhide()` shows its window
  without bringing Pages to the front; `set bounds` places it; lines added while it is
  visible appear live.
- A window cannot be found by its document, only by the document's name.
- On the first launch an untitled 1024 by 772 window also appeared, probably the welcome
  or template window; it did not appear again.

Not tested yet: calendar access (needs the companion app's own permission), the Docs and
Gmail APIs (need the developer's Google project), and long documents in Pages.
