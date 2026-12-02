# Feasibility gates — run on target Mac
These are timeboxes for engineering experiments, not delivery estimates or measured results. Run independent probes in parallel only if hardware and credentials permit. Keep notes, SDK versions, exact commands, sanitized logs and observations; mark each PASS/FAIL/BLOCKED.

| Gate | Timebox | Evidence / exit |
|---|---:|---|
| F1 Voice | 30 min | Connect actual authorised Gemini Live model; audio in/out; interrupt response; follow-up; record latency |
| F2 Wake | 20 min | Compare on-device candidates (ADR-22) on the developer's own voice: misses, false triggers, latency, CPU; settle the wake phrase; test local detection and immediate command, no standby network audio |
| F3 Claude | 30 min | Real SDK/CLI invocation with separate runtime access; inspect stream, cancel, verify managed stop; no ambient tool access |
| F4 Concurrency | 30 min | Three independent jobs + ongoing conversation; fourth queues, one cancelled, others continue |
| F5 macOS context | 30 min | App/window metadata, allowed screenshot, no focus changes; denied permissions degrade |
| F6 Containment | 30 min | Test denied out-of-scope read/write, disallowed tools, descendant termination and credential isolation; disable unsafe capabilities |

F1/F2 failure: validate headset first, supported model/endpoint, alternate compatible wake engine if needed; explicit manual activation only as disclosed reduced scope. F3 failure: validate API key/account, CLI fallback within provider terms; mock for tests only. F5 failure: configured workspace and explicit context with disclosure. F6 failure: no unrestricted execution; isolated disposable environment only after verifying its isolation, else disable agent execution. F4 failure: simplify scheduler before adding capabilities.

Record provider versions, actual API billing access and limits. Development credits do not establish runtime API access. Confirm target macOS version, microphone/screen permissions and supported app identity. Do not spend the remaining hackathon time on unbounded debugging; make a documented scope decision when a gate fails.
