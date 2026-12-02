**voi - stay in the flow**

## Product Definition

- Product: Voi
- Core Problem: Context Switching
- Category: voice-native desktop ai assistant
- inspiration: jarvis from ironman
- primary interface: natural speech
- secondary interview: terminal
- chat interace: none
- execution model: concurrent, asynchronus, task execution
- target audience: developers, reserachers, professsionals, power users
- product philosophy: the user should remain immersed in theri work
- succcess metric: reduction in interruptions and manual context switches

**Does this allow the user to accomplish more without leaving their current workflow** is the main question we seek to answer.

---

## 7 product principles

1. Ambient Intelligence: operate unobtrusively in the background
2. Zero Interface: No conventional application window of chat interface
3. Emotional Awareness: Understand the user's working context when permitted
4. Concurrent continuity: understands follow up instructions and references
5. Operational autonomy: independently determines how to executre authorized assignments
6. Selective communicatino: speaks when useful rather than constantly narrating

## MVP foundation

Flow: User working normally -> voice activation -> understand instruction -> delegate background tasks -> execute assignment -> deliver result -> brief spoken notification

Flow: Delegate background task -> continue listening -> accept additonal instructions -> understand instruction

### Essential MVP Requirements

ID Feature Behaviour
MVP-01 Wake word: Activate by saying Voi.

MVP-02 Speech recognition: Understand natural spoken instructions.

MVP-03 Natural voiceL Respond through speech.

MVP-04 Intent recognition: Distinguish questions from executable assignments.

MVP-05 Tool execution: Perform supported operations on the computer.

MVP-06 Concurrency: Execute multiple independent assignments simultaneously.

MVP-07 Non-blocking conversation Accept instructions while assignments are running.

MVP-08 Task awareness: Know which assignments are pending, running or completed.

MVP-09 Task control: Allow spoken cancellation, status requests and redirection.

MVP-10 Result delivery: Place results in an appropriate file or supported application.

MVP-11 Background operation: Avoid taking control of the user's active workspace.

MVP-12 Terminal interface: Provide optional debugging, configuration and monitoring.

MVP-13 Permission controls Require approval for destructive or consequential actions.

## Initial Capabilities

- Web research: "Find me three papers on distributed computing."
- File operations: "Organise these files by category."
- Document generation: "Put the research into a document."
- Coding agent integration:"Tell Claude Code to investigate the authentication bug."
- System Operations: "Open my current project."
- General Intelligence: "Explain the difference between these two approaches"

**The MVP is complete when you can delegate three independent assignments, continue working, modify one assignment by voice and receive the results without opening Voi or switching applications.**

## Feature Expansion - Ranked

### **S Tier — Defining features**

These are the capabilities most likely to make Voi feel genuinely futuristic.

| Rank | Feature              | Impressiveness | Difficulty  |
| ---- | -------------------- | -------------- | ----------- |
| 1    | Agent Command Centre | 10/10          | Medium      |
| 2    | Context Anchoring    | 10/10          | Medium–High |
| 3    | Live Collaboration   | 10/10          | High        |
| 4    | Ghost Mode           | 10/10          | Very High   |

**Agent Command Centre:** Control Claude Code, Kiro and other agents entirely through speech.

**Context Anchoring:** Assign work relating to a selected paragraph, file, application or codebase, with the results returned to the appropriate destination.

**Live Collaboration:** Work alongside Voi on a shared objective, exchanging information and coordinating responsibilities.

**Ghost Mode:** Allow Voi to operate supported applications in an independent workspace without interfering with your desktop.

### **A Tier — Intelligence and personality**

| Rank | Feature                      | Impressiveness | Difficulty  |
| ---- | ---------------------------- | -------------- | ----------- |
| 5    | Conversational interruption  | 9/10           | Medium      |
| 6    | Task chaining                | 9/10           | Medium      |
| 7    | On-demand screen awareness   | 9/10           | Medium      |
| 8    | Persistent contextual memory | 9/10           | Medium–High |
| 9    | Intent Anticipation          | 9/10           | High        |
| 10   | Workflow Learning            | 9/10           | Very High   |

### **B Tier — Practical sophistication**

| Rank | Feature                     | Impressiveness | Difficulty  |
| ---- | --------------------------- | -------------- | ----------- |
| 11   | Custom personality          | 8/10           | Low         |
| 12   | Contextual spoken briefings | 8/10           | Low         |
| 13   | Focus mode                  | 8/10           | Low         |
| 14   | Scheduled assignments       | 8/10           | Low–Medium  |
| 15   | Agent result verification   | 8/10           | Medium      |
| 16   | Automatic failure recovery  | 8/10           | Medium–High |
| 17   | Personal knowledge graph    | 8/10           | High        |

These rankings are provisional engineering assessments, not measured development estimates. In particular, cross-application integration and workspace isolation could prove considerably more difficult than generating their underlying code.

## Additional J.A.R.V.I.S.-inspired features\*\*

There are several less obvious capabilities that I would consider incorporating.

### **Ambient context**

You are reading code in your editor and say:

> Voi, why is this function inefficient?

Voi examines the relevant visible code or editor context, with permission. You do not copy anything, upload anything or explain what you are looking at.

The words _this_, _that_, _here_ and _there_ acquire practical meaning.

### **Thinking aloud**

You say:

> Voi, I'm thinking we should use WebSockets instead of polling. What do you think?

Voi examines the available project context and offers an architectural opinion.

You respond:

> Alright. Have Claude implement that.

Voi transforms the preceding discussion into an executable assignment.

The boundary between conversation, reasoning and execution disappears from the user's perspective.

### **AI council**

You say:

> Have three agents independently review this architecture. Tell me where they disagree.

Voi delegates independent reviews, compares their conclusions and verbally presents the points of contention.

You receive a consolidated assessment rather than three separate conversations.

### **Intelligent interruption management**

Rather than announcing every completed assignment, Voi understands the importance of different events.

| Event                          | Behaviour                        |
| ------------------------------ | -------------------------------- |
| Routine assignment completed   | Quietly record completion        |
| Important assignment completed | Brief spoken notification        |
| Non-critical agent error       | Attempt a safe recovery          |
| Critical failure               | Notify the user                  |
| Approval required              | Request permission               |
| Focus mode active              | Defer nonessential notifications |

An assistant designed to eliminate context switching must not become a source of interruptions itself.

### **Mission Mode**

This could eventually become one of Voi's signature features.

Instead of giving Voi individual assignments, you provide an overarching objective.

> Voi, our objective is to finish the hackathon submission by Thursday evening. Keep track of everything we need to accomplish.

Voi maintains the objective, tracks outstanding responsibilities, coordinates delegated agents and provides progress reports when requested.

It understands not merely what you are doing, but what you are trying to achieve.

## he central product statement\*\*

**Voi is a voice-native intelligence layer for the personal computer that enables humans and AI agents to work concurrently, eliminating unnecessary context switching through natural conversation, contextual awareness and autonomous task execution.**

**Tagline:** Stay in your flow.
