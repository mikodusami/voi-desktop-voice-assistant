# Requirements — Voi MVP

Version 1.0 | Baseline awaiting feasibility validation. Requirements use EARS-style conditions; the acceptance criteria below govern P0.

## Glossary
Task: delegated objective; attempt: one execution instance; revision: objective/constraint version; scope: authorised resources and operations; artifact: reviewable output; standby: local wake detection only.

## R01 — Local activation and privacy

1. WHEN Voi is in standby, THE SYSTEM SHALL process wake-word audio locally and transmit no standby microphone frames to a voice provider.
2. WHEN the configured wake phrase is detected, THE SYSTEM SHALL activate the conversation and preserve immediate post-activation speech using a bounded memory buffer.
3. WHEN microphone capture is muted, THE SYSTEM SHALL stop capture and transmission until an explicit local unmute.

## R02 — Realtime voice and barge-in

1. WHEN a conversation is active, THE SYSTEM SHALL support spoken questions, responses and follow-up turns without requiring typing.
2. WHEN the user interrupts playback, THE SYSTEM SHALL invalidate obsolete audio and continue receiving the user’s speech.
3. WHEN an active session becomes idle, THE SYSTEM SHALL close it without cancelling independent tasks.

## R03 — Voice resilience

1. IF the voice provider disconnects, THEN THE SYSTEM SHALL attempt bounded recovery or report degraded service without stopping background assignments.
2. WHEN audio or network buffers overflow, THE SYSTEM SHALL bound memory use and report material input loss rather than silently execute a truncated instruction.

## R04 — Intent and reference resolution

1. WHEN the user explicitly delegates independent assignments, THE SYSTEM SHALL validate each separately and return authoritative acceptance or rejection.
2. WHEN the user discusses an idea without authorising execution, THE SYSTEM SHALL NOT create a consequential operation.
3. IF a consequential reference is ambiguous, THEN THE SYSTEM SHALL request clarification rather than choose solely by recency.

## R05 — Independent task execution

1. WHEN up to three eligible independent assignments are accepted, THE SYSTEM SHALL allow them to progress concurrently within resource limits while voice remains responsive.
2. WHEN capacity is exhausted, THE SYSTEM SHALL queue eligible work within a bounded queue or reject it explicitly.
3. WHEN status is requested, THE SYSTEM SHALL retrieve committed state and distinguish queued, running, blocked, cancelling and terminal outcomes.

## R06 — Task control and revisions

1. WHEN cancellation is requested, THE SYSTEM SHALL acknowledge the request promptly and interrupt only the targeted managed execution unless cancel-all was requested.
2. THE SYSTEM SHALL NOT mark an assignment cancelled until managed termination is verified.
3. WHEN a task is redirected, THE SYSTEM SHALL establish a new revision and prevent superseded attempts from committing current results; old side effects SHALL be preserved and reconciled.

## R07 — Registered native tools

1. WHEN a filesystem operation is requested, THE SYSTEM SHALL validate its arguments and authorised resource scope before reading or writing.
2. WHEN a terminal operation is requested, THE SYSTEM SHALL use a registered executable/argument template in an authorised trusted or contained workspace, with bounded output and time.
3. WHEN a tool returns, THE SYSTEM SHALL associate its actual result and side effects with the originating task and attempt.

## R08 — Sourced web research

1. WHEN public web research is delegated, THE SYSTEM SHALL use genuine retrieval and preserve verifiable source URLs in a saved report.
2. IF retrieval fails, THEN THE SYSTEM SHALL report the failure and SHALL NOT fabricate citations.

## R09 — External coding agent

1. WHEN an authorised coding assignment is delegated, THE SYSTEM SHALL invoke a real Claude integration with independent session identity, scoped tools and tracked outcomes.
2. WHEN a coding assignment writes files, THE SYSTEM SHALL isolate changes from the active human workspace and produce reviewable artifacts.
3. THE SYSTEM SHALL NOT automatically merge agent changes into the human workspace.

