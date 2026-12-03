# Product requirements and scope
Normative acceptance criteria: [Requirements](../.claude/specs/voi-mvp/requirements.md). P0 means required for the intended MVP; a failed gate means disclose the limitation or disable that capability, not silently lower the bar.

| Domain | P0 scope | Requirement |
|---|---|---|
| Voice | Local wake phrase, natural full-duplex audio, follow-up session, barge-in, mute | R01–R03 |
| Interpretation | Intent routing, thinking aloud vs authorisation, task references, compound requests | R04 |
| Concurrency | Three independent active assignments, queue, status, cancel and redirect | R05–R06 |
| Execution | Registered tools, file operations, trusted command execution, sourced research and Claude | R07–R09 |
| Context | Active application/window where available, authorised on-demand screenshot, originating workspace and result anchor | R10 |
| Memory | Temporary dialogue, durable task history and artifacts, inspect/delete | R11 |
| Autonomy and security | Bounded scopes, budgets, approvals, containment, audit, revocation, emergency controls | R12–R13 |
| Reliability | Local administration, fault isolation, conservative recovery and notifications | R14–R16 |
| Visual companion | Floating indicator with T08; on-demand panel and menu bar icon with T15. Never takes focus; voice works without it | R17 |
| Background browser | Separate browser and profile, user logs in by hand, approval before consequential steps | R18 |
| Model choice and cost | Cheapest suitable model, recorded cost, monthly limit | R19 |

## Experience
Wake with “Hey Voi”; continue speaking without waiting for connection. Delegate multiple assignments in one utterance or successive turns. Ask about actual progress, correct the objective, cancel a named task or all tasks. Voi may make reasonable low-risk assumptions but asks when ambiguity changes consequences. Independent tasks keep running when conversation ends. Save outputs to authorised paths and preserve coding changes separately; no automatic merge or foreground takeover.

## Provisional performance objectives
Wake detection <500 ms after phrase completion; simple acknowledgement <1.5 s where feasible; simple spoken response onset <2 s; local acceptance <500 ms; cancellation request acknowledgement <1 s (not termination); playback interruption <200 ms after detected speech. Measure end-to-end and report device, network, sample size, p50/p95 and failures. These are targets, not promises.

Three concurrent assignments; initial maximum two Claude sessions (configurable); queue limit 50; 30-minute task deadline; 15-minute Claude default; one safe retry at most; 30-second idle conversation timeout. User controls cost limits. No exact dollar cap claim unless enforced by provider; budget exhaustion blocks further calls.

## MVP demo and exit
Voice-to-Claude vertical slice first, then research and trusted tests in parallel, context, safe redirection, notifications, fault tests. See docs/DEMO.md and docs/TESTING.md. Do not equate the design with implemented functionality. P1/P2 remain deferred until the P0 gate is satisfied.
