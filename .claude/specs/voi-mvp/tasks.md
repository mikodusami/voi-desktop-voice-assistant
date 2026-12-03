# Implementation tasks — Voi MVP

All unchecked. Execute in dependency order; use Claude Code to review and implement tasks, recording tests and commits. Independent probes may run alongside foundation. Do not start P1 until MVP exit gate or explicit scope decision. Each task includes tests and evidence; no task is done solely because code was generated.

## Mandatory Definition of Done

Every implementation task must comply with `.claude/rules/development.md`.

A task cannot be marked complete until:

- [ ] Batch approved by the developer.
- [ ] Design approved before coding, for permissions, process supervision, emergency stop and agent containment.
- [ ] Corresponding test file created.
- [ ] Every applicable method has meaningful tests, written with the method.
- [ ] Refactoring completed where appropriate.
- [ ] All relevant tests pass, including the coverage gate.
- [ ] Type checking passes.
- [ ] Linting passes.
- [ ] Documentation reviewed.
- [ ] Requirement traceability verified.
- [ ] Batch explained to the developer.
- [ ] Milestone review completed, where the task ends a milestone.
- [ ] Developer grants final approval.

Strict mode, when the developer requests it, additionally requires:

- [ ] File design explained and approved.
- [ ] Source file created with fully documented stubs.
- [ ] Source contracts reviewed and approved.
- [ ] RED phase verified.
- [ ] Methods implemented incrementally.
- [ ] GREEN phase verified.

- [ ] 1. T01 — Bootstrap Python 3.12/uv package, minimal CLI, test harness, config and gitignore.
  - Add pytest/pytest-asyncio/Hypothesis; fake providers; secrets excluded; `doctor` reports missing dependencies honestly. Review spec in Claude Code.
  - _Requirements: R14, R16_
- [ ] 2. T02 — Run F1–F6 feasibility probes on actual Mac.
  - Record runtime API access/model and pinned SDK compatibility, wake licensing/model, audio, process/agent permissions and containment. F4 may complete after T04. No production enablement before relevant gate.
  - _Requirements: R01–R03, R05, R09–R10, R13_
- [ ] 3. T03 — Core models, SQLite migrations, command dedup, state transitions and event bus.
  - Test P02/P03/P04/P11 with fake data and rollback; keep transaction boundaries coherent.
  - _Requirements: R05, R06, R11, R16_
- [ ] 4. T04 — Minimal orchestrator, three workers, bounded queue, status and cancellation/revision fencing.
  - Fake executors; test P01/P02/P03/P07; fourth waits; cancellation only targets owned attempt; no uncertain retries.
  - _Requirements: R05, R06, R16_
- [ ] 5. T05 — Permission engine, scoped path/tool rules, process supervisor and emergency latch.
  - Enforce before enabling external tasks; test P05/P06/P12 and process termination; prepare isolated demo fixture. No arbitrary Bash.
  - _Requirements: R07, R12–R14, R16_
- [ ] 6. T06 — Headset-first audio backend + real Gemini Live session and barge-in.
  - Bound queues, local mute, session generation and recovery; fake tests + real microphone; if wake not ready use explicit development trigger only.
  - _Requirements: R01–R03_
- [ ] 7. T07 — Conversation routing and genuine Claude read-only vertical slice.
  - Typed high-level functions; durable acceptance; real agent worker with validated scope; status while speaking; cancel/redirect only after relevant gate; real artifact. Test P13/P14. If containment fails, do not enable on normal account.
  - _Requirements: R04–R06, R09, R12–R13_
- [ ] 8. T08 — Local wake word, minimal notification path and floating indicator.
  - Immediate speech buffer, idle timeout, single speech owner, background completion with local TTS; no standby transmission; test P08/P09. Vertical-slice milestone: Hey Voi -> Claude -> continuing conversation -> real result -> spoken notice.
  - Swift floating indicator (R17.1, R17.2, R17.4, R17.5, R17.7; ADR-29): appears on "Hey Voi", shows connecting, listening, thinking, speaking, muted or error, and never takes focus. Pull forward from T12 only the private local socket it needs. Show the IPC design and obtain approval before coding. Test P15.
  - _Requirements: R01–R03, R15, R17_
- [ ] 9. T09 — Native filesystem, approved test command and source-backed research report.
  - Built (D-056): finding, listing and reading files by voice, one folder per Claude job, computer questions. Also built (D-060): running a project's tests and web research with sources and saved reports. Still open: F4 with three real jobs and voice, and one real billed research run.
  - Validate actual paths and command identity; bounded output; real sources; Markdown report, real test exit; three independent tasks with voice (F4).
  - _Requirements: R05, R07–R08, R12–R13_
- [ ] 15. T15 — Companion panel and menu bar icon. (Numbered last to keep the existing IDs; do it after T09, once real tasks exist, and before T13.)
  - Built early at the developer's request (D-054, D-058): computer vitals, job list, opening by voice, and a menu bar icon with talk, mute and wake listening. The rest was built in D-080: STOP, mute, microphone and answer delay. Still open: a human click on STOP.
  - Opens only when the user clicks or asks: committed task states and elapsed time, microphone name and level, connection state, measured answer delay, Mute and STOP. STOP engages the emergency latch even if Voi is unresponsive; show this design and obtain approval before coding. No chat field, no transcript history, no invented progress or cost. Test P15.
  - _Requirements: R05, R14, R17_
