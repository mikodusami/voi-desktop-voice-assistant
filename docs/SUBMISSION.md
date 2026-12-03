# Submission checklist

For the developer. Written on 2026-12-03 from a third-party summary of the Kiroween 2026 rules, because the official page (kiroween.devpost.com/rules) refuses automated reading. **Check every point on the official page before submitting.**

## What the summary says the rules require

| Requirement | State of Voi |
|---|---|
| Submissions close Friday 4 December 2026, 2:00 PM Pacific (22:00 UTC), no extensions | To check against the official page |
| A project created after 30 October 2026 | First commit on 1 December 2026 |
| Public GitHub repository | **Private now. Your decision.** |
| Open-source license, shown in the repository's About section | **None yet. Your decision** (for example MIT or Apache-2.0) |
| `.kiro` folder at the root, not ignored | Committed, not ignored |
| Demo video under three minutes, public on YouTube | Not recorded. Script: [DEMO.md](DEMO.md) |
| A working test URL, or testing instructions | Voi is a Mac app with your keys, so there is no URL. The README's setup is the instruction. Confirm on the official page that this is accepted |
| Text description and a category | To write in the submission form |
| A write-up of how Kiro was used | Draft below |
| Optional: a social post with #KiroweenHackathon26 | Your decision |

## Draft: how Kiro was used

Only what is true. Change it if your memory differs.

- **Spec-driven development.** Voi was planned in Kiro: requirements in EARS form (R01 to R20), a design with correctness properties (P01 to P17) traced to requirements, and an ordered task list with feasibility gates. They are in `.kiro/specs/voi-mvp/`, kept as written, and the living copy is `.claude/specs/voi-mvp/`.
- **Steering.** Product, structure, technical and development steering documents in `.kiro/steering/` set the rules: voice first, no chat interface, fail closed, one file per commit, tests with every function.
- **Property-based testing.** The properties from the design are tested with Hypothesis, among them task states, capacity, revision fences and duplicate commands.
- **Hooks.** `.kiro/hooks/README.md` describes hooks, but none were installed. Do not claim them.
- **Implementation.** The code was written with Claude Code in fast mode, reviewed at milestones with Gemini, and every decision was logged in `docs/DECISIONS-LOG.md`.

## Before you submit

1. Decide on public and license. Then check that the history holds no keys and no personal data: a key search over all commits found none on 2026-12-03.
2. Record the demo with real services. It is the first real billed run of several parts, so expect surprises and keep the cuts honest.
3. Rerun `uv run pytest` and the free Mac tests on the commit you submit, and tag it.
