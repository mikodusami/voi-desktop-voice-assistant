# **Voi — Requirements Consolidation & MVP Scope Freeze**

**Phase 3 of the engineering process**

All eight functional domains have now been defined. We must consolidate them into a single engineering specification, eliminate overlapping requirements and establish a realistic implementation scope.

From this point forward, every feature must justify its inclusion against our governing objective: **eliminating context switching between human work and AI work.**

## **1. Product Requirements Document (PRD)**

| Attribute                | Specification                                                                                   |
| ------------------------ | ----------------------------------------------------------------------------------------------- |
| Product                  | Voi                                                                                             |
| Category                 | Voice-native desktop intelligence                                                               |
| Problem                  | Context switching between human work, AI applications and computer operations                   |
| Solution                 | An ambient AI assistant that executes assignments concurrently while the user continues working |
| Inspiration              | J.A.R.V.I.S.                                                                                    |
| Primary users            | Developers, researchers and knowledge workers                                                   |
| Primary interface        | Voice                                                                                           |
| Secondary interface      | Terminal                                                                                        |
| Graphical chat interface | None                                                                                            |
| Differentiation          | Non-disruptive, context-aware human–AI collaboration                                            |
| Product philosophy       | Delegate objectives, not individual operations                                                  |
| Tagline                  | Stay in your flow.                                                                              |

### **User journey**

\#chatgpt-mermaid-\_r_18b\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_18b\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_18b\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_18b\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_18b\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_18b\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_18b\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_18b\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_18b\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_18b\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_18b\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_18b\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_18b\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_18b\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_18b\_ p{margin:0;}#chatgpt-mermaid-\_r_18b\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_18b\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_18b\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_18b\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_18b\_ .label text,#chatgpt-mermaid-\_r_18b\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_18b\_ .node rect,#chatgpt-mermaid-\_r_18b\_ .node circle,#chatgpt-mermaid-\_r_18b\_ .node ellipse,#chatgpt-mermaid-\_r_18b\_ .node polygon,#chatgpt-mermaid-\_r_18b\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_18b\_ .rough-node .label text,#chatgpt-mermaid-\_r_18b\_ .node .label text,#chatgpt-mermaid-\_r_18b\_ .image-shape .label,#chatgpt-mermaid-\_r_18b\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_18b\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_18b\_ .rough-node .label,#chatgpt-mermaid-\_r_18b\_ .node .label,#chatgpt-mermaid-\_r_18b\_ .image-shape .label,#chatgpt-mermaid-\_r_18b\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_18b\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_18b\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_18b\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_18b\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_18b\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_18b\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_18b\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_18b\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_18b\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_18b\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_18b\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_18b\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_18b\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_18b\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_18b\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_18b\_ .icon-shape,#chatgpt-mermaid-\_r_18b\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_18b\_ .icon-shape p,#chatgpt-mermaid-\_r_18b\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_18b\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_18b\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_18b\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_18b\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_18b\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_18b\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_18b\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_18b\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_18b\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_18b\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_18b\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_18b\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_18b\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_18b\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_18b\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_18b\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_18b\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_18b\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_18b\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_18b\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_18b\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_18b\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_18b\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_18b\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_18b\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_18b\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_18b\_ .node rect,#chatgpt-mermaid-\_r_18b\_ .node circle,#chatgpt-mermaid-\_r_18b\_ .node ellipse,#chatgpt-mermaid-\_r_18b\_ .node polygon,#chatgpt-mermaid-\_r_18b\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_18b\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_18b\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_18b\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_18b\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_18b\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}User workingSpeak to VoiUnderstand intentionDelegate assignmentExecute independentlyUser continues workingDeliver resultsBrief spoken notification

The user should never have to enter a separate application to manage this process.

## **2. Consolidated Software Requirements Specification (SRS)**

Rather than treating our numerous individual requirements as independent implementation tasks, we consolidate them into eight core capability groups.