- [ ] 16. T16 — Live work map, the developer's end goal for the Swift app (D-055). (Do it after T15 and T09, before T13.)
  - Built (D-081). Still open: watching a real, long job.
  - Voi in the middle, one branch per current task, and under each task the steps that its worker reported: for Claude, the files read and searches made. All tasks visible at once; one task can be opened for detail. Finished and failed work looks different, with words as well as colour. Needs progress events from the workers, for example Claude Code's streamed output. Show the design of that stream before coding it, because it comes from the sandboxed agent and is untrusted text. Only reported facts, no invented steps or percentages. Little processor use, and none while hidden. Test P15.
  - _Requirements: R05, R09, R13, R17_
- [ ] 10. T10 — macOS context and immutable anchors.
  - Built (D-062): the front app, window title and document, one picture on request, and an unchangeable anchor with drift detection. Still open: F5 with the real permissions.
  - App/window metadata, authorised on-demand screenshot, explicit workspace; verify focus unchanged and drift. F5 evidence, P10.
  - _Requirements: R10, R12–R13_
- [ ] 11. T11 — Isolated Claude writes, reviewable diffs, controlled redirection.
  - Built (D-067, D-068): editing a copy, tests on it, review window, terminal commands, exact approval, undo, standing approval (off) and continuing earlier changes. Still open: one real billed editing job, and a click and a spoken yes by the developer.
  - Confirm containment; preserve uncommitted context explicitly; no auto merge; stop/reconcile old attempt before replacement; test real cancellation and stale callbacks.
  - _Requirements: R06, R09–R10, R12–R13_
- [ ] 18. T18 — Model choice and cost control. (Do it right after T11 and before T17, because browser jobs use many model calls.)
  - Built (D-071, D-072): ladder, one step up, cost record, monthly limit, terminal, panel and voice. Still open: comparing the rungs on sample jobs, which is billed and needs approval, and checking the estimates against a real bill.
  - The voice model fills in how hard a job is (simple, normal, hard); Voi maps that to models from a local list, so the choice costs no extra call. One step up after a failure, within the cost limit. Per-job cost record, monthly limit, and both on the computer panel. Compare models on a small set of sample jobs before choosing defaults, with the developer's approval for the cost (D-050).
  - _Requirements: R19_
- [ ] 19. T19 — Any project, any work (D-071). (Do it after T18 and before T17, which becomes one more ability of the same worker.)
  - Parts 1 and 2 built (D-083): the workbench, documents, test commands, big folders in part, the wake phrase in other languages. Part 3, acting on the Mac, needs its own design. Still open: a real billed job by the developer.
  - One general worker instead of a fixed menu: it plans, reads, writes, runs contained programs, researches and hands in files or changes for approval. Any file type, any language, large folders in part. Testing of any project, proposed once and remembered. Wake phrase and spoken answers in the Mac's language where Apple supports it. Show the design and obtain approval before coding, because running unknown commands is a containment decision (R13).
  - _Requirements: R04, R07, R09, R12–R13, R20_
- [ ] 17. T17 — Background browser, the original reason for Voi (D-066). (Do it after T11, whose approval of exact changes it reuses, and after T18. Before T13.)
  - Built (D-082): reading, steps by click, signing in by hand, taking over. Still open: a first real website, a real login and a real billed job, each by the developer.
  - A separate Chrome with its own profile, off screen unless the user asks to see it; the user logs in by hand once per site. Start read-only: open, search, read, summarise, save with sources. Then single approved actions. Site list per job, page text as untrusted data, stop on challenges, take-over and pause, emergency stop closes it. Steps appear on the live map (T16). Show the design and obtain approval before coding. First probe: whether Chrome can be driven through a private pipe, without an open port, and contained. Attack it with hostile pages before any real login. Warn about sites whose terms forbid automation, such as LinkedIn.
  - _Requirements: R12–R13, R18_
- [ ] 12. T12 — Complete local IPC/CLI (the socket starts in T08), shutdown/recovery, history, data deletion and notifications.
  - Built (D-076): background start, one instance, terminal door, jobs, news that waits, forgetting, log. Still open: the developer's own background start; starting at login; withdrawing a single grant.
  - Emergency commands offline; private socket; single instance; no blind replay; persisted/reconstructed pending notices; silent mode, consolidation, duplicate prevention; diagnostic output.
  - _Requirements: R11, R14–R16_
- [ ] 13. T13 — Acceptance, security and failure testing.
  - Done for what exists (D-078), see `docs/ACCEPTANCE.md`. Still open: everything listed there as not run, and repeating it after T15, T16, T17 and T19. Repeated on 2026-12-03 (D-084).
  - Run all R/P tests, actual Mac probes, golden workflow, document failures/limitations and reduce unsafe scope transparently. Pin dependencies and provide reproducible setup.
  - _Requirements: R01–R19_
- [ ] 14. T14 — Hackathon evidence and submission preparation.
  - Prepared (D-084): README, demo script, submission checklist with a draft Kiro write-up. Open, all for the developer: public repository, license, recording, submission, tag.
  - Verify official rules/deadline; record genuine demo, README setup and limitations, Kiro spec/property tests/hooks and commits. No unsupported claims. Tag validated version.
  - _Requirements: R01–R19_

## Optional after MVP

Situation report, VS Code extension, AI Council, additional providers. Select by demo impact and remaining time, with security gates and tests. See docs/ROADMAP.md.
