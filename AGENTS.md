## Mandatory Development Workflow

Read and comply with `.kiro/steering/development.md` before creating or modifying any project file.

The project follows strict contract-first Test-Driven Development with incremental human review.

Create or modify only one project file at a time.

The mandatory sequence is:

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

Do not bypass approval checkpoints, batch multiple files or implement an entire component automatically.

Developer comprehension is an explicit engineering objective.

## Decisions Log

Read `docs/DECISIONS-LOG.md` before starting work. It records what was decided during implementation, when, why, and which files were affected.

Append a new entry for every decision, following the entry format in that file. Timestamps are UTC (`date -u`). The log is append-only: never edit or delete a past entry; supersede it with a new entry instead. Decisions that change a specification contract also need an ADR in `docs/DECISIONS.md`.
