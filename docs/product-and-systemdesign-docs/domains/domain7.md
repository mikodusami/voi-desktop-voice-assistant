# **Voi — Requirements Engineering**

**Domain 7 of 8: Autonomy and Proactive Intelligence**

Domain 6 — Memory and State Management — is accepted for our working specification.

Autonomy determines the extent to which Voi can exercise independent judgement, perform work without supervision and anticipate the user's needs.

## **7.1. Objective**

Voi must minimise the amount of supervision required from the user by independently determining how to accomplish authorised objectives, resolving routine problems and communicating only when human involvement is necessary.

The governing principle is **maximum operational independence with minimum unnecessary interruption.**

The user should manage objectives, not individual operations.

## **7.2. Levels of autonomy**

We should distinguish between different degrees of autonomy rather than treat it as a binary capability.

| Level | Classification   | Behaviour                                                        | Priority    |
| ----- | ---------------- | ---------------------------------------------------------------- | ----------- |
| L0    | Conversational   | Answers questions without taking action                          | MVP         |
| L1    | Reactive         | Executes explicit instructions                                   | MVP         |
| L2    | Delegated        | Independently determines how to accomplish an assigned objective | MVP         |
| L3    | Adaptive         | Revises execution strategies when obstacles arise                | High        |
| L4    | Proactive        | Identifies opportunities and proposes useful actions             | Enhancement |
| L5    | Objective-driven | Pursues overarching objectives with limited supervision          | Future      |
| L6    | Self-expanding   | Develops new capabilities to accomplish objectives               | Future      |

For the hackathon, Voi should reliably operate at **L2**, with selected L3 capabilities introduced as enhancements.

## **7.3. Functional requirements**

| ID     | Requirement                                         | Priority    |
| ------ | --------------------------------------------------- | ----------- |
| AUT-01 | Independently select appropriate tools and agents   | MVP         |
| AUT-02 | Determine how to execute an authorised assignment   | MVP         |
| AUT-03 | Make reasonable, low-risk assumptions               | MVP         |
| AUT-04 | Recognise when human clarification is necessary     | MVP         |
| AUT-05 | Continue execution without unnecessary supervision  | MVP         |
| AUT-06 | Notify the user of significant developments         | MVP         |
| AUT-07 | Respect established objectives and constraints      | MVP         |
| AUT-08 | Terminate execution when instructed                 | MVP         |
| AUT-09 | Recover from routine execution failures             | High        |
| AUT-10 | Revise execution strategies when necessary          | High        |
| AUT-11 | Verify completed work before reporting success      | High        |
| AUT-12 | Independently decompose complex objectives          | High        |
| AUT-13 | Identify potential improvements to the user's work  | Enhancement |
| AUT-14 | Anticipate subsequent assignments                   | Enhancement |
| AUT-15 | Monitor authorised objectives over extended periods | Enhancement |
| AUT-16 | Learn recurring user workflows                      | Enhancement |
| AUT-17 | Initiate preauthorised recurring actions            | Enhancement |
| AUT-18 | Develop and register new capabilities               | Future      |

## **7.4. Autonomous execution loop**

Voi should not merely execute a command and report the immediate output. For suitable assignments, it should pursue the intended outcome.

