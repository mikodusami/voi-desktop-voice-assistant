# Voi — Stay in your flow.

Voi is a voice-native macOS intelligence layer for concurrent human–AI work. Speak naturally, delegate independent assignments, continue working, and receive verified results without opening a chat interface.

**Status:** v1.0 planning baseline, 2026-12-01 (America/New_York). The specifications are complete; the task engine, permission engine, process supervisor and voice session (T01, T03–T06) are implemented and tested with fakes. A real Gemini Live conversation works with generated speech; a real microphone, real executors and acceptance tests are not verified yet (see docs/TESTING.md). Do not claim implemented features in the submission until verified.

## Start here
1. Extract this directory into the root of a new or existing Voi repository; preserve `.kiro/`. Review existing files before overwriting anything.
2. Open the repository in Kiro. Load `.kiro/specs/voi-mvp/requirements.md`, `design.md`, and `tasks.md`; ask Kiro to analyze contradictions, traceability and the feasibility gates. Keep edits in version control.
3. Begin tasks T01 and T02. Verify runtime credentials, OS version and audio devices on the actual Mac. Never commit keys or raw audio/screen captures.
4. Implement the smallest real voice-to-Claude workflow in T03–T08. Enable actual external execution only after its permission and containment gates pass. Use mock providers in tests, never as undisclosed demo substitutes.
5. Complete the remaining P0 tasks; validate the golden workflow before adding enhancements.

## Documentation map
- [Vision](docs/VISION.md): problem, target experience and non-goals.
- [PRD](docs/PRD.md): scope, priorities and product metrics.
- [Requirements](.claude/specs/voi-mvp/requirements.md): normative acceptance criteria (R01–R19).
- [Architecture](docs/ARCHITECTURE.md) and [LLD](docs/LLD.md): technical contracts.
- [Design](.claude/specs/voi-mvp/design.md): correctness properties and traceability.
- [Tasks](.claude/specs/voi-mvp/tasks.md): implementation sequence and gates.
- [Security](docs/SECURITY.md), [Testing](docs/TESTING.md), [Roadmap](docs/ROADMAP.md), [Demo](docs/DEMO.md), [Decisions](docs/DECISIONS.md), [Feasibility](docs/FEASIBILITY.md).
- [CLAUDE.md](CLAUDE.md): engineering instructions for Claude Code.

## Intended setup (partly implemented)
Python 3.12, uv, Git, macOS 14+ provisional, supported microphone and headphones, runtime Gemini and Anthropic credentials, an on-device wake engine that needs no access key (ADR-22). `uv sync`, `uv run voi doctor`, `uv run voi version` and `uv run pytest` work today; `uv run voi emergency-stop`, `uv run voi emergency-reset`, `uv run voi mic-check`, `uv run voi choose-mic`, `uv run voi claude-on FOLDER`, `uv run voi claude-off`, `uv run voi wake-on`, `uv run voi wake-off` and `uv run voi start --foreground` exist; the last needs a Gemini key in the Keychain, API credit and `[voice] model` in config.toml. Claude jobs (off by default) also need Claude Code and an Anthropic API key in the Keychain; no job with the real Anthropic service has run yet. Between conversations, the Mac's own voice says when a job has ended (`[notifications] mode = "silent"` turns that off). "Hey Voi" and the floating pill are off by default and need macOS 26 and Apple's command line tools: run `scripts/build_companion.sh`, then `uv run voi wake-on`. The same app shows a live computer panel: ask Voi to show it, or use the menu bar icon, which also starts and ends talking, mutes, switches wake listening and asks for the optional window permissions behind "this file" and "look at my screen". They are tested with generated speech, not yet with a real microphone. The first `voi start` asks once where Voi may look for files (`voi places` changes it); after that it finds projects and files by voice, read only. Claude can also change code in a copy; nothing reaches the project until you approve it in the review window, by saying "apply it" while that window is open and the app's microphone is in use, or with `uv run voi changes`, `uv run voi apply`, `uv run voi discard` and `uv run voi undo`. `uv run voi auto-apply FOLDER` applies tested, unsuspicious changes in one project at once (off by default). Voi never commits or pushes. Voi picks a cheaper or stronger Claude model by how hard and long a job is, and estimates every cost from the provider's token counts: `uv run voi costs`. Background jobs stop at a monthly limit, 20 dollars unless you change it with `uv run voi spending-limit`. It can also run a project's tests on a sandboxed copy (Python with pytest, or npm) and research the web with sources (uses the Gemini key and is billed by Google). A local demo with simulated work needs no key: `uv run python experiments/voice_demo/demo.py`.

## Specification precedence
Security policy and formal requirements govern enabled capabilities; the design defines implementation details; task list establishes sequence. Product docs explain intent. Resolve conflicts explicitly in docs/DECISIONS.md and update requirements/design/tests together. Prior conversation snippets are illustrative, not normative executable code. `.claude/` holds the authoritative rules and specifications; `.kiro/` is kept as the record of the original Kiro planning and is not updated.
