# Validation strategy
No tests executed in this planning bundle. Record actual commands, environment, observed outcomes and evidence as implementation proceeds. Mock tests do not prove provider or OS behavior.

| Test layer | Scope |
|---|---|
| Unit | Domain, transitions, schema validation, path checks, routing, notifications |
| Property (Hypothesis) | State invariants, capacity, revision fences, dedup, approval binding, queue bounds |
| Integration (fake providers) | 3 overlapping tasks, fourth queued, cancellation races, restart, DB rollback, notification delivery |
| Security | Scope escape, injection, invalid approval, credential leakage, worker containment, emergency stop |
| Real macOS | Wake, audio, barge-in, permissions, screenshots, actual Claude/research/test execution |
| E2E | Golden workflow; network interruption, cancellation, redirection, persistence |

## Correctness properties
P01: active execution reservations <= configured capacity even during cancellation/blocked live work (R05).
P02: only allowed lifecycle transitions commit; cancellation is not terminal before verified stop (R06, R16).
P03: stale revision/attempt callbacks cannot mutate current state (R06, R11).
P04: duplicate committed command + same hash returns original response; different hash rejects; no duplicate local task (R16).
P05: expired/revoked/mismatched grant or approval cannot authorise operation; one-time approval consumed once (R12).
P06: invalid paths/commands and unregistered tools rejected, including adversarial cases (R07, R13).
P07: one worker failure/cancellation/voice disconnect leaves unrelated assignments unaffected (R03, R05, R16).
P08: no standby/muted audio transmitted; bounded audio queues; old playback generations discarded (R01–R03).
P09: one speaker at a time; duplicate/stale notifications suppressed; silent mode honoured (R15).
P10: task context remains fixed after foreground switch; drift blocks unsafe application (R10).
P11: committed task/result/event and dedup updates atomic; failure rolls back (R11, R16).
P12: emergency latch prevents new protected work without cloud connection (R14).
P15: the companion shows only reported state, shows a lost connection, never takes focus and has no more authority than the CLI (R17).
P16: browser jobs never touch the user's browser, input or focus, stay on their sites and stop before consequential steps (R18).
P17: no job exceeds its model level or cost limits by a model's own wish (R19).

Generate task traces including simultaneous completion/cancel/redirect, malformed commands, duplicate delivery, permission revocation and worker failures. Use fake monotonic clock, seeded property tests on failure, isolated temporary DB and filesystem. Avoid sleep-based flaky tests where possible. Verify three asynchronous 5 s jobs overlap (~5 s, not 15 s) with tolerances; verify fourth queues. Record measured wake/response/barge-in/cancel acknowledgement latency per docs/PRD.md. Run 20 quiet wake trials, 30 min representative false-trigger trial and 60 min soak if feasible; preliminary only. Start with a small labelled conversational corpus (explicit delegation, ambiguity, compound, thinking aloud, permissions), expand toward 150; target >=95% intent/reference accuracy, no unauthorised actions in tested cases. No safety guarantees based solely on model evaluation.

## Release gate
All enabled P0 features pass relevant automated and real tests; no known critical security defects; golden workflow repeated at least 3 times; errors and limitations documented. If a P0 capability fails, disable it or explicitly identify reduced MVP scope. Record real results below, not fabricated numbers.

| Gate | Evidence | Status |
|---|---|---|
| Voice and wake | F1 provider, 2026-12-02: 3 of 3 real `gemini-3.8-live` runs with generated speech passed (answer about 1.2 s after speech ended; interruption; tool call). Real microphone, 2026-12-02: the developer held one spoken conversation of several turns through `voi start --foreground` (D-043). A second real conversation, 2026-12-02: computer question, panel opened and closed by voice, project and file search, and reading files all worked (D-057). Echo without headphones and barge-in time not tested. Wake, 2026-12-02: the real Swift app woke for "Hey Voi" in 6 of 6 macOS voices, passed on only the words after it and ignored similar sentences, with generated speech from files (D-052); no real microphone, false-trigger or battery trial yet. Log D-041 | PARTIAL |
| Claude and cancellation | 2026-12-02: real Claude Code 2.1.334 in the sandbox against a fake Anthropic server read and searched the copy, met the turn limit and stopped verifiably when cancelled (D-049). Editing, 2026-12-03: the same real Claude Code was told to write to the real project, a Git hook and the shell; only its edit to the copy survived (D-068). The real Swift app understood "Apply it" from generated speech and ignored parts of sentences and a locked screen. Costs, 2026-12-03: the same real Claude Code worked with each of the four rungs against the fake server, and each cost was known (D-072). No job with the real Anthropic service yet | PARTIAL |
| Three assignments and ongoing voice | Pending | NOT RUN |
| Context and source-backed report | Research with a fake Google: reports need attached sources (D-060). No real search yet. Front window, pictures and anchors pass with a pretend app (D-062); F5 with real permissions not run | PARTIAL |
| Containment and emergency | Emergency latch, process stopping and file access pass automated tests on macOS 26.6.2 (D-038). F6 for read-only Claude: attacks on the sandbox, gatekeeper and folder copier pass on this Mac (D-049). Escaped descendants that leave the process group and Claude with write access are not covered | PARTIAL |
| Visual companion (R17) | Indicator and private socket built: focus check, attacks on the socket and app exit pass on this Mac (D-052). Not seen in a real conversation. Panel with computer vitals: readings agree with macOS, focus stays put, 0% CPU hidden and 0.65% of one core open on this Mac after the redesign (D-055). Location permission, dragging and the close button not tried by hand. Mute and STOP controls are not built | PARTIAL |
| Background browser (R18) | 2026-12-03: hostile pages on a local internet and whole jobs with the real Chrome, the real Claude Code and a fake Anthropic pass (D-082). No real website, login or billed job yet | PARTIAL |
| Model choice and cost (R19) | Passes with fakes and with the real Claude Code on every rung (D-072). No comparison with a real bill | PARTIAL |
| Review hardening (ADR-44) | 2026-12-03: 1,408 tests and all 20 free Mac tests pass (D-073). Headphone changes, sleep, locking by hand and the first microphone question not tried | PARTIAL |
| Golden workflow | Pending | NOT RUN |