\#chatgpt-mermaid-\_r_15e\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_15e\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_15e\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_15e\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_15e\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_15e\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_15e\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_15e\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_15e\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_15e\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_15e\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_15e\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_15e\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_15e\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_15e\_ p{margin:0;}#chatgpt-mermaid-\_r_15e\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_15e\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_15e\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_15e\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_15e\_ .label text,#chatgpt-mermaid-\_r_15e\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_15e\_ .node rect,#chatgpt-mermaid-\_r_15e\_ .node circle,#chatgpt-mermaid-\_r_15e\_ .node ellipse,#chatgpt-mermaid-\_r_15e\_ .node polygon,#chatgpt-mermaid-\_r_15e\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_15e\_ .rough-node .label text,#chatgpt-mermaid-\_r_15e\_ .node .label text,#chatgpt-mermaid-\_r_15e\_ .image-shape .label,#chatgpt-mermaid-\_r_15e\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_15e\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_15e\_ .rough-node .label,#chatgpt-mermaid-\_r_15e\_ .node .label,#chatgpt-mermaid-\_r_15e\_ .image-shape .label,#chatgpt-mermaid-\_r_15e\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_15e\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_15e\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_15e\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_15e\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_15e\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_15e\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_15e\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_15e\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_15e\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_15e\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_15e\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_15e\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_15e\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_15e\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_15e\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_15e\_ .icon-shape,#chatgpt-mermaid-\_r_15e\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_15e\_ .icon-shape p,#chatgpt-mermaid-\_r_15e\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_15e\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_15e\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_15e\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_15e\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_15e\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_15e\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_15e\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_15e\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_15e\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_15e\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_15e\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_15e\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_15e\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_15e\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_15e\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_15e\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_15e\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_15e\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_15e\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_15e\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_15e\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_15e\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_15e\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_15e\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_15e\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_15e\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_15e\_ .node rect,#chatgpt-mermaid-\_r_15e\_ .node circle,#chatgpt-mermaid-\_r_15e\_ .node ellipse,#chatgpt-mermaid-\_r_15e\_ .node polygon,#chatgpt-mermaid-\_r_15e\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_15e\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_15e\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_15e\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_15e\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_15e\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Receive objectiveDetermine execution planValidate permissionsExecuteEvaluate resultObjective achieved?Deliver resultSafe recovery available?Revise strategyRequest assistance or reportfailureYesNoYesNo

Consider the following instruction:

**You:** Voi, get the development server running.

A basic assistant executes the startup command and returns an error.

Voi should, within its permissions:

1. Determine the appropriate startup command.
2. Execute it.
3. Examine any errors.
4. Attempt authorised corrective actions.
5. Verify that the server is running.
6. Inform the user of the outcome.

The user continues working throughout this process.

## **7.5. Decision-making authority**

Voi must distinguish between decisions it can make independently and decisions that require human involvement.

| Decision                                     | Default behaviour                           |
| -------------------------------------------- | ------------------------------------------- |
| Select a research methodology                | Decide independently                        |
| Select an appropriate AI agent               | Decide independently                        |
| Choose a filename for a new report           | Decide independently                        |
| Retry a failed network request               | Decide independently within limits          |
| Change a research strategy                   | Decide independently                        |
| Make minor implementation decisions          | Decide within delegated scope               |
| Change the project's architecture            | Consult the user if outside delegated scope |
| Install unapproved software                  | Request permission                          |
| Overwrite important user files               | Request permission                          |
| Expand the original assignment significantly | Request permission                          |
| Exceed an established spending limit         | Stop and request permission                 |

Voi should possess operational discretion, not unrestricted authority.

## **7.6. Proactive communication**

A conventional assistant speaks when spoken to. An intelligent colleague also speaks when there is something worth communicating.

However, since Voi exists to reduce context switching, proactive communication must be carefully governed.

| Event                              | Behaviour                        |
| ---------------------------------- | -------------------------------- |
| Routine progress                   | Remain silent                    |
| Minor recoverable error            | Attempt recovery silently        |
| Important assignment completed     | Brief spoken notification        |
| Significant discovery              | Inform the user                  |
| Conflicting agent conclusions      | Present the disagreement         |
| Critical execution failure         | Notify the user                  |
| Human approval required            | Request permission               |
| Potential productivity improvement | Suggest at an appropriate moment |
| User concentrating or speaking     | Defer nonessential interruptions |

**Voi should have an interruption policy, not merely a notification system.**

## **7.7. J.A.R.V.I.S.-inspired capabilities**

These are additional directions through which Voi could develop a more sophisticated form of intelligence.

### **A. Anticipatory execution**

You say:

> Voi, have Claude implement the authentication system.

Voi recognises that the implementation will likely require testing and documentation.

It can suggest:

> Shall I run the integration tests and update the documentation once Claude finishes?

Eventually, the user could establish standing authorisation for such follow-up operations.

### **B. Intelligent monitoring**

You are programming while Voi monitors an authorised background process.

