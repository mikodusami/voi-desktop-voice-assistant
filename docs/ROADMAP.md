# Roadmap
P0 is governed by requirements. Do not pursue enhancements before a tested vertical slice and P0 release gate; if a required feature cannot be enabled, disclose the reduced scope. Ranking reflects subjective demo impact first, then implementation ease within tier; dependencies and security gates override ranking.

| Tier | Enhancement | Relative effort / dependency |
|---|---|---|
| S | Situation reports / cross-agent synthesis | Low–medium; task results |
| S | AI Council (independent reviews and disagreements) | Medium; agent orchestration; three sessions only after capacity validation |
| S | Cross-agent knowledge transfer / decision context | Medium; structured memory |
| S | Session restoration | Medium; durable task records |
| S | VS Code selected-code delegation / context anchoring result placement | Medium; context adapters and conflict checks |
| S | Multi-provider agent command centre | Medium–high; adapter validation |
| S | Rollback | Medium–high; exact side effect records |
| S | Intelligent process monitoring / autonomous problem resolution | High; approved monitoring tools |
| S | Live collaboration / Mission Mode | High; workflow coordination |
| S | Project intelligence | High; verified retrieval |
| S | Self-generated tools | High; test/review/containment gate |
| S | Ghost Mode / independent execution environment | High; isolation |
| S | Opportunity detection | High; proactive policy |
| A | Intelligent disagreement, notification management, decision memory, cross-session recall | Low–medium |
| A | Task dependencies, selected-text awareness, verification | Medium |
| A | Dynamic scripts, anticipatory/adaptive execution, dynamic permissions | Medium–high; security |
| A | Speaker verification, intent anticipation, workflow learning | High |
| B | Custom personality, briefings, focus mode, safe retries, standing instructions, scheduling | Variable |
| B | Knowledge graph | High |

Some foundational versions (notifications, basic retry policy, context anchors) are already P0; the entries here denote expanded capabilities. First extension after a stable MVP: situation report, then selected-code delegation or AI Council based on demonstrated readiness. No feature automatically expands user authority.
