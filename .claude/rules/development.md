# Development Methodology

Voi has two development modes. Fast mode is the current mode. Strict mode is the full methodology below it and is used when the developer requests it.

## Current mode: fast mode (approved 2026-12-02T06:06Z, D-029)

### How work proceeds

- Per function: write it to the file, write its tests (thorough edge cases, proper unit tests, integration tests where components meet), run them and move on.
- No approval stops between files or functions. The developer approves a batch (one module or a named set of steps) and the batch then runs to completion.
- No separate stub, RED or approval phases.

### Rules that still apply

- Tests are written with each function, never deferred.
- One project file per commit, with a conventional commit message (`feat:`, `fix:`, `docs:`, `chore:`, `refactor:`, `test:`). Stage files by name. Hooks stay on. Never push.
- Before each commit, on the working tree: `ruff check .`, `ruff format --check .`, `mypy src tests` and `pytest` with the coverage gate (`fail_under = 90`) all pass.
- Docstrings and comments are in plain language: easy to understand, and funny where it helps (D-043). Sphinx fields are not needed. Every module, class, method and function still has one.
- A joke never replaces a fact. Security warnings, errors, side effects, limits and requirement IDs stay, in plain words. Text that users see, such as `--help` and error messages, stays straightforward.
- Existing files keep their Sphinx docstrings until the walkthrough reaches them.
- Every decision gets an entry in `docs/DECISIONS-LOG.md`.

### Rigor matches risk

- Full rigor, including adversarial tests, for security-critical code: permissions, path validation, process supervision, IPC, emergency stop and secret handling.
- Plumbing (CLI, doctor, models, wiring) gets focused tests of Voi's own behaviour, without re-testing library behaviour.
- For permissions, process supervision, emergency stop and agent containment, show the developer the design and get approval before coding, even inside an approved batch.

### Reviews

External reviews (Gemini, run by the developer; Claude Code writes the code, so it does not review it) happen at milestones only: the end of T01, the end of T03/T04, and the T08 vertical slice.

### Relation to strict mode

These strict-mode sections still apply in fast mode:

- Section 4 (Python Documentation Standard), except its Sphinx format and fields, which D-043 replaces with plain language.
- Section 5 (Testing Standards), in full.
- Section 7 (Prohibited Development Behaviour), except "Proceeding beyond a developer approval checkpoint" and "Writing production logic before corresponding tests". Fast mode has no checkpoints inside an approved batch, and a function and its tests are written together without a separate stub or RED step. Approval of a batch counts as permission for the files that batch names.

Fast mode relaxes these strict-mode items:

- Section 1: per-step approval is replaced by batch approval and milestone reviews.
- Section 2: one project file per commit is kept; the explanations before and after each file and the approval stop after each step are dropped.
- Section 3: Phases 1 to 6 collapse into "write the function, write its tests, run them". Phase 7 gates (tests, type checking, linting, documentation, requirements, invariants) still apply before each commit; the developer's approval moves to the milestone reviews.
- Section 6: explanations are given in the batch report and on request instead of for every file.

The developer can switch back to strict mode at any time by saying so.

## Strict mode (used when the developer requests it)

### 1. Governing Principles

Voi shall be developed using strict Test-Driven Development (TDD), contract-first design and incremental human review.

The developer must understand and approve the code being introduced into the repository.

Prioritise correctness, readability, maintainability and developer comprehension over implementation speed.

### 2. Single-File Development Policy

- Create or modify only one project file per development step.
- Do not generate multiple source files simultaneously.
- Do not scaffold entire components without explicit authorisation.
- Before creating a file, explain its purpose, responsibilities, dependencies and architectural significance.
- After creating or modifying a file, explain its contents.
- Stop and await explicit developer approval before proceeding.
- Do not interpret approval of one file as approval to implement an entire component.
- Do not automatically fix unrelated files.

### 3. Mandatory Development Lifecycle

Every Python source file must follow this sequence:

#### Phase 1 — Design

Explain:

- Why the file is necessary.
- Where it belongs in the architecture.
- Its classes and functions.
- The responsibility of each method.
- Its dependencies.
- Its expected inputs and outputs.
- Its relevant design patterns.
- Its associated specification requirements.

Await developer approval.

#### Phase 2 — Contract and Stub Creation

Create only the source file.

Include:

- Module-level docstring.
- Necessary imports.
- Class definitions.
- Constructors.
- Method signatures.
- Function signatures.
- Type annotations.
- Constants and enumerations where necessary.
- Comprehensive docstrings.
- Documented exceptions.
- Preconditions and postconditions.
- Relevant invariants.