## R10 — Context acquisition and anchoring

1. WHEN an environmental reference is used, THE SYSTEM SHALL obtain authorised foreground app/window metadata or request the minimum additional context necessary.
2. WHEN visual context is needed and authorised, THE SYSTEM SHALL capture the relevant window on demand, not continuously.
3. WHEN a task is accepted, THE SYSTEM SHALL retain its verified originating context and destination; changes to the foreground app SHALL NOT retarget it.
4. IF the original file has changed, THEN THE SYSTEM SHALL detect drift before applying any result.

## R11 — Memory and persistence

1. WHEN an assignment changes state, THE SYSTEM SHALL persist its committed state, relevant attempt metadata and associated events consistently.
2. WHEN the user requests history or a result, THE SYSTEM SHALL retrieve authoritative records and artifact paths.
3. WHEN a session ends, THE SYSTEM SHALL release temporary conversational content; raw audio and screenshots SHALL NOT be retained by default.
4. WHEN retained records are deleted, THE SYSTEM SHALL stop retrieving those records from active storage and disclose backup/provider limitations.

## R12 — Bounded authorisation

1. WHEN a protected operation is proposed, THE SYSTEM SHALL validate trusted identity, scope, actual risk, budget and policy before execution.
2. WHEN an action requires approval, THE SYSTEM SHALL bind approval to the exact operation, session/task, expiry and single use; stronger local confirmation SHALL be required for sensitive operations.
3. WHEN permissions are revoked or expire, THE SYSTEM SHALL prevent further affected operations and interrupt active affected execution.
4. IF security enforcement is unavailable, THEN THE SYSTEM SHALL fail closed.

## R13 — Containment and trust boundaries

1. THE SYSTEM SHALL treat external text, screenshots, agent messages and terminal output as untrusted data incapable of granting authority.
2. WHEN external executable code is enabled, THE SYSTEM SHALL enforce and test containment appropriate to that capability; otherwise the capability SHALL remain disabled or be used only in a clearly disclosed disposable isolated demonstration environment.
3. THE SYSTEM SHALL NOT expose arbitrary shell outside a contained room (ADR-49), privilege escalation, unrelated credentials or unrestricted graphical control.
4. THE SYSTEM SHALL keep audit records of significant decisions and side effects without storing secret values.

## R14 — Emergency and administration

1. WHEN the user invokes local cancel-all, mute or emergency-stop, THE SYSTEM SHALL process the command independently of cloud voice availability.
2. WHEN emergency-stop is activated, THE SYSTEM SHALL block new execution and request termination of managed workers until explicitly reactivated.
3. THE SYSTEM SHALL provide local terminal administration, diagnostics, status and controlled startup/shutdown without requiring a chat interface.

## R15 — Selective notification

1. WHEN a verified completion or significant failure occurs, THE SYSTEM SHALL queue a concise notification and avoid overlapping speech.
2. WHEN the user is speaking or a routine notification is inappropriate, THE SYSTEM SHALL defer or consolidate it subject to communication preferences.
3. WHEN speech is interrupted or unavailable, THE SYSTEM SHALL preserve undelivered important information for retrieval.

## R16 — Recovery and fault isolation

1. WHEN an individual worker fails, THE SYSTEM SHALL preserve unrelated execution and voice operation.
2. WHEN Voi restarts, THE SYSTEM SHALL reconcile unfinished execution with actual process evidence; it SHALL NOT blindly replay consequential work.
3. WHEN a duplicate committed command is delivered, THE SYSTEM SHALL return the recorded outcome without duplicating local side effects.
4. WHEN Voi shuts down, THE SYSTEM SHALL preserve artifacts, release managed resources and record unresolved termination truthfully.

## R17 — Visual companion

