# Architecture decisions and reconciliations
2026-12-01 ET baseline. Decisions are provisional until tested; record superseding ADRs with reason and requirement impact.

| ID | Decision | Rationale / caveat |
|---|---|---|
| ADR-01 | macOS first; 14+ provisional | Screen capture convenience; verify target |
| ADR-02 | Voice only + terminal admin | Context switching is governing problem |
| ADR-03 | Python async modular monolith | Minimise infrastructure; worker isolation |
| ADR-04 | Independent voice/task lifecycles | Continuous conversation |
| ADR-05 | Commands + committed events + SQLite current state | No full event sourcing |
| ADR-06 | Configurable provider adapters | API access and model IDs not established |
| ADR-07 | Gemini Live, headset first | Low latency; verify echo/barge-in |
| ADR-08 | **Superseded by ADR-22.** Local Porcupine wake | Verify custom phrase/access key/licensing |
| ADR-09 | Claude SDK, CLI fallback | Structured events; verify actual runtime auth |
| ADR-10 | Dedicated worktrees/copies | Human change isolation, not OS sandbox |
| ADR-11 | Scoped deterministic authorisation + tested containment | Disable unverified capability |
| ADR-12 | Local context metadata + on-demand image | No continuous surveillance |
| ADR-13 | Controlled cancel/restart redirection | Revision intent fenced before replacement; no terminal cancellation of task |
| ADR-14 | Single speaker, local idle TTS | Voice consistency secondary to reliability |
| ADR-15 | Private Unix IPC, foreground first | LaunchAgent optional after macOS tests |
| ADR-16 | No exact monetary cap promise | Provider enforcement/reporting uncertain |
| ADR-17 | Config departs from comp12 §12 sample: `agents.claude.enabled` defaults false; no `allow_arbitrary_shell`/`allow_privileged_operations` settings; no `[application] environment`; no default `voice.model`; `default_timeout_seconds` renamed `default_task_timeout_seconds` | Unverified executable capability stays off until containment passes (SECURITY.md, R13.2); shell/privilege limits are fixed invariants, not options (R13.3); model ID unverified (ADR-06); rename avoids confusion with Claude attempt timeout. Log D-009, D-021 |
| ADR-18 | Cross-field limits are runtime orchestrator rules, not config validation: Claude sessions occupy task slots; attempt ceiling = min(attempt timeout, remaining task budget) | Load-time checks rejected valid single-limit changes (e.g. tasks = 1 alone) even with Claude disabled; "bounded by remaining task budget" is a runtime rule (R05). Log D-013 |
| ADR-19 | **Superseded by ADR-21.** MVP config ceilings: 3 concurrent tasks, 50 queued, 3 Claude sessions; lowering allowed | Matches R05 and LLD §2; raising a ceiling needs a superseding ADR plus F4 concurrency-probe evidence (FEASIBILITY.md). Log D-017, D-021. *Superseded note: the 3-session ceiling did not match LLD §2, which sets 2 Claude sessions; ADR-21 corrects it.* |
| ADR-20 | Config errors never echo input values or file key names; unknown keys report parent table only; TOML syntax errors use fixed text with line/column; ConfigError not chained | Secrets pasted as values or keys must not reach terminal/logs (R13.4); only first TOML syntax error reported. Log D-014, D-021 |
| ADR-21 | Supersedes ADR-19. MVP capacity ceilings: 3 concurrent tasks, 50 queued, 2 Claude sessions until the F4 concurrency probe passes; lowering allowed. Finiteness ceilings: task timeout and Claude attempt timeout ≤ 86,400 s, voice inactivity ≤ 3,600 s, notification consolidation ≤ 60 s, log retention ≤ 3,650 days, Claude max turns ≤ 500 | Capacity ceilings follow R05, LLD §2 (3 tasks, 2 Claude sessions, 50 queued) and ROADMAP (more sessions only after capacity validation); raising one needs a superseding ADR plus F4 evidence (FEASIBILITY.md). Finiteness ceilings do not tune behaviour; they keep values finite and sane: a 4,000-digit timeout loaded and then overflowed float conversion, and `retention_days = 999999999999` overflowed timedelta. Consolidation follows LLD §11 (deferral about 60 s at most). Log D-025 |
| ADR-22 | Supersedes ADR-08. No Picovoice. Wake detection runs on-device with no access key; F2 chooses the engine: Apple SpeechAnalyzer (transcribe locally, match the phrase), then sherpa-onnx, then openWakeWord. The wake phrase is provisional | Picovoice's FAQ offers no personal or non-commercial plan. Offline check with synthetic voices on macOS 26.6.2: "Hey Voi" was transcribed as "Hey boy" in 6 of 6 voices, with or without contextual strings; "Hey Voyager" was correct in 4 of 4 with SpeechTranscriber. Not yet tested with a real voice, live microphone, CPU use or false triggers. SpeechAnalyzer needs macOS 26 and a Swift helper. Log D-035 |
| ADR-23 | State tables store each record as JSON plus the columns SQL needs for constraints and lookups | Departs from comp9 §6 (preliminary): less mapping code; no query needs more columns. Log D-034 |
| ADR-24 | The event bus wakes subscribers, which read committed events from the store by sequence; no per-subscriber queue | Departs from comp1 §11 (`asyncio.Queue`): bounded memory and no loss for slow subscribers; in order, at least once as LLD §1 requires. Log D-034 |
| ADR-25 | `permission_grant_id` and `context_id` are optional and unlinked until T05 and T10 add their tables | Departs from comp9 §6.1. T05 must make the grant mandatory before any real executor is enabled (R12). Log D-034 |
| ADR-26 | One grant per task, created with the task from a local deny-all template; no session, workspace or persistent grant scopes. Fulfils the condition in ADR-25 | Departs from comp10 §4; narrower authority and fewer rules to verify. Log D-038 |
| ADR-27 | Playback buffer of 120 s instead of 2 s; PortAudio resamples, so NumPy and soxr are not used; tool calls are refused after lost microphone audio until the turn completes | Departs from LLD §3: models send speech faster than real time, and a short buffer would drop answers or block receiving. Log D-039 |
| ADR-28 | Hackathon build: local, single user, developer's own keys. Later product: paid subscription with provider access brokered by the developer's server; no provider key inside the app; credentials come from one replaceable source | Customers must not manage keys, and an embedded key can be extracted. On-device safety stays in both versions. Multi-user service remains out of MVP scope. Log D-040 |
| ADR-29 | Native Swift visual companion: floating non-activating indicator (T08), then panel and menu bar icon (T15), connected over the private Unix IPC. Python keeps all state and decisions; the terminal stays | Users need to see that Voi hears them. Refines "terminal only for administration"; chat UI, web dashboard and focus changes stay excluded. Part of T12's IPC moves to T08. Not yet designed in detail or built. Log D-045 |
| ADR-30 | Read-only Claude runs as the installed Claude Code CLI inside a macOS sandbox, on a copy of one folder, behind a local gatekeeper that holds the API key. The Agent SDK is not used | One native program is easier to sandbox than Python plus an SDK, and needs no new dependency. The key never enters the sandbox. New settings: `folder`, `model`, `max_budget_usd`. `max_turns` counts API requests, enforced by the gatekeeper. Log D-049 |
| ADR-31 | Voi uses an Anthropic API key for Claude, never a Claude plan login. Limits ADR-28: Claude Code may not be resold or paid for on behalf of customers without an agreement with Anthropic | Anthropic's Claude Code legal page (read 2026-12-02): products should use API keys, may not collect or store plan credentials, and each end user must authenticate with their own account. The paid product needs either customers' own accounts, an agreement, or another agent on the API. Not legal advice; check before selling. Log D-049 |

## Resolved inconsistencies
- Risk nomenclature: READ_ONLY, REVERSIBLE, CONSEQUENTIAL, PRIVILEGED; P0/P1/P2 refer only to delivery priority.
- Revisions identify changed objectives; independent state version handles concurrent updates. Redirection is an intent within cancellation/reconciliation, not terminal task cancellation. Attempt statuses are separate from task states.
- Blocked/cancelling execution counts toward capacity while live; interrupted-but-unverified execution also retains a reservation.
- Default timeouts: 30-minute task budget, 15-minute Claude attempt ceiling bounded by remaining task budget; retry max 1 only if safe.
- Audio: headset operation accepted as validated MVP fallback; native speaker echo cancellation enhancement if time permits. Barge-in remains P0.
- Context: generic window metadata on demand and configured workspace P0; selected text/VS Code extension and precise automatic result placement P1. No claim of universal AX compatibility.
- Notifications: silent mode P0; full focus policy and situation reports P1. No speech overlap.
- Security: agent tool policy alone is insufficient; containment or isolated demo must be verified before enablement. Security cannot be deferred to end of implementation.
- Kiro hook configuration generated/validated in actual IDE, not fabricated here. Provider versions and event rules verified during feasibility; no hardcoded unverified model ID.
