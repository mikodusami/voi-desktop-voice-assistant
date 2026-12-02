# **Voi — Requirements Engineering**

**Domain 5 of 8: Execution and Tool Integration**

Domain 4 — Task Orchestration — is accepted for our working specification.

Orchestration determines how Voi manages work. Execution determines what Voi can actually accomplish.

## **5.1. Objective**

Voi must translate user intentions into tangible actions across the computing environment, using native system capabilities, external tools, AI agents and application integrations.

The user should not need to know which tool, model or agent is responsible for completing an assignment.

Voi should be capable of extending its functionality without requiring fundamental changes to its core system.

## **5.2. Execution philosophy**

I propose four mechanisms through which Voi can accomplish work.

| Mechanism                | Responsibility                                      | Example                              |
| ------------------------ | --------------------------------------------------- | ------------------------------------ |
| Native tools             | Perform direct computer operations                  | Create, read or organise files       |
| External agents          | Delegate complex intellectual work                  | Have Claude Code implement a feature |
| Application integrations | Interact directly with supported software           | Modify a document                    |
| Computer automation      | Operate applications without dedicated integrations | Navigate a website                   |

These mechanisms should coexist. Voi should select the most reliable available method rather than rely exclusively on graphical computer control.

## **5.3. Functional requirements**

| ID     | Requirement                                    | Priority    |
| ------ | ---------------------------------------------- | ----------- |
| EXE-01 | Execute authorised filesystem operations       | MVP         |
| EXE-02 | Execute authorised terminal commands           | MVP         |
| EXE-03 | Conduct web research                           | MVP         |
| EXE-04 | Generate and modify files                      | MVP         |
| EXE-05 | Delegate assignments to external coding agents | MVP         |
| EXE-06 | Retrieve external agent progress and results   | MVP         |
| EXE-07 | Execute tools without blocking conversation    | MVP         |
| EXE-08 | Return structured execution results            | MVP         |
| EXE-09 | Detect and report execution failures           | MVP         |
| EXE-10 | Stop supported tools and external processes    | MVP         |
| EXE-11 | Enforce execution permissions and constraints  | MVP         |
| EXE-12 | Register and discover additional tools         | High        |
| EXE-13 | Automate browser interactions independently    | High        |
| EXE-14 | Integrate with multiple AI providers           | High        |
| EXE-15 | Connect to external applications and services  | High        |
| EXE-16 | Generate and execute temporary scripts safely  | High        |
| EXE-17 | Control graphical desktop applications         | Enhancement |
| EXE-18 | Operate independent virtual workspaces         | Enhancement |
| EXE-19 | Discover and configure new integrations        | Enhancement |
| EXE-20 | Learn reusable execution workflows             | Enhancement |

## **5.4. Initial capability catalogue**

### **A. Filesystem operations**

| Capability     | Example instruction                             |
| -------------- | ----------------------------------------------- |
| Search files   | "Find my latest résumé."                        |
| Read files     | "Summarise that PDF."                           |
| Create files   | "Save our discussion as a Markdown document."   |
| Modify files   | "Add these findings to my notes."               |
| Organise files | "Sort my Downloads folder by file type."        |
| Compare files  | "Tell me what changed between these documents." |
| Convert files  | "Convert this Markdown document to PDF."        |

### **B. Terminal and system operations**

| Capability             | Example instruction                                         |
| ---------------------- | ----------------------------------------------------------- |
| Execute commands       | "Start the development server."                             |
| Manage processes       | "Stop the server on port 3000."                             |
| Run tests              | "Run the unit tests in the background."                     |
| Git operations         | "Tell me what has changed since my last commit."            |
| System information     | "What's consuming so much memory?"                          |
| Application launching  | "Open my Voi project."                                      |
| Environment management | "Check whether all the project dependencies are installed." |

### **C. Research and knowledge work**

| Capability            | Example instruction                                   |
| --------------------- | ----------------------------------------------------- |
| Web research          | "Research the best speech recognition models."        |
| Source verification   | "Verify the claims in this document."                 |
| Comparative analysis  | "Compare these three frameworks."                     |
| Information synthesis | "Combine the findings into a technical report."       |
| Document generation   | "Create a project specification from our discussion." |
| Data analysis         | "Analyse this CSV and tell me what stands out."       |

### **D. External AI agent integration**

| Capability             | Example instruction                                 |
| ---------------------- | --------------------------------------------------- |
| Agent invocation       | "Have Claude Code implement authentication."        |
| Agent monitoring       | "What is Claude working on?"                        |
| Agent redirection      | "Tell Claude to use a different approach."          |
| Agent cancellation     | "Stop Claude's current assignment."                 |
| Agent coordination     | "Have Claude build it and another agent review it." |
| Agent result retrieval | "Summarise what Claude changed."                    |
| Agent selection        | "Use whichever agent is best suited to this task."  |

These are proposed capabilities. Their exact implementation and availability will depend on the interfaces exposed by the respective agents.

