# How Kiro was used

Kiro was used to design Voi before any code existed: the requirements, the system
design and the test design. The code was then written with Claude Code, following
those designs. Kiro's work is kept, unchanged, in [`.kiro/`](.kiro/).

## Requirements

[`.kiro/specs/voi-mvp/requirements.md`](.kiro/specs/voi-mvp/requirements.md) holds the
requirements R01 to R20, written in EARS form ("WHEN ..., THE SYSTEM SHALL ..."). It
covers local wake and privacy, three jobs at once, task states, permissions, the
emergency stop and the other parts of the product. These requirements decide what the
MVP is, and every later design and test points back to them.

## System design

[`.kiro/specs/voi-mvp/design.md`](.kiro/specs/voi-mvp/design.md) is the system design:

- the architecture: a local modular monolith with supervised outside workers, provider
  adapters, one owner of task state and one owner of speech;
- the main data flow, from the microphone through the voice provider, conversation,
  orchestrator, execution gateway and permission engine to the workers;
- error handling: fail closed on security, isolate each worker's failure, never replay
  an uncertain effect;
- the layout of `src/voi/` and `tests/`.

The source tree follows that layout today.

## Test design

The same design file defines how Voi is proved correct. Fourteen correctness properties
(P01 to P14) each name the requirement they protect and how they are verified, for
example:

- P01: the number of running jobs never exceeds capacity (Hypothesis task traces and a
  three-worker integration test);
- P05: grants and one-time approvals are always scoped and current;
- P06: tools and paths reject anything unauthorised (adversarial tests);
- P12: the emergency stop works without the cloud.

[`.kiro/specs/voi-mvp/tasks.md`](.kiro/specs/voi-mvp/tasks.md) turns the design into
ordered tasks with feasibility gates. Its Definition of Done asks for tests with every
task. The test folders (unit, property, integration, security, end to end, evaluation)
come from this plan. The properties are tested with Hypothesis and real macOS security
probes.

## Steering

[`.kiro/steering/`](.kiro/steering/) holds the rules Kiro applied to every session:

- product: voice first, no chat interface, never take the user's focus;
- structure: which module lives where;
- tech: Python 3.12, asyncio and SQLite, with no unnecessary servers;
- development: test-driven, one file per commit.

## After the design

Claude Code became the implementing agent (decision D-031 in
[`docs/DECISIONS-LOG.md`](docs/DECISIONS-LOG.md)). Kiro's steering and specs were
copied to `.claude/rules/` and `.claude/specs/voi-mvp/`. Those copies evolve with the
code, and `.kiro/` stays exactly as Kiro left it.

[`.kiro/hooks/README.md`](.kiro/hooks/README.md) describes hooks that were planned. No
Kiro hook was installed.