**Voi:** The development server has stopped. The database connection appears to have failed.

**You:** See if you can resolve it.

Voi investigates independently while you continue working.

Potential applications include monitoring builds, tests, deployments, downloads, data-processing jobs and external AI agents.

### **C. Autonomous problem resolution**

You delegate an objective rather than a procedure.

> Voi, figure out why this application is consuming so much memory.

Voi gathers system information, examines available logs, delegates a code investigation and consolidates its findings.

You do not have to determine the diagnostic procedure yourself.

### **D. Intelligent disagreement**

Voi should not blindly agree with the user.

**You:** Have Claude rewrite the entire backend in Rust.

**Voi:** That may be disproportionate to the performance issue. I recommend profiling the existing backend first.

**You:** Fair enough. Do that.

The assistant exercises judgement while respecting the user's final decision and applicable permissions.

### **E. Opportunity detection**

With authorised access to your working context, Voi notices opportunities to reduce repetitive work.

> You've manually run the same three commands several times. Would you like me to combine them into a reusable workflow?

This is especially valuable because Voi would gradually help eliminate sources of context switching rather than merely respond to them.

### **F. Mission Mode**

The most ambitious manifestation of Voi's autonomy.

**You:** Voi, our objective is to complete the hackathon submission.

Voi maintains awareness of the objective, outstanding work, deadlines, dependencies and delegated assignments.

It becomes responsible for coordinating authorised parts of the mission.

| Responsibility      | Example                                 |
| ------------------- | --------------------------------------- |
| Objective tracking  | Complete the MVP                        |
| Task decomposition  | Voice, execution and orchestration      |
| Agent delegation    | Assign implementation work              |
| Progress monitoring | Identify outstanding requirements       |
| Risk detection      | Identify potentially delayed components |
| Quality assurance   | Verify acceptance criteria              |
| Reporting           | Provide concise progress briefings      |

The user retains strategic control while Voi assumes much of the operational coordination.

## **7.8. Feature ranking**

As previously established, features are grouped by impressiveness and then ordered by estimated implementation difficulty within each tier.

| Tier | Feature                           | Impressiveness | Difficulty  |
| ---- | --------------------------------- | -------------- | ----------- |
| S    | Intelligent monitoring            | 10/10          | Medium      |
| S    | Autonomous problem resolution     | 10/10          | Medium–High |
| S    | Mission Mode                      | 10/10          | High        |
| S    | Opportunity detection             | 10/10          | Very High   |
| A    | Intelligent disagreement          | 9/10           | Low         |
| A    | Selective proactive communication | 9/10           | Low–Medium  |
| A    | Anticipatory execution            | 9/10           | Medium      |
| A    | Automatic result verification     | 9/10           | Medium      |
| A    | Adaptive execution strategies     | 9/10           | Medium–High |
| B    | Automatic retries                 | 8/10           | Low         |
| B    | Standing instructions             | 8/10           | Low–Medium  |
| B    | Scheduled monitoring              | 8/10           | Medium      |

These are preliminary estimates for AI-assisted development, not validated implementation times.

I would particularly prioritise intelligent disagreement and selective proactive communication. Both can materially improve the J.A.R.V.I.S. experience without requiring extensive infrastructure.

## **7.9. Autonomy boundaries**

Every autonomous assignment must operate within defined boundaries.

| Boundary               | Purpose                                  |
| ---------------------- | ---------------------------------------- |
| Objective              | Prevent unrelated work                   |
| Permissions            | Restrict authorised actions              |
| Time budget            | Prevent indefinite execution             |
| Token budget           | Control model consumption                |
| Financial budget       | Prevent unexpected expenses              |
| Retry limit            | Prevent infinite execution loops         |
| Workspace boundary     | Restrict accessible files                |
| Delegation limit       | Prevent uncontrolled agent proliferation |
| Interruption policy    | Protect the user's concentration         |
| Termination conditions | Establish when execution must stop       |

The reasoning model should not have the authority to override these boundaries.

## **7.10. Edge cases**