## **5.5. Execution strategy**

Voi should follow a preference hierarchy when determining how to perform an assignment.

\#chatgpt-mermaid-\_r_up\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_up\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_up\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_up\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_up\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_up\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_up\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_up\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_up\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_up\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_up\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_up\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_up\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_up\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_up\_ p{margin:0;}#chatgpt-mermaid-\_r_up\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_up\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_up\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_up\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_up\_ .label text,#chatgpt-mermaid-\_r_up\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_up\_ .node rect,#chatgpt-mermaid-\_r_up\_ .node circle,#chatgpt-mermaid-\_r_up\_ .node ellipse,#chatgpt-mermaid-\_r_up\_ .node polygon,#chatgpt-mermaid-\_r_up\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_up\_ .rough-node .label text,#chatgpt-mermaid-\_r_up\_ .node .label text,#chatgpt-mermaid-\_r_up\_ .image-shape .label,#chatgpt-mermaid-\_r_up\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_up\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_up\_ .rough-node .label,#chatgpt-mermaid-\_r_up\_ .node .label,#chatgpt-mermaid-\_r_up\_ .image-shape .label,#chatgpt-mermaid-\_r_up\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_up\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_up\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_up\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_up\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_up\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_up\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_up\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_up\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_up\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_up\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_up\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_up\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_up\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_up\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_up\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_up\_ .icon-shape,#chatgpt-mermaid-\_r_up\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_up\_ .icon-shape p,#chatgpt-mermaid-\_r_up\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_up\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_up\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_up\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_up\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_up\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_up\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_up\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_up\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_up\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_up\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_up\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_up\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_up\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_up\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_up\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_up\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_up\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_up\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_up\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_up\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_up\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_up\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_up\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_up\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_up\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_up\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_up\_ .node rect,#chatgpt-mermaid-\_r_up\_ .node circle,#chatgpt-mermaid-\_r_up\_ .node ellipse,#chatgpt-mermaid-\_r_up\_ .node polygon,#chatgpt-mermaid-\_r_up\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_up\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_up\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_up\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_up\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_up\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}User assignmentDirect tool available?Execute native toolApplication integrationavailable?Use application integrationSpecialised agent available?Delegate to agentSafe automation available?Execute automationReport limitationValidate resultDeliver resultYesNoYesNoYesNoYesNo

This hierarchy is a default preference, not an inflexible rule. A complex programming assignment, for instance, may be delegated directly to a coding agent even when terminal tools are available.

## **5.6. Extensibility — An important architectural requirement**

I do not want Voi to become a collection of hardcoded voice commands.

We should establish the requirement that new capabilities can be introduced independently of the core conversational system.

Conceptually, each tool or integration should advertise the following:

| Attribute             | Purpose                                        |
| --------------------- | ---------------------------------------------- |
| Name                  | Identify the tool                              |
| Description           | Explain its capabilities                       |
| Inputs                | Define the required information                |
| Outputs               | Define the returned results                    |
| Permissions           | Establish what it can access                   |
| Execution constraints | Define its operational limits                  |
| Cancellation support  | Establish whether execution can be interrupted |
| Side effects          | Identify changes it may make                   |

For example, adding an email integration should not require rewriting Voi's conversation or orchestration logic.

This also creates a foundation for a future ecosystem of third-party Voi capabilities.

## **5.7. The J.A.R.V.I.S. feature — Dynamic capability acquisition**

One particularly compelling future capability would be allowing Voi to construct new tools for itself.

**User:** Voi, I need a way to monitor changes in this directory and tell me whenever a configuration file is modified.

**Voi:** I can create a monitoring utility for that.

Voi generates a small utility, validates it in a restricted environment, requests any necessary permissions and registers it as a reusable capability.

The next day:

**User:** Voi, monitor this project as well.

Voi already possesses the capability.

| Feature                         | Impressiveness | Difficulty | Priority    |
| ------------------------------- | -------------- | ---------- | ----------- |
| Dynamic tool selection          | 8/10           | Low–Medium | MVP         |
| Third-party tool registration   | 9/10           | Medium     | High        |
| Dynamic script generation       | 9/10           | Medium     | High        |
| Self-generated reusable tools   | 10/10          | High       | Enhancement |
| Autonomous capability expansion | 10/10          | Very High  | Future      |

This could eventually make Voi an assistant whose capabilities grow according to the user's needs. However, self-generated tools must never automatically acquire unrestricted permissions.

## **5.8. Non-interference requirement**

This is particularly important given our governing objective of reducing context switching.

**Voi must not compete with the user for control of the computer.**

| Resource       | Expected behaviour                                                     |
| -------------- | ---------------------------------------------------------------------- |
| Mouse          | Remains under user control                                             |
| Keyboard       | Remains under user control                                             |
| Active window  | Voi does not change focus without authorisation                        |
| Browser        | Background research uses independent execution contexts where possible |
| Filesystem     | Concurrent modifications are coordinated                               |
| Terminal       | Background commands execute independently of the user's terminal       |
| Audio          | Spoken notifications respect active conversation                       |
| CPU and memory | Background workloads remain subject to resource limits                 |

