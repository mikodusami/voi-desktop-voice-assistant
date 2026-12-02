---
inclusion: always
---
# Technical steering
Python 3.12/uv, asyncio, Pydantic, SQLite/aiosqlite, pytest and Hypothesis. Local modular monolith, external supervised workers, provider adapters, one task-state owner and speech owner. No unnecessary network server, React/Electron, distributed queues or vector DB. Validate real provider access before pinning SDK/model. Fail closed on protected operations; no arbitrary shell, ambient tools or automatic merge. Worktrees/process groups are not sandboxes. No keys in prompts/logs/Git. Local IPC only. Each requirement has tests; fake providers for deterministic tests, real Mac probes for hardware/security. Commit spec updates when changing contracts. See docs/SECURITY.md and docs/DECISIONS.md.