| ID  | Domain        | Mandatory MVP capability                                                                          |
| --- | ------------- | ------------------------------------------------------------------------------------------------- |
| D01 | Audio         | Wake word, speech recognition, natural speech synthesis and conversational sessions               |
| D02 | Conversation  | Intent recognition, follow-up instructions, clarification and concise responses                   |
| D03 | Context       | Active application awareness, on-demand screen interpretation and assignment context preservation |
| D04 | Orchestration | Concurrent execution, task tracking, cancellation, redirection and fault isolation                |
| D05 | Execution     | Filesystem, terminal, web research, document generation and coding agent integration              |
| D06 | Memory        | Conversational memory, persistent task records and authoritative execution state                  |
| D07 | Autonomy      | Independent tool selection, bounded execution and selective notifications                         |
| D08 | Security      | Scoped permissions, confirmation controls, audit logs, emergency termination and privacy          |

These domains define responsibilities. They do not imply eight independent services.

## **3. MVP Scope Freeze**

The MVP should be a complete, usable product rather than a collection of partially functional features.

### **P0 — Mandatory requirements**

Everything in this table must work before we introduce expansion features.

| ID    | Capability                | Definition of done                                                 |
| ----- | ------------------------- | ------------------------------------------------------------------ |
| P0-01 | Wake word                 | Activate Voi without opening an application                        |
| P0-02 | Voice input               | Understand natural spoken instructions                             |
| P0-03 | Voice output              | Respond naturally and concisely                                    |
| P0-04 | Conversational continuity | Understand follow-up instructions                                  |
| P0-05 | Voice interruption        | Stop speaking when interrupted                                     |
| P0-06 | Intent recognition        | Distinguish discussion from actionable instructions                |
| P0-07 | Tool execution            | Perform authorised computer operations                             |
| P0-08 | Concurrent execution      | Run at least three independent assignments                         |
| P0-09 | Background operation      | Continue accepting instructions during execution                   |
| P0-10 | Task management           | Query, cancel and redirect assignments                             |
| P0-11 | Coding agent integration  | Invoke and manage Claude Code                                      |
| P0-12 | Web research              | Retrieve genuine information with sources                          |
| P0-13 | File operations           | Read, create and modify authorised files                           |
| P0-14 | Environmental awareness   | Identify active application and interpret screen content on demand |
| P0-15 | Context preservation      | Retain the originating context of assignments                      |
| P0-16 | Task persistence          | Retrieve previous assignment records                               |
| P0-17 | Permissions               | Restrict operations to authorised scope                            |
| P0-18 | Emergency controls        | Stop assignments and mute the microphone                           |
| P0-19 | Fault isolation           | Continue operating when an assignment fails                        |
| P0-20 | Result delivery           | Deliver tangible results and report their actual status            |

This is still an ambitious MVP. We will validate its feasibility before committing to the complete implementation.

## **4. Non-functional requirements**

These are preliminary engineering targets against which we will evaluate Voi.

| Metric                                            | Target                       |
| ------------------------------------------------- | ---------------------------- |
| Wake-word recognition latency                     | Under 500 ms                 |
| Ordinary command acknowledgement                  | Under 1.5 seconds            |
| Simple conversational response onset              | Under 2 seconds              |
| Concurrent background assignments                 | At least 3                   |
| Mandatory application switches                    | 0 during supported workflows |
| Unauthorised foreground interference              | 0                            |
| Independent tasks affected by an isolated failure | 0                            |
| Task cancellation acknowledgement                 | Under 1 second               |
| Unauthorised operations permitted                 | 0 in defined security tests  |
| Raw audio retention                               | None by default              |
| Continuous screenshot collection                  | Disabled by default          |

The latency figures are targets, not guarantees. We will benchmark actual performance once we select the speech and reasoning models.

## **5. Master Feature Backlog**

As agreed, features are ranked first by impressiveness and then by estimated implementation difficulty within each tier.

### **S Tier — Exceptional capabilities**

