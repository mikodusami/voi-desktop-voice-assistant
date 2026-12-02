---
inclusion: always
---
# Repository structure
`src/voi/` modules: core, audio, voice, conversation, context, orchestration, execution, agents, memory, security, notifications, events, runtime, ipc, cli, platform/macos. Core cannot import provider/platform/persistence implementations. Tests: unit, property, integration, security, e2e, evaluation; experiments for feasibility; scripts for reproducible setup. Keep modules compact; introduce only needed files. `.kiro/specs/voi-mvp/` owns requirements/design/tasks, `docs/` supporting design and evidence, `CLAUDE.md` shared contributor guidance. Use explicit interfaces and typed payloads, UTC timestamps/monotonic deadlines, bounded buffers, redacted logging. Never commit generated artifacts containing personal data or credentials.