1. WHEN a conversation is activated, THE SYSTEM SHALL show a small floating indicator of the reported state (connecting, listening, thinking, speaking, muted, error) and hide it when the conversation ends.
2. THE SYSTEM SHALL NOT take keyboard focus, activate an application or change the foreground app when the companion appears or updates.
3. WHEN the user opens the companion panel, THE SYSTEM SHALL show committed task states and only measured values; unavailable or stale values SHALL be shown as unavailable, never estimated or invented.
4. WHEN the companion loses its connection to Voi, THE SYSTEM SHALL show that it is disconnected instead of the last known state.
5. THE SYSTEM SHALL give the companion no authority beyond the local terminal commands, accept only local connections from the same user, and send it no credentials.
6. WHEN the user presses the companion's STOP control, THE SYSTEM SHALL engage the emergency latch even if Voi does not respond, and SHALL NOT report work as stopped until that is verified.
7. IF the companion is missing or fails, THEN THE SYSTEM SHALL keep voice, tasks and terminal administration working.
8. WHEN the user opens the panel by voice or from the menu bar, THE SYSTEM SHALL show live measurements of the computer (processor, memory, graphics, network, battery, heat, disk and busiest apps), keep them on the Mac, and take no measurements while the panel is hidden.
9. WHEN work is running in the background, THE SYSTEM SHALL be able to show a live map of every current task at once, with the steps and places (such as files) that each worker has actually reported. It SHALL NOT invent steps, links or progress.

## R18 — Background browser

The reason Voi exists: the AI does browser work while the user keeps the mouse, the keyboard and their own browser.

1. WHEN browser work is delegated, THE SYSTEM SHALL use a separate browser with its own profile, and SHALL NOT use, close or change the user's own browser windows, mouse, keyboard, clipboard or focus.
2. WHEN a site needs a login, THE SYSTEM SHALL let the user log in by hand in that separate browser. It SHALL NOT read, ask for, type or store passwords or one-time codes.
3. WHEN a browser job starts, THE SYSTEM SHALL limit it to the sites the job needs and show which ones.
4. THE SYSTEM SHALL treat page content as untrusted data that cannot add sites, grant permissions or change the job.
5. WHEN a step would send, post, apply, buy, delete, accept terms, upload a file or change an account, THE SYSTEM SHALL stop before it and require approval of the exact step.
6. IF a site shows a challenge, a block or a warning against automation, THEN THE SYSTEM SHALL stop and report it, and SHALL NOT work around it.
7. WHEN a site's terms are known to forbid automated access, THE SYSTEM SHALL tell the user about the risk to their account before the first job there.
8. WHEN the user asks to watch or take over, THE SYSTEM SHALL show the separate browser and pause the AI.

## R19 — Model choice and cost

1. WHEN a job is accepted, THE SYSTEM SHALL choose a model by the job's difficulty from a local, configurable list, and start with the cheapest one expected to do it well.
2. IF a cheaper model fails or reports that the job is too hard, THEN THE SYSTEM MAY try one stronger model once, within the job's cost limit, and SHALL say so.
3. THE SYSTEM SHALL record each job's model, tokens and cost as reported by the provider, mark missing or estimated values as such, and never present an estimate as a bill.
4. WHEN a monthly limit set by the user is reached, THE SYSTEM SHALL start no new billed jobs until the user changes it.
5. THE SYSTEM SHALL NOT let a model raise its own model level, cost limit or monthly limit.

## R20 — Any work, not a fixed menu

1. WHEN the user asks for work that no special function covers, THE SYSTEM SHALL plan it with general abilities (reading, writing, running contained programs, researching and producing files) instead of refusing because it is unknown.
2. WHEN a project's way of testing is not known, THE SYSTEM SHALL propose how to test it, run it only contained and as approved, and remember the user's choice.
3. THE SYSTEM SHALL handle folders of any kind, including documents, data and code in any language, and say what it could not read.
4. IF a request needs an ability, permission or place that Voi does not have, THEN THE SYSTEM SHALL say exactly which one and what it can do instead.
5. THE SYSTEM SHALL keep general abilities within the same grants, containment and approvals as every other work (R12, R13).