| Rank | Feature                                                    | Impact | Difficulty  |
| ---- | ---------------------------------------------------------- | ------ | ----------- |
| 1    | AI Council — independent agents reviewing the same problem | 10/10  | Medium      |
| 2    | Multi-provider Agent Command Centre                        | 10/10  | Medium      |
| 3    | Intelligent process monitoring                             | 10/10  | Medium      |
| 4    | Context Anchoring with automatic result placement          | 10/10  | Medium–High |
| 5    | Voice-controlled rollback                                  | 10/10  | Medium–High |
| 6    | Working-session restoration                                | 10/10  | Medium–High |
| 7    | Autonomous problem resolution                              | 10/10  | Medium–High |
| 8    | Live human–AI collaboration                                | 10/10  | High        |
| 9    | Mission Mode                                               | 10/10  | High        |
| 10   | Self-generated reusable tools                              | 10/10  | High        |
| 11   | Project intelligence                                       | 10/10  | High        |
| 12   | Ghost Mode — independent computer workspace                | 10/10  | Very High   |
| 13   | Opportunity detection                                      | 10/10  | Very High   |

### **A Tier — Advanced intelligence**

| Rank | Feature                               | Impact | Difficulty  |
| ---- | ------------------------------------- | ------ | ----------- |
| 14   | Intelligent disagreement              | 9/10   | Low         |
| 15   | Intelligent notification management   | 9/10   | Low–Medium  |
| 16   | Decision memory                       | 9/10   | Low–Medium  |
| 17   | Conversational recall across sessions | 9/10   | Medium      |
| 18   | Task dependencies and chaining        | 9/10   | Medium      |
| 19   | Selected-text awareness               | 9/10   | Medium      |
| 20   | Automatic result verification         | 9/10   | Medium      |
| 21   | Dynamic script generation             | 9/10   | Medium      |
| 22   | Anticipatory execution                | 9/10   | Medium      |
| 23   | Dynamic permission management         | 9/10   | Medium      |
| 24   | Adaptive execution strategies         | 9/10   | Medium–High |
| 25   | Speaker verification                  | 9/10   | Medium–High |
| 26   | Intent anticipation                   | 9/10   | High        |
| 27   | Workflow learning                     | 9/10   | Very High   |

### **B Tier — Product maturity**

| Rank | Feature                     | Impact | Difficulty |
| ---- | --------------------------- | ------ | ---------- |
| 28   | Custom personality          | 8/10   | Low        |
| 29   | Contextual spoken briefings | 8/10   | Low        |
| 30   | Focus mode                  | 8/10   | Low        |
| 31   | Automatic retries           | 8/10   | Low        |
| 32   | Standing instructions       | 8/10   | Low–Medium |
| 33   | Scheduled assignments       | 8/10   | Low–Medium |
| 34   | Personal knowledge graph    | 8/10   | High       |

These rankings concern demonstration impact. Implementation order may differ where technical dependencies require it.

## **6. Development milestones**

We will implement vertical slices: each milestone must produce a functional system rather than disconnected components.

| Milestone | Deliverable              | Demonstration                                        |
| --------- | ------------------------ | ---------------------------------------------------- |
| M0        | Technical feasibility    | Validate speech, models and external agents          |
| M1        | Voice foundation         | Speak naturally with Voi                             |
| M2        | Voice-to-action          | Execute computer operations through speech           |
| M3        | Concurrent execution     | Delegate multiple assignments simultaneously         |
| M4        | Task management          | Modify, cancel and inspect running assignments       |
| M5        | Context awareness        | Refer to the active working environment              |
| M6        | Agent integration        | Manage Claude Code through speech                    |
| M7        | Reliability and security | Handle failures and enforce permissions              |
| **M8**    | **Complete MVP**         | **Demonstrate uninterrupted human–AI collaboration** |
| M9        | S-tier expansion         | Introduce exceptional capabilities                   |
| M10       | A-tier expansion         | Introduce advanced intelligence                      |
| M11       | Product polish           | Refine performance, personality and reliability      |

