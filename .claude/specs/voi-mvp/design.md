# Design — Voi MVP
Version 1.0. Requirements are normative; see ../../../docs/ARCHITECTURE.md, ../../../docs/LLD.md, ../../../docs/SECURITY.md and ../../../docs/DECISIONS.md for technical detail. The system is a local async modular monolith with supervised external workers, provider adapters, one authoritative state writer and one audio output owner.

## Interfaces and data flow
AudioBackend -> RealtimeVoiceProvider -> ConversationController -> TaskOrchestrator -> ExecutionGateway -> PermissionEngine -> Tool/AgentAdapter -> ProcessSupervisor. ContextManager supplies immutable snapshots; StateStore persists committed state and events; NotificationManager consumes verified events and coordinates speech. CLI connects through local Unix IPC and shares command path. Typed Pydantic schemas; app-assigned identities and grants. No model-controlled direct shell or desktop automation. Separate voice and task lifecycles; immediate durable acceptance, background execution, verified completion.

## Requirement traceability and correctness properties
| Property | Requirement | Verification |
|---|---|---|
| P01 Capacity never exceeded, including live blocked/cancelling work | R05 | Hypothesis task traces + 3-worker integration |
| P02 Only legal transitions; no cancelled until verified stop | R06, R16 | State machine and process tests |
| P03 Superseded revision/attempt cannot commit current result | R06, R11 | Generated event orderings |
| P04 Duplicate committed request idempotent | R16 | Duplicate/concurrent DB commands |
| P05 Grants and single-use approvals always scoped, current | R12 | Generated grants, hashes, expiry and revocation |
| P06 Tool/path policy rejects unauthorised requests | R07, R13 | Adversarial path/command/agent tests |
| P07 Unrelated tasks survive worker/voice failures | R03, R05, R16 | Failure injection |
| P08 No standby/muted audio transmission; bounded queues and valid playback generation | R01–R03 | Fake audio/provider + hardware tests |
| P09 One speech owner; no duplicate/stale notices | R15 | Event replay, fake playback |
| P10 Origin anchor stable; drift detected | R10 | Foreground switch and file change |
| P11 Atomic local state/result/event/dedup commits | R11, R16 | SQLite rollback/crash tests |
| P12 Emergency latch independent of cloud | R14 | Provider offline IPC test |
| P13 Intent and task target grounded; ambiguous consequential action blocked | R04 | Labelled utterance tests, deterministic guard tests |
| P14 Real research has source URLs; real Claude changes reviewable and isolated | R08–R09 | Actual provider and artifact verification |
| P15 Companion shows only reported state, never takes focus and has no more authority than the CLI | R17 | Fake IPC peer, disconnect and refused-peer tests; focus check on a real Mac |
| P16 Browser jobs never touch the user's browser, input or focus, stay on their sites and stop before every consequential step | R18 | Hostile test pages, separate-profile check, focus and input check on a real Mac |
| P17 No job exceeds its model level or cost limits by a model's own wish | R19 | Generated jobs and failures with fake prices |

## Visual companion (R17, ADR-29)
A native Swift app: a floating non-activating indicator, then an on-demand panel and a menu bar icon. It is a view, not a second owner of state. Voi publishes state over the private Unix IPC; the companion sends back only the same commands as the CLI. It holds no tasks, grants, provider keys or business rules. Any input to Voi stays voice or a button; there is no chat field or transcript history. The IPC and STOP design needs developer approval before coding.

## Background browser and model choice (R18, R19, ADR-40, ADR-41)
Planned, not designed in detail. The browser is another supervised worker with its own profile and allowance; it reuses the task engine, approvals and emergency stop. Model choice is a local table in the orchestration settings, applied when a job starts.

## Error handling
Fail closed on unavailable state/security; isolate individual worker failures; bounded provider reconnect; degrade missing OS permission; record unresolved execution and retain capacity until reconciled; never replay uncertain effects. External content untrusted. See security release gates.

## Implementation layout
`src/voi/{core,audio,voice,conversation,context,orchestration,execution,agents,memory,security,notifications,events,runtime,ipc,cli,platform/macos}` plus `tests/{unit,property,integration,security,e2e,evaluation}`, `experiments/`, `scripts/`. Start with minimal modules; no empty scaffolding solely to mirror conceptual design.

## Testing
Implement deterministic fake adapters first; map tests to R/P IDs. Use real macOS integration gates for audio, wake, actual Claude, context and containment. See docs/TESTING.md. All tests and performance targets are unexecuted. Pin dependencies only after probe validation.
