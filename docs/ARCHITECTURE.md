# High-level architecture
Local-first asynchronous modular monolith, Python 3.12/uv, external worker processes. Local-first describes control/state, not offline AI inference. No distributed infrastructure or chat UI.

```mermaid
flowchart TD
    A[Audio / Wake] <--> B[Realtime Voice Adapter]
    B <--> C[Conversation Controller]
    C --> D[Task Orchestrator]
    C --> E[Context Manager]
    CLI[Local CLI / IPC] --> D
    UI[Swift companion, planned T08] <--> CLI
    D --> G[Execution Gateway]
    G --> P[Permission Engine]
    P --> H[Registered Tools / Agents]
    H --> W[Process Supervisor / Containment]
    D <--> S[SQLite State Store]
    P <--> S
    D --> J[Committed Events]
    J --> N[Notification Manager]
    N --> A
```

Voice and task lifecycles are independent. A provider tool call acknowledges durable task acceptance immediately; execution progresses asynchronously. AI proposes; deterministic services validate, authorise and execute. Single speaker owner; no external agent speaks directly. State store records current state plus committed events, not full event sourcing. Per-task revisions and attempt IDs fence stale results. Commands are requests; events are observed facts. All protected actions, including direct agent tools, require an enforceable authorisation path.

## Technology selections (provisional)
| Domain | Selection |
|---|---|
| Runtime | Python 3.12, uv, asyncio, Pydantic, Typer |
| Voice | Google Gen AI SDK, configurable compatible Gemini Live model |
| Audio | sounddevice, NumPy, soxr; headset-first; optional AVAudioEngine helper |
| Wake word | On-device engine chosen by F2: Apple SpeechAnalyzer first, then sherpa-onnx or openWakeWord (ADR-22) |
| Coding | Claude Agent SDK worker; CLI fallback after validation |
| Research | Grounded model search or explicit search API, provider to be validated |
| Context | PyObjC AppKit, Accessibility, ScreenCaptureKit; optional Swift helper |
| Visual companion | Swift (SwiftUI/AppKit), private Unix IPC; planned for T08 and T15 (ADR-29) |
| Persistence | SQLite + aiosqlite; WAL; Keychain for secrets |
| Isolation | Dedicated worktrees/copies for edits; tested OS containment or isolated demo environment |
| Test | pytest, pytest-asyncio, Hypothesis, fake providers, macOS hardware integration |
| Deployment | Foreground development, detached user process after validation, LaunchAgent later |

## Data ownership
Orchestrator owns task lifecycle; process supervisor owns live process handles; security owns grants; context manager owns snapshots; audio manager owns capture/playback; notification manager owns delivery; SQLite stores committed records. Models never own operational truth. Privileged system operations are out of scope.

## Sources for implementation verification
- Kiro: https://kiro.dev/docs/specs/ and https://kiro.dev/docs/specs/correctness/
- Gemini: https://ai.google.dev/gemini-api/docs/live and https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/live-api
- Claude SDK: https://github.com/anthropics/claude-agent-sdk-python and https://code.claude.com/docs/en/agent-sdk/overview
- Apple: https://developer.apple.com/documentation/screencapturekit and https://developer.apple.com/documentation/avfaudio/avaudioengine
- Wake: https://developer.apple.com/documentation/speech/speechanalyzer and https://k2-fsa.github.io/sherpa/onnx/kws/index.html
Verify provider endpoint/model entitlement, SDK versions, licensing and exact APIs before pinning dependencies; these references do not prove access on the target Mac.
