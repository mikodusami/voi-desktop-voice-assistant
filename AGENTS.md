## Mandatory Development Workflow

Read and comply with `.claude/rules/development.md` before creating or modifying any project file.

Voi has two development modes. `.claude/rules/development.md` defines both and names the current one, which is fast mode.

### Fast mode (current)

1. Obtain developer approval for a batch: one module or a named set of steps.
2. For permissions, process supervision, emergency stop and agent containment, show the design and obtain approval before coding, even inside an approved batch.
3. Write each function together with its tests, and run them before moving on.
4. Before each commit, pass ruff check, ruff format check, mypy and pytest with the coverage gate.
5. Commit one project file at a time. Never push.
6. End each batch with a plain-language explanation of what was built and how it works.

Do not work outside the approved batch. Gemini, run by the developer, reviews at milestones.

### Strict mode (when the developer requests it)

Strict mode is contract-first Test-Driven Development with incremental human review. Create or modify only one project file at a time.

The sequence is:

1. Explain the file's design.
2. Obtain developer approval.
3. Create fully documented class and method stubs.
4. Obtain developer approval.
5. Create comprehensive tests for the source file.
6. Obtain developer approval.
7. Run the tests and verify expected failures.
8. Implement one method at a time.
9. Run the relevant tests.
10. Explain the implementation and obtain approval.
11. Refactor and verify.
12. Obtain final approval before proceeding to another file.

In strict mode, do not bypass approval checkpoints, batch multiple files or implement an entire component automatically.

### Both modes

Developer comprehension is an explicit engineering objective.

## Never Spend the Developer's Money by Accident

**DO NOT RUN ANYTHING THAT COSTS MONEY UNLESS THE DEVELOPER HAS APPROVED THAT RUN (D-050).** This covers paid tests, live provider calls and experiments that use a real API key.

- Say what would run, which service is billed and roughly what it costs. Then wait for a yes. One yes covers one run, not repeats.
- Every test that can reach a paid service has the `real_provider` marker, whatever other markers it has.
- `tests/conftest.py` skips those tests unless `VOI_SPEND_MONEY=yes` is set. Never set it without that approval, and never put it in a file, profile or script.
- Before using `-m`, run the same command with `--collect-only` and read the list.
- If money is spent by mistake, stop and tell the developer at once.

## Keep It General

**Voi is for any project, any request and any prompt (D-071).** Examples from a conversation illustrate a need. They are never the design.

- Build the general mechanism first. Recognise common cases as shortcuts, never as limits.
- For what is not recognised: work it out, ask the user, or say honestly what cannot be done. Never force it into the nearest known case.
- Keep names, categories, prompts and tool descriptions free of one language, framework, profession or example, unless the code truly needs one. Vary the examples in tests.
- What changes over time, such as models, prices and recipes, is data or configuration.
- **Permissions are the exception.** What Voi understands is open. What it may touch stays narrow, explicit and denied by default.

## Code Style

Every agent that writes or reviews code here follows this section. It overrides older style rules, including the Sphinx rules in `.kiro/steering/development.md`, which is a frozen record.

### Imports (D-044)

Import Voi's modules, not the names inside them, so each use shows where it comes from.

```python
# Yes
from voi.memory import database

except database.DatabaseError as error: ...

# No
from voi.memory.database import DatabaseError
```

- If a module name clashes with another module, variable, parameter or function in the file, put the folder name in front: `from voi.voice import session as voice_session`, `from voi.security import models as security_models`.
- Standard library and third-party imports keep their usual form: `from pathlib import Path`, `import typer`.
- Tests follow the same rule. Replace a function in the module that owns it: `monkeypatch.setattr(credentials, "read_credential", fake)`.

### Comments and docstrings (D-043)

- Plain language, easy to understand, and funny where it helps. No Sphinx fields such as `:param:`.
- Every module, class, method and function has a docstring.
- A joke never replaces a fact. Security warnings, errors, side effects, limits and requirement IDs stay, in plain words.
- Text that users see, such as `--help` and error messages, stays straightforward.
- `src/voi/cli/app.py` is the reference example.

### Older files

Files are converted one at a time during the codebase walkthrough. Until then, an older file may use the old style; do not convert files outside an approved batch. New files use this style from the start.

## Decisions Log

Read `docs/DECISIONS-LOG.md` before starting work. It records what was decided during implementation, when, why, and which files were affected.

Append a new entry for every decision, following the entry format in that file. Timestamps are UTC (`date -u`). The log is append-only: never edit or delete a past entry; supersede it with a new entry instead. Decisions that change a specification contract also need an ADR in `docs/DECISIONS.md`.