## **7. The golden demonstration**

In professional software engineering, I would establish a **golden path**: an end-to-end scenario that demonstrates the essential value of the product.

For Voi, this is our proposed golden path.

You are programming in VS Code.

**You:** Voi, have Claude investigate this authentication function. Research alternative authentication libraries and save the comparison in my project folder.

**Voi:** Both assignments are underway.

You continue programming.

**You:** Also, run the existing unit tests.

**Voi:** Running them now.

You continue working without switching applications.

**Voi:** The tests have passed. Claude has identified a potential token validation issue.

**You:** Have Claude fix it, but don't change the public API.

**Voi:** Understood.

Several moments later:

**Voi:** The authentication changes are ready for review. I've also saved the research comparison in your project folder.

Throughout the entire demonstration:

- You never open Voi.
- You never type an AI prompt.
- You never manually manage an agent.
- You never wait for one assignment before delegating another.
- Voi never takes over your keyboard or mouse.

**If this works reliably, we have achieved the central objective of the MVP.**

## **8. Explicitly out of scope**

To preserve development time, the following will not be mandatory for the hackathon submission:

| Exclusion                             | Reason                                       |
| ------------------------------------- | -------------------------------------------- |
| Chat interface                        | Contradicts the product philosophy           |
| Conventional desktop dashboard        | Unnecessary for voice-native interaction     |
| Mobile application                    | Unrelated to initial objective               |
| Multi-user support                    | Additional complexity                        |
| Cross-platform compatibility          | One operating system is sufficient initially |
| Custom model training                 | Unnecessary for the MVP                      |
| Unrestricted computer control         | Security and reliability concerns            |
| Continuous environmental surveillance | Privacy and resource concerns                |
| Universal application integration     | Excessive scope                              |
| Cloud synchronisation                 | Not essential to core functionality          |

## **9. Engineering progress**

| Phase                         | Status   |
| ----------------------------- | -------- |
| 1. Product Vision             | Complete |
| 2. Requirements Engineering   | Complete |
| 3. Requirements Consolidation | Complete |
| 4. Technical Feasibility      | **Next** |
| 5. Technology Stack Selection | Pending  |
| 6. High-Level System Design   | Pending  |
| 7. Low-Level System Design    | Pending  |
| 8. Implementation Planning    | Pending  |
| 9. Implementation             | Pending  |
| 10. Evaluation                | Pending  |

# **Next phase — Technical Feasibility**

Before designing the architecture, we need to investigate the most consequential technical decisions.

| Investigation          | Central question                                                            |
| ---------------------- | --------------------------------------------------------------------------- |
| Speech architecture    | Native speech-to-speech or separate transcription, reasoning and synthesis? |
| Model selection        | Which model offers the best balance of latency, intelligence and cost?      |
| Wake-word engine       | How do we maintain efficient background availability?                       |
| Concurrency            | How do we separate conversation from long-running execution?                |
| Agent interoperability | How do we programmatically control Claude Code and other agents?            |
| Desktop integration    | How do we acquire computer context without disrupting the user?             |
| Security               | How do we enforce actual execution boundaries?                              |
| Runtime economics      | How much will Voi cost to operate independently of development credits?     |

This is where we begin making substantive technical decisions.

**One essential detail before proceeding: which operating system are we targeting for the hackathon — macOS, Windows or Linux?**

That decision materially affects screen capture, application awareness, audio processing, background services, permissions and process management.

### **Vocabulary of Note**

| Term             | Meaning                                                              |
| ---------------- | -------------------------------------------------------------------- |
| Vertical slice   | A complete, working capability spanning multiple system components   |
| Golden path      | The intended end-to-end experience under normal operating conditions |
| Interoperability | The ability of independent systems to work together                  |
| Feasibility      | The practical possibility of successfully implementing something     |
