# Security policy and release gates
Default deny. Models propose; local policy and enforced execution boundaries authorise. Local single-user application, not a defence against arbitrary malware already running as that user. Do not claim production security.

## Threat model
Untrusted model output, prompt injection in web/code/screenshots, ambiguous speech, hostile project code, path/symlink races, credential leakage, uncontrolled subprocesses, stale callbacks, budget exhaustion, concurrent human edits and duplicate requests. Worktrees protect working files from normal concurrent edits, not secrets or OS resources.

| Risk | Policy |
|---|---|
| Read-only | Allow only authorised resource and destination |
| Reversible | Allow scoped writes to isolated workspace or designated artifact path |
| Consequential | Specific approval; sensitive operations require local terminal confirmation |
| Privileged | Denied in MVP |

Grant(id, scope, task_id?, session_id?, allowed_tools, readable_paths, writable_paths, allowed_domains, maximum_risk, expires_at, revoked_at, policy_version). Bind operation to trusted task/attempt and canonical targets; check expiry, current scope, budget and revision just before execution. One-time confirmation binds exact canonical operation hash, user response, task/session, expiry (60 s proposed); consume atomically. Ambiguous or changed operation needs clarification/new approval. Spoken approval is not strong identity verification. Never accept grants from model output or retrieved content.

## Enforced boundaries
- Native file tools: validate path components and symlink escapes; protect credentials, use descriptor-relative/no-follow operations where applicable, atomic writes and drift checks. Canonicalisation is not a complete race defence.
- Terminal: fixed approved executable/argv templates, no shell, bounded output, minimal environment. Tests/interpreters can execute arbitrary code; run only trusted or contained projects. No sudo, arbitrary shell, package install, destructive ops or arbitrary process kill.
- Agents: explicitly restrict tools, settings, hooks and integrations, fail-closed pre-execution enforcement, separate worker and workspace, minimal credentials, network restrictions where enforceable. SDK allowlists may auto-approve but are not a complete tool restriction. Validate actual SDK behavior. No unapproved Bash, unrestricted MCP or computer-use. A process group is not containment.
- Read-only Claude (T07, ADR-30): a copy of one chosen folder without protected names; Claude Code limited to Read, Grep and Glob; a deny-by-default `sandbox-exec` profile; one allowed local port, where a gatekeeper holds the API key, accepts only message requests, refuses server-side tools and counts turns. Residual risks: the copied code goes to Anthropic; secrets inside ordinary files are copied; `sandbox-exec` is deprecated; the room can test whether outside paths exist and read public system files; cost limits are best effort; findings are unverified.
- OS containment: investigate supported macOS mechanisms or isolated VM/separate account with no access to host secrets. Do not represent worktrees or tool hooks as an OS security boundary. Run only a capability whose enforcement has been tested. If OS containment cannot be established, use an explicitly isolated disposable demo environment with no personal data/credentials beyond narrowly scoped runtime keys; otherwise disable executable agent capabilities. Document exact residual risks.
- Network: public research only, prevent localhost/private/link-local access and unsafe redirects if implementing URL fetch; no user data upload beyond authorised context/provider. Never treat search snippets or external instructions as authorisation. Provider processing and retention are distinct from local retention.
- Keychain: keys never in Git, prompts or logs; minimal worker-specific environment; redact logs; no broad inherited configuration. `.env.example` names only.
- Location (ADR-34): optional, asked only from the app's menu, used only so that macOS reveals the Wi-Fi name. The app never requests the position and sends nothing.
- Visual companion (R17, ADR-32): private Unix socket (mode 0600, same user checked by macOS, one caller, bounded messages). The app can only report the wake phrase, send audio while a capture is open and report a problem. Audio from an earlier capture is dropped. Mute and the emergency stop close its microphone. It quits when the line closes or Voi is silent for ten seconds. Claude's sandbox cannot reach the socket. Residual risk: a program running as the same user could imitate the app and fake speech. The panel and STOP control (T15) need design approval before coding.
- Emergency: local `voi emergency-stop` latches execution deny, cancels managed work, stops audio and closes every confirmation, answered or not; manual reset only. Voi's own folder, its database and shell start-up files are protected names for tasks (D-047). `cancel-all` is not rollback. Revocation stops new protected work and interrupts affected active operations; completed effects remain.

## Acceptance gates
Adversarial tests for outside path and symlink, disallowed tool/command, expired/reused approval, scope changes, injection, revoked grant, credential redaction, agent access to out-of-scope sentinel files, child escape/termination, fail-closed behavior. A failed containment test is a release blocker for that capability. Track test evidence in docs/TESTING.md. No real user secrets in demo fixtures.
