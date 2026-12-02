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
| ADR-08 | Local Porcupine wake | Verify custom phrase/access key/licensing |
| ADR-09 | Claude SDK, CLI fallback | Structured events; verify actual runtime auth |
| ADR-10 | Dedicated worktrees/copies | Human change isolation, not OS sandbox |
| ADR-11 | Scoped deterministic authorisation + tested containment | Disable unverified capability |
| ADR-12 | Local context metadata + on-demand image | No continuous surveillance |
| ADR-13 | Controlled cancel/restart redirection | Revision intent fenced before replacement; no terminal cancellation of task |
| ADR-14 | Single speaker, local idle TTS | Voice consistency secondary to reliability |
| ADR-15 | Private Unix IPC, foreground first | LaunchAgent optional after macOS tests |
| ADR-16 | No exact monetary cap promise | Provider enforcement/reporting uncertain |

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
