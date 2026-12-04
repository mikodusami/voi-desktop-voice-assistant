# Voi: stay in your flow

Voi is a voice assistant for the Mac that does work in the background while you keep yours. You talk to it like a colleague: "find out why the totals in the shop project are wrong", "make a spreadsheet of these receipts", "look up the opening hours on the club's website". Voi starts the job, tells you what it is doing and carries on talking. You keep your mouse, keyboard and browser. When a job ends, it tells you between conversations.

The AI never gets your real files, keys or browser. It works on copies, in a locked room, and every change waits for your yes.

## What it can do

| You say | What happens |
|---|---|
| "Hey Voi" | Wakes it, listening on this Mac only. Nothing is sent before the phrase. |
| "What is in my Projects folder about invoices?" | Finds and reads files in the places you allowed: text, PDF and office documents. |
| "Have Claude look at why the login fails" | Claude reads a copy of that folder and reports. |
| "Fix it" | Claude edits a copy. Voi runs the project's tests and shows you the changes. Nothing changes until you say "apply it" or click. |
| "Turn these notes into a spreadsheet" | The general worker: any job, any language, any installed program, run in the locked room. |
| "Check the club's website for Friday" | A separate, invisible Chrome with its own profile reads the site. Typing or pressing needs your click on that exact step. |
| "Research which note app is best" | A web search with sources, saved as a report. |
| "Show me the work map" | A live map of every job and the steps each worker reports. |
| "Stop" / the STOP button | Stops everything, even if Voi itself is stuck. |

## Set it up

Needs macOS 26 on Apple silicon, Python 3.12 with [uv](https://docs.astral.sh/uv/), Apple's command line tools, and API keys for Google Gemini (voice and research) and Anthropic (Claude). Claude jobs also need [Claude Code](https://claude.com/claude-code). The browser needs Google Chrome.

```sh
sh scripts/setup.sh        # exact versions from uv.lock, builds the Mac app, runs voi doctor
uv run voi doctor          # says what is still missing, such as keys in the Keychain
uv run voi start           # Voi moves to the menu bar
```

The first start asks where Voi may look for files. After that, everything is voice first. The menu bar icon and the terminal are there for everything else: `voi status`, `voi stop`, `voi tasks`, `voi news`, `voi changes`, `voi costs`, `voi forget`, `voi emergency-stop` and more (`voi --help`).

## How it keeps you safe

- **Copies, not your files.** Every job works on a copy without secret files. Changes come back as a list you approve, once, for exactly what you saw.
- **A locked room.** Claude and anything it runs are inside macOS's sandbox: no network except one guarded door to Anthropic, no keys, no other apps.
- **A separate browser.** Its own profile and no window; only the job's sites, at public addresses. It never types passwords and stops at "are you a human?".
- **Money.** A cheap model first and a stronger one only when needed, a budget per job, and a monthly limit (`voi spending-limit`). Costs are estimates; the bill comes from the providers.
- **Stopping.** STOP works without Voi's cooperation. Nothing is called stopped until that is proved.

Details and the risks that remain: [docs/SECURITY.md](docs/SECURITY.md).

## Where it stands

Built and tested: 2,094 automated tests, plus free tests on a real Mac with the real Claude Code, Chrome, Pages, Calendar and Swift app against fake services. What has and has not been proved with the real services and a real person is listed in [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md).

Also built: booking in the Mac's Calendar after your click, results written live into Pages beside you, a research browser window beside yours that never takes focus and that you can steer by voice, and Google Docs and Gmail drafts (never sent) with your own Google project ([docs/GOOGLE-SETUP.md](docs/GOOGLE-SETUP.md)). Google has not yet been tried against the real service.

Not built: starting at login, and Windows or Linux.

## For developers

`uv run pytest` runs the standard tests; `uv run pytest -m "macos and not real_provider"` adds the free tests that need this Mac. Tests that would cost money are skipped unless `VOI_SPEND_MONEY=yes` is set by a person who means it. Rules for contributors are in [AGENTS.md](AGENTS.md), decisions in [docs/DECISIONS.md](docs/DECISIONS.md) and [docs/DECISIONS-LOG.md](docs/DECISIONS-LOG.md), requirements in [.claude/specs/voi-mvp/](.claude/specs/voi-mvp/). `.kiro/` keeps the original Kiro planning as it was.

## How Kiro was used

Kiro designed Voi before the first line of code: the requirements (R01 to R20, in EARS form), the system design (architecture, data flow, error handling, source layout) and the test design (correctness properties P01 to P14, each traced to a requirement and to how it is verified). It also wrote the steering rules: voice first, never take focus, fail closed, tests with every change. All of it is in [`.kiro/`](.kiro/), unchanged. Claude Code then wrote the code to those designs. The full account is in [KIRO.md](KIRO.md).