If Voi cannot perform an operation without interfering with the user, it should explain the limitation or request permission.

## **5.9. Execution permissions**

Although we will specify security comprehensively in Domain 8, execution must distinguish between operations of varying consequence.

| Risk level | Example                        | Default behaviour                                           |
| ---------- | ------------------------------ | ----------------------------------------------------------- |
| Low        | Read an authorised file        | Execute                                                     |
| Low        | Conduct research               | Execute                                                     |
| Moderate   | Create a new document          | Execute within authorised workspace                         |
| Moderate   | Modify existing code           | Execute within delegated scope; preserve changes for review |
| High       | Delete files permanently       | Require confirmation                                        |
| High       | Send an external communication | Require confirmation                                        |
| High       | Install system software        | Require confirmation                                        |
| Critical   | Modify security settings       | Restricted or explicitly authorised                         |

The model may recommend actions, but permission enforcement must occur independently of the model's judgement.

## **5.10. Edge cases**

| Scenario                                | Expected behaviour                                         |
| --------------------------------------- | ---------------------------------------------------------- |
| Tool is unavailable                     | Select an appropriate alternative or report the limitation |
| Agent becomes unresponsive              | Detect timeout and stop or recover safely                  |
| Command returns an error                | Interpret the failure and attempt an authorised recovery   |
| Operation partially succeeds            | Report completed and incomplete actions accurately         |
| File changes during execution           | Detect the conflict before applying further changes        |
| Tool requests excessive permissions     | Deny the request or obtain explicit authorisation          |
| External service reaches its rate limit | Queue or retry within defined limits                       |
| Tool produces incorrect output          | Validate where objectively possible                        |
| Execution is cancelled                  | Stop supported processes and report any remaining effects  |

## **5.11. Acceptance criteria**

Domain 5 is considered complete when Voi can:

- Create and read local files through voice instructions.
- Execute authorised terminal commands in the background.
- Conduct genuine web research and save sourced findings.
- Invoke at least one external coding agent.
- Retrieve the agent's progress and final results.
- Execute three independent operations concurrently.
- Handle an execution failure without terminating unrelated assignments.
- Perform supported operations without taking over the user's active desktop.
- Prevent unauthorised or destructive operations.

## **5.12. Alternative Angles — Execution architecture**

| Approach                 | Advantages                      | Disadvantages                                  | Best Suited When                     |
| ------------------------ | ------------------------------- | ---------------------------------------------- | ------------------------------------ |
| Hardcoded tools          | Fast, reliable and predictable  | Limited extensibility                          | Basic prototypes                     |
| Extensible tool registry | Reliable and expandable         | Requires consistent tool contracts             | **Voi MVP — recommended**            |
| Computer-use agent       | Broad application compatibility | Slow, unreliable and potentially disruptive    | Unsupported application integrations |
| Dynamic tool generation  | Exceptional flexibility         | Significant security and validation challenges | Advanced releases                    |

I recommend an extensible tool registry supplemented by external agent integrations.

This gives us a reliable foundation while preserving the ambition of building something considerably more capable than a conventional assistant.

## **5.13. MVP scope**

For the hackathon, I would establish five execution capabilities as mandatory.

| Priority | Capability              |
| -------- | ----------------------- |
| 1        | Filesystem operations   |
| 2        | Terminal execution      |
| 3        | Claude Code integration |
| 4        | Web research            |
| 5        | Document generation     |

With these five capabilities, Voi can already perform meaningful pair programming, research and general productivity work without requiring the user to leave their current application.

Comprehensive graphical computer control, universal application support and self-generated tools remain expansion features.

**Proposed decision:** Voi uses an extensible execution system that combines native tools, terminal operations, specialised AI agents and application integrations, prioritising non-disruptive and reliable execution over unrestricted computer control.

The specific integration protocols, tool frameworks, sandboxing mechanisms and operating system remain undecided until technical feasibility and system design. External agent integration, particularly live redirection and cancellation, will require validation.

Upon approval, we proceed to **Domain 6 — Memory and State Management**, where we establish what Voi remembers across conversations, assignments, applications and computer sessions.

### **Vocabulary of Note**

| Term                   | Meaning                                                                 | Example                                                                             |
| ---------------------- | ----------------------------------------------------------------------- | ----------------------------------------------------------------------------------- |
| Extensibility          | The ability to introduce new functionality without redesigning a system | "Extensibility is fundamental to Voi's architecture."                               |
| Tangible               | Producing a concrete, observable result                                 | "Every assignment should produce a tangible outcome."                               |
| Interoperability       | The ability of different systems to work together                       | "Agent interoperability allows Voi to coordinate different AI providers."           |
| Capability acquisition | Obtaining new operational abilities                                     | "Dynamic capability acquisition could distinguish Voi from traditional assistants." |
