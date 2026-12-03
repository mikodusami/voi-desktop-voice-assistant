# Acceptance record

What is proved, how, and what is not. Written for T13 on 2026-12-03 and repeated after T15, T16, T17 and T19 on the same day, for
the code on `feat/t19-anything`. "Tested" means automated tests on this Mac (macOS 26.6.2, Apple silicon).
"Not run" means exactly that. T13 is repeated after T15, T16, T17 and T19, before T14.

## How to repeat it

| What | Command | Result on 2026-12-03 |
|---|---|---|
| Standard tests | `uv run pytest --cov=voi --cov-branch` | 1,545 passed, 90% coverage |
| Everything free, Mac tests included | `uv run pytest -m "not real_provider" --cov=voi --cov-branch` | 1,593 passed, 95% coverage |
| Free tests on a real Mac | `uv run pytest -m "macos and not real_provider"` | 48 passed |
| Types and style | `uv run mypy src tests`, `uv run ruff check .` | clean |
| Locked versions | `uv lock --check` | unchanged |
| Keys in the whole Git history | pattern search over every commit | none found |
| Fresh setup | `sh scripts/setup.sh` | syntax checked and its `uv sync --locked` step run; the whole script was not run on a fresh Mac |

The free Mac tests use the real Claude Code, the real macOS sandbox, the real Swift app and a
real Chrome with a throwaway profile, with a fake Anthropic, a fake Google, a local internet of
hostile pages and generated speech. Nothing billed was run for T13. The standard run leaves out
the browser's code, which needs a real Chrome; hence the lower figure there.

## Golden workflow

`tests/e2e/test_golden.py`, three takes in a row: one conversation starts three real jobs (the
real Claude Code reads a copy, research, the project's tests in the sandbox), the line drops
and comes back, the user interrupts and asks for the state, and the results are announced after
the conversation. The project is unchanged afterwards. A second test cancels one of two jobs
and presses the emergency stop. With the real Gemini, Google, Anthropic and a person: **not
run.**

## Failures on purpose

| Failure | Evidence |
|---|---|
| Voi is killed with `kill -9` during a job | `tests/e2e/test_crash.py`: the next start stops the orphan, says "interrupted" and runs nothing again |
| The voice line drops, or stays dead | `test_voice_session.py`, golden workflow |
| The database fails or hangs | `test_orchestrator.py`, `test_permission_engine.py`, `test_database.py` |
| A worker ignores the stop, lies about it or cannot be proved to have ended | `test_orchestrator.py`, `test_supervisor.py` |
| The Swift app vanishes, floods or sends nonsense | `test_companion.py` |
| A hostile project, hostile tests or a hostile agent | `test_sandbox.py`, `test_suite.py`, `test_claude_executor.py`, `test_editor.py`, `test_gatekeeper.py`, `test_workspace.py` |

## Requirements

| | Subject | State |
|---|---|---|
| R01 | Wake word and privacy | Tested with the real app and generated speech. Not run: a person saying "Hey Voi", false-alarm rate over a day |
| R02 | Conversation and interrupting | Tested; three real Gemini runs on 2026-12-02 and two conversations by the developer. Not run: interrupting with the Mac's own speakers and no headphones |
| R03 | Lost lines | Tested with fakes |
| R04 | Understanding requests | Code rules tested. Not run: the labelled set of spoken requests, which is billed |
| R05, R06 | Three jobs, cancel, redirect | Tested, also with real programs. Not run: three jobs at the real services while talking |
| R07 | Files and tests | Tested, with attacks |
| R08 | Research with sources | Tested with a fake Google. Not run: one real search |
| R09 | Claude reads and edits | Tested with the real Claude Code and a fake Anthropic. Not run: one real job and edit |
| R10 | What is on the screen | Tested with a pretend app. Not run: the real permissions (F5) |
| R11 | Memory, history, deletion | Tested, including a search of the database file for deleted text |
| R12, R13 | Permission and containment | Tested, with attacks. Known gaps are in `SECURITY.md` |
| R14 | Emergency and administration | Tested, also STOP in the app with a busy database. Not run: a human click on STOP |
| R15 | Announcements | Tested. News survives a restart |
| R16 | Recovery | Tested, including `kill -9` |
| R17 | The Swift app | All parts tested; every window photographed in light and dark. Not run: a person using it |
| R18 | Background browser | Tested with a real Chrome against hostile pages, and whole jobs with the real Claude Code. Not run: a real website, a real login, a billed job |
| R19 | Models and costs | Tested with fakes. Not run: comparison with a real bill |
| R20 | Any work | Tested: commands in the room with 23 escape attempts, documents, results, test commands. Not run: a billed job, the developer's own documents |

`tests/unit/test_traceability.py` fails if a requirement or property is named by no test.

## Measured here

Local part only, 100 jobs with a worker that does nothing:

- a job is accepted in 2.2 ms (median; worst 3.7 ms);
- a cancellation is acknowledged in 1.2 ms (worst 1.6 ms);
- a cooperative stop is verified in 2.6 ms (worst 3.9 ms).

Real answers depend on Gemini: about 1.2 s after the end of speech on 2026-12-02.

## Not run, and why

- **Billed, needs the developer's approval each time:** a real Claude job and edit, a real
  search, three real jobs at once, the labelled requests, the comparison of models.
- **Needs a person:** signing in to a site in Voi's browser, a click on STOP and on a browser step, "Hey Voi", a click and a spoken "apply it", window permissions, locking
  the screen, other headphones, sleep and wake, the first microphone question, `voi start` in
  the background.
- **Needs time:** 20 quiet wake trials, 30 minutes of other talk, a 60-minute run.