Do not implement business logic.

Unimplemented concrete methods must raise NotImplementedError.

Abstract methods and protocol definitions should use the appropriate Python conventions.

Await developer review and approval.

#### Phase 3 — Test Creation

Create one corresponding test file.

Use pytest and Hypothesis where appropriate.

Tests must cover every applicable method and function, including constructors, public methods, private methods with independently meaningful behaviour, static methods, class methods and properties.

Test coverage must include:

- Expected behaviour.
- Valid inputs.
- Invalid inputs.
- Boundary conditions.
- Empty inputs.
- Exception handling.
- State transitions.
- Side effects.
- Dependency failures.
- Relevant security restrictions.
- Concurrency and cancellation where applicable.
- Domain invariants.

Use parameterised tests where appropriate.

Mock external services and dependencies, not the behaviour under test.

Do not implement production logic during this phase.

Await developer review and approval.

#### Phase 4 — RED

Run the newly created tests.

Verify that tests fail for the expected reasons because the specified behaviour has not yet been implemented.

Distinguish expected assertion failures and NotImplementedError from invalid tests, broken imports or configuration errors.

Explain the results.

Await developer approval.

#### Phase 5 — GREEN

Implement one method or logically indivisible behaviour at a time.

Write the minimum correct implementation necessary to satisfy the approved tests.

Do not introduce unrelated functionality.

Run the relevant tests.

Explain the implementation and test results.

Await developer approval before implementing the next method.

#### Phase 6 — REFACTOR

Once the tests pass:

- Improve readability.
- Eliminate unnecessary duplication.
- Simplify implementation.
- Review naming conventions.
- Review architectural boundaries.
- Preserve externally observable behaviour.

Run the relevant tests again.

Do not modify multiple files without explicit approval.

#### Phase 7 — Verification

A source file is complete only when:

- All relevant tests pass.
- Type checking passes.
- Linting passes.
- Documentation is complete.
- Applicable requirements are satisfied.
- Relevant security and correctness invariants hold.
- The developer has reviewed and approved the implementation.

### 4. Python Documentation Standard

Use Sphinx-compatible reStructuredText docstrings throughout the codebase.

Every module, class, method and function must have meaningful documentation, including private methods.

Documentation must explain the intended contract rather than merely repeat the method name.

Use the following fields and directives where applicable:

- :param name:
- :type name:
- :returns:
- :rtype:
- :raises ExceptionType:
- :ivar name:
- :vartype name:
- :yields:
- :yieldtype:
- .. note::
- .. warning::
- .. important::
- .. seealso::
- .. code-block:: python

Use additional project-specific fields where necessary:

- :precondition:
- :postcondition:
- :invariant:
- :side effects:
- :thread safety:
- :requirements:
- :complexity:

Document asynchronous behaviour, cancellation semantics, resource ownership and security implications where applicable.

Do not add irrelevant documentation fields merely to satisfy a template.

Docstrings must accurately describe the intended behaviour and must be updated when the approved contract changes.

### 5. Testing Standards

- Use pytest as the primary testing framework.
- Use Hypothesis for property-based testing.
- Use pytest-asyncio for asynchronous tests.
- Use pytest-cov for coverage measurement.
- Use dependency injection to support testability.
- Use temporary directories for filesystem tests.
- Avoid real API calls in unit tests.
- Avoid nondeterministic timing assumptions.
- Keep tests independent and reproducible.
- Include descriptive docstrings for test functions.
- Never weaken a valid test merely to make an implementation pass.

Target 100% method coverage and meaningful branch coverage for core domain logic.

Target at least 90% line and branch coverage for core application modules, while recognising that coverage alone does not establish correctness.

Every excluded or untested behaviour must have an explicit justification.

### 6. Developer Education

For each newly introduced file or implementation, explain:

- What the code accomplishes.
- Why the chosen approach is appropriate.
- How it interacts with other components.
- Relevant Python language features.
- Relevant software engineering principles.
- Relevant design patterns.
- Potential failure modes.
- How the associated tests verify correctness.

The developer must be able to understand, explain and maintain the code independently.

### 7. Prohibited Development Behaviour

- Implementing an entire component in one operation.
- Creating multiple project files without permission.
- Writing production logic before corresponding tests.
- Silently modifying existing architectural contracts.
- Introducing unapproved dependencies.
- Removing failing tests to obtain a passing result.
- Suppressing legitimate exceptions without justification.
- Marking incomplete functionality as complete.
- Proceeding beyond a developer approval checkpoint.