| Scenario                              | Expected behaviour                                          |
| ------------------------------------- | ----------------------------------------------------------- |
| Assignment cannot be completed        | Explain the obstacle and report partial results             |
| Repeated execution failures           | Stop after the established retry limit                      |
| User changes their objective          | Reassess affected assignments                               |
| Voi discovers an unrelated problem    | Report it if significant; do not automatically expand scope |
| Agent proposes an unauthorised action | Block the action                                            |
| User is unavailable                   | Continue only within existing authorisation                 |
| Multiple recovery strategies fail     | Stop and request assistance                                 |
| Budget is exhausted                   | Stop further expenditure and notify the user                |
| Model claims success without evidence | Verify the actual execution result                          |
| User revokes authorisation            | Stop the affected operations                                |

## **7.11. Acceptance criteria**

| Test                                                 | Expected result                                           |
| ---------------------------------------------------- | --------------------------------------------------------- |
| Delegate an objective without implementation details | Voi independently selects an appropriate execution method |
| Encounter a recoverable error                        | Voi attempts an authorised recovery                       |
| Encounter an ambiguous consequential decision        | Voi requests clarification                                |
| Exceed an execution limit                            | Voi stops safely                                          |
| Complete an assignment                               | Voi reports its verified outcome                          |
| User interrupts an autonomous assignment             | Voi applies the revised instruction or stops execution    |
| Several assignments complete simultaneously          | Voi consolidates notifications                            |
| Discover an unrelated opportunity                    | Voi does not exceed its authorised scope                  |
| User enables focus mode                              | Nonessential proactive communication is suppressed        |

## **7.12. Alternative Angles — Autonomy strategy**

| Approach               | Advantages                                      | Disadvantages                                   | Best Suited When          |
| ---------------------- | ----------------------------------------------- | ----------------------------------------------- | ------------------------- |
| Reactive assistant     | Predictable and straightforward                 | Requires excessive supervision                  | Basic voice assistants    |
| Delegated autonomy     | Independent execution within defined objectives | Requires effective permission controls          | **Voi MVP — recommended** |
| Proactive colleague    | Anticipates needs and identifies opportunities  | Potentially intrusive                           | Advanced releases         |
| Fully autonomous agent | Minimal direct supervision                      | Significant reliability and security challenges | Long-term development     |

I recommend delegated autonomy combined with selective proactive communication. This strikes the appropriate balance between intelligence, reliability and non-interference.

## **7.13. MVP scope**

| Capability                         | Included     |
| ---------------------------------- | ------------ |
| Independent tool selection         | Yes          |
| Independent execution planning     | Yes          |
| Reasonable low-risk assumptions    | Yes          |
| Clarification when necessary       | Yes          |
| Selective spoken notifications     | Yes          |
| Execution boundaries               | Yes          |
| Basic result verification          | Yes          |
| Automatic retries                  | Stretch goal |
| Adaptive problem resolution        | Stretch goal |
| Proactive environmental monitoring | Later        |
| Intent anticipation                | Later        |
| Mission Mode                       | Later        |
| Autonomous capability acquisition  | Later        |

**Proposed decision:** Voi operates with bounded, delegated autonomy. It independently determines how to fulfil authorised objectives, communicates selectively, exercises reasonable judgement and escalates decisions that exceed its authority.

We have deliberately left planning algorithms, agent frameworks, monitoring mechanisms, budget thresholds and recovery strategies undecided until system design.

Our next and final requirements domain is **Domain 8 — Security and Permissions**. This will establish the safeguards necessary to give Voi meaningful computer access without compromising the user's control, privacy or system integrity.

### **Vocabulary of Note**

| Term             | Meaning                                         | Example                                                           |
| ---------------- | ----------------------------------------------- | ----------------------------------------------------------------- |
| Disproportionate | Excessive relative to the problem               | "A complete rewrite would be disproportionate to the issue."      |
| Anticipatory     | Acting in expectation of a future need          | "Anticipatory intelligence could reduce repetitive instructions." |
| Escalation       | Referring a decision to a higher authority      | "Consequential decisions require escalation to the user."         |
| Bounded autonomy | Independent operation within established limits | "Voi's execution model relies on bounded autonomy."               |
