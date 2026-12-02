# **Voi — Low-Level System Design (LLD)**

**Component 2 of 12: Task Orchestrator and Scheduler**

The Task Orchestrator is the central operational engine of Voi. It is responsible for ensuring that the user can delegate, modify and manage multiple assignments without interrupting their own work or the conversational intelligence.

It must operate independently of Gemini, Claude and the audio subsystem.

## **1. Design objectives**

| Objective           | Engineering requirement                                 |
| ------------------- | ------------------------------------------------------- |
| Concurrency         | Multiple assignments progress independently.            |
| Responsiveness      | Task execution never blocks conversation.               |
| Isolation           | Assignments cannot inadvertently affect one another.    |
| Controllability     | The user can cancel or redirect assignments.            |
| Consistency         | Operational state accurately reflects execution.        |
| Recoverability      | Failures are contained and handled appropriately.       |
| Resource efficiency | Computational and financial consumption remain bounded. |
| Extensibility       | Additional executors can be introduced independently.   |

**Primary technologies:** Python `asyncio`, Pydantic, SQLite and managed subprocesses.

## **2. Internal architecture**

The Task Orchestrator will consist of seven logical components.

\#chatgpt-mermaid-\_r_24v\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_24v\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_24v\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_24v\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_24v\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_24v\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_24v\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_24v\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_24v\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_24v\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_24v\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_24v\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_24v\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_24v\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_24v\_ p{margin:0;}#chatgpt-mermaid-\_r_24v\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_24v\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_24v\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_24v\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_24v\_ .label text,#chatgpt-mermaid-\_r_24v\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_24v\_ .node rect,#chatgpt-mermaid-\_r_24v\_ .node circle,#chatgpt-mermaid-\_r_24v\_ .node ellipse,#chatgpt-mermaid-\_r_24v\_ .node polygon,#chatgpt-mermaid-\_r_24v\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_24v\_ .rough-node .label text,#chatgpt-mermaid-\_r_24v\_ .node .label text,#chatgpt-mermaid-\_r_24v\_ .image-shape .label,#chatgpt-mermaid-\_r_24v\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_24v\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_24v\_ .rough-node .label,#chatgpt-mermaid-\_r_24v\_ .node .label,#chatgpt-mermaid-\_r_24v\_ .image-shape .label,#chatgpt-mermaid-\_r_24v\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_24v\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_24v\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_24v\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_24v\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_24v\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_24v\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_24v\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_24v\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_24v\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_24v\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_24v\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_24v\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_24v\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_24v\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_24v\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_24v\_ .icon-shape,#chatgpt-mermaid-\_r_24v\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_24v\_ .icon-shape p,#chatgpt-mermaid-\_r_24v\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_24v\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_24v\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_24v\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_24v\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_24v\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_24v\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_24v\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_24v\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_24v\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_24v\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_24v\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_24v\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_24v\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_24v\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_24v\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_24v\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_24v\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_24v\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_24v\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_24v\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_24v\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_24v\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_24v\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_24v\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_24v\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_24v\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_24v\_ .node rect,#chatgpt-mermaid-\_r_24v\_ .node circle,#chatgpt-mermaid-\_r_24v\_ .node ellipse,#chatgpt-mermaid-\_r_24v\_ .node polygon,#chatgpt-mermaid-\_r_24v\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_24v\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_24v\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_24v\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_24v\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_24v\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Conversation ControllerCommand HandlerTerminal InterfaceTask ManagerState StoreSchedulerExecution ManagerWorker 1Worker 2Worker 3Execution GatewayTools and AgentsExecution ResultsEvent BusNotification Manager

| Component            | Responsibility                                      |
| -------------------- | --------------------------------------------------- |
| Command Handler      | Receive and validate task management commands.      |
| Task Manager         | Own task records and enforce lifecycle transitions. |
| Scheduler            | Determine which assignments execute next.           |
| Execution Manager    | Coordinate active execution attempts.               |
| Worker               | Execute an individual assignment asynchronously.    |
| Cancellation Manager | Coordinate interruption and process termination.    |
| Resource Manager     | Enforce concurrency, time and execution limits.     |

These components will initially reside within the same Python process.

## **3. Concurrency model**

Voi will employ cooperative asynchronous concurrency alongside independent operating system processes where necessary.

\#chatgpt-mermaid-\_r_25c\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_25c\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_25c\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_25c\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_25c\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_25c\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_25c\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_25c\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_25c\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_25c\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_25c\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_25c\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_25c\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_25c\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_25c\_ p{margin:0;}#chatgpt-mermaid-\_r_25c\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_25c\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_25c\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_25c\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_25c\_ .label text,#chatgpt-mermaid-\_r_25c\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_25c\_ .node rect,#chatgpt-mermaid-\_r_25c\_ .node circle,#chatgpt-mermaid-\_r_25c\_ .node ellipse,#chatgpt-mermaid-\_r_25c\_ .node polygon,#chatgpt-mermaid-\_r_25c\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_25c\_ .rough-node .label text,#chatgpt-mermaid-\_r_25c\_ .node .label text,#chatgpt-mermaid-\_r_25c\_ .image-shape .label,#chatgpt-mermaid-\_r_25c\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_25c\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_25c\_ .rough-node .label,#chatgpt-mermaid-\_r_25c\_ .node .label,#chatgpt-mermaid-\_r_25c\_ .image-shape .label,#chatgpt-mermaid-\_r_25c\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_25c\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_25c\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_25c\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_25c\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_25c\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_25c\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_25c\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_25c\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_25c\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_25c\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_25c\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_25c\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_25c\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_25c\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_25c\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_25c\_ .icon-shape,#chatgpt-mermaid-\_r_25c\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_25c\_ .icon-shape p,#chatgpt-mermaid-\_r_25c\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_25c\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_25c\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_25c\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_25c\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_25c\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_25c\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_25c\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_25c\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_25c\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_25c\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_25c\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_25c\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_25c\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_25c\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_25c\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_25c\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_25c\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_25c\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_25c\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_25c\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_25c\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_25c\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_25c\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_25c\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_25c\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_25c\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_25c\_ .node rect,#chatgpt-mermaid-\_r_25c\_ .node circle,#chatgpt-mermaid-\_r_25c\_ .node ellipse,#chatgpt-mermaid-\_r_25c\_ .node polygon,#chatgpt-mermaid-\_r_25c\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_25c\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_25c\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_25c\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_25c\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_25c\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Python Event LoopVoice SessionCommand ProcessingTask SchedulerNotification ProcessingWorker 1 - ResearchWorker 2 - CodingWorker 3 - TestingClaude Code ProcessTest Runner Process

The event loop coordinates operations without waiting synchronously for lengthy assignments to complete.

| Workload                       | Execution mechanism                 |
| ------------------------------ | ----------------------------------- |
| Model API requests             | Asynchronous network operations     |
| Web research                   | Asynchronous network operations     |
| Claude Code                    | Managed subprocess or Agent SDK     |
| Terminal commands              | Asynchronous subprocesses           |
| Blocking filesystem operations | Restricted thread pool              |
| CPU-intensive computation      | Separate process where necessary    |
| State transitions              | Serialised orchestration operations |

### **Initial configuration**

| Parameter                       | Default                           |
| ------------------------------- | --------------------------------- |
| Maximum concurrent assignments  | 3                                 |
| Maximum queued assignments      | 50                                |
| Default task timeout            | 30 minutes                        |
| Cancellation grace period       | 5 seconds                         |
| Forced termination grace period | 2 seconds                         |
| Automatic retries               | 1 for eligible transient failures |
| Task priority                   | Normal                            |

These values are configurable starting points, not permanent system limitations.

Three concurrent assignments means three independently progressing tasks. It does not imply that all underlying Python operations execute simultaneously on separate CPU cores.

## **4. Task submission pipeline**

Whenever the user delegates an assignment, Voi follows a deterministic submission process.

\#chatgpt-mermaid-\_r_25v\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_25v\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_25v\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_25v\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_25v\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_25v\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_25v\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_25v\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_25v\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_25v\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_25v\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_25v\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_25v\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_25v\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_25v\_ p{margin:0;}#chatgpt-mermaid-\_r_25v\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_25v\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_25v\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_25v\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_25v\_ .label text,#chatgpt-mermaid-\_r_25v\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_25v\_ .node rect,#chatgpt-mermaid-\_r_25v\_ .node circle,#chatgpt-mermaid-\_r_25v\_ .node ellipse,#chatgpt-mermaid-\_r_25v\_ .node polygon,#chatgpt-mermaid-\_r_25v\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_25v\_ .rough-node .label text,#chatgpt-mermaid-\_r_25v\_ .node .label text,#chatgpt-mermaid-\_r_25v\_ .image-shape .label,#chatgpt-mermaid-\_r_25v\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_25v\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_25v\_ .rough-node .label,#chatgpt-mermaid-\_r_25v\_ .node .label,#chatgpt-mermaid-\_r_25v\_ .image-shape .label,#chatgpt-mermaid-\_r_25v\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_25v\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_25v\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_25v\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_25v\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_25v\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_25v\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_25v\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_25v\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_25v\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_25v\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_25v\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_25v\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_25v\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_25v\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_25v\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_25v\_ .icon-shape,#chatgpt-mermaid-\_r_25v\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_25v\_ .icon-shape p,#chatgpt-mermaid-\_r_25v\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_25v\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_25v\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_25v\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_25v\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_25v\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_25v\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_25v\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_25v\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_25v\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_25v\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_25v\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_25v\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_25v\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_25v\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_25v\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_25v\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_25v\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_25v\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_25v\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_25v\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_25v\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_25v\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_25v\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_25v\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_25v\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_25v\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_25v\_ .node rect,#chatgpt-mermaid-\_r_25v\_ .node circle,#chatgpt-mermaid-\_r_25v\_ .node ellipse,#chatgpt-mermaid-\_r_25v\_ .node polygon,#chatgpt-mermaid-\_r_25v\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_25v\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_25v\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_25v\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_25v\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_25v\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Received instructionValidate commandCheck duplicate commandResolve originating contextEstablish executionpermissionsCreate task recordPersist taskAdd to scheduling queueReturn taskacknowledgementBackground execution

The acknowledgement must be returned immediately after successful acceptance, rather than after completion.

For example:

**User:** Voi, research speech recognition models.

**Voi:** I've started a comparison.

That response is appropriate only once execution has actually started. If the assignment is waiting for an available worker, Voi should instead acknowledge that it has been queued.

This distinction preserves operational honesty.

## **5. Scheduler design**

The scheduler determines which eligible assignments execute next.

### **Scheduling policy**

We will use a bounded priority queue, with first-in-first-out ordering among assignments of equal priority.

| Priority | Example                                 |
| -------- | --------------------------------------- |
| Urgent   | Investigate a failed development server |
| High     | Resolve a blocking authentication issue |
| Normal   | Research alternative libraries          |
| Low      | Organise nonessential documents         |

Consider the following illustrative queue:

| Task                       | Priority | Submission order | Execution order |
| -------------------------- | -------- | ---------------- | --------------- |
| Research databases         | Normal   | 1                | 3               |
| Generate documentation     | Low      | 2                | 4               |
| Fix authentication         | High     | 3                | 2               |
| Investigate crashed server | Urgent   | 4                | 1               |

This ordering applies to queued assignments. An urgent assignment does not automatically terminate work that is already running.

### **Scheduling rules**

- Execute assignments only when their permissions and dependencies are satisfied.
- Respect the configured concurrency limit.
- Preserve submission order among equally prioritised tasks.
- Prevent indefinitely delayed low-priority work through priority ageing if needed.
- Do not interrupt active work merely because a higher-priority assignment arrives.

For the MVP, straightforward priority scheduling is sufficient. Advanced scheduling and automatic preemption remain optional.

## **6. Task execution lifecycle**

\#chatgpt-mermaid-\_r_2gh\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_2gh\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2gh\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2gh\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_2gh\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2gh\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_2gh\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_2gh\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_2gh\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_2gh\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_2gh\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_2gh\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2gh\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2gh\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_2gh\_ p{margin:0;}#chatgpt-mermaid-\_r_2gh\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2gh\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2gh\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2gh\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_2gh\_ .label text,#chatgpt-mermaid-\_r_2gh\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2gh\_ .node rect,#chatgpt-mermaid-\_r_2gh\_ .node circle,#chatgpt-mermaid-\_r_2gh\_ .node ellipse,#chatgpt-mermaid-\_r_2gh\_ .node polygon,#chatgpt-mermaid-\_r_2gh\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_2gh\_ .rough-node .label text,#chatgpt-mermaid-\_r_2gh\_ .node .label text,#chatgpt-mermaid-\_r_2gh\_ .image-shape .label,#chatgpt-mermaid-\_r_2gh\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_2gh\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_2gh\_ .rough-node .label,#chatgpt-mermaid-\_r_2gh\_ .node .label,#chatgpt-mermaid-\_r_2gh\_ .image-shape .label,#chatgpt-mermaid-\_r_2gh\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_2gh\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_2gh\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2gh\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2gh\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_2gh\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_2gh\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_2gh\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2gh\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2gh\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_2gh\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_2gh\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2gh\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2gh\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_2gh\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2gh\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_2gh\_ .icon-shape,#chatgpt-mermaid-\_r_2gh\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_2gh\_ .icon-shape p,#chatgpt-mermaid-\_r_2gh\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_2gh\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_2gh\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2gh\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_2gh\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_2gh\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_2gh\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_2gh\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_2gh\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_2gh\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2gh\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_2gh\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_2gh\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_2gh\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2gh\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_2gh\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_2gh\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2gh\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_2gh\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_2gh\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2gh\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_2gh\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2gh\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_2gh\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_2gh\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_2gh\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_2gh\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_2gh\_ .node rect,#chatgpt-mermaid-\_r_2gh\_ .node circle,#chatgpt-mermaid-\_r_2gh\_ .node ellipse,#chatgpt-mermaid-\_r_2gh\_ .node polygon,#chatgpt-mermaid-\_r_2gh\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_2gh\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_2gh\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_2gh\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_2gh\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2gh\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Task queuedWorker availableValidate permissions andbudgetCreate execution attemptMark task runningInvoke executorExecution outcomeValidate resultEvaluate retry eligibilityMark blockedStop executionMark completedMark failedVerify terminationMark cancelledPublish eventSuccessFailurePermission requiredCancellationRetry permittedNo retryAuthorised

A blocked assignment that has released its execution resources returns to the queue when unblocked. If it retains a live external process, that process must remain accounted for within resource limits.

Every significant transition produces a structured event and a persistent state update.

## **7. Execution contracts**

The Task Orchestrator must not depend directly on the implementation of individual agents.

We will establish a common executor protocol.

```
from typing import Protocol, AsyncIteratorclass TaskExecutor(Protocol):    async def execute(        self,        task: Task,        attempt: ExecutionAttempt,        cancellation: CancellationToken,    ) -> ExecutionResult:        ...    async def cancel(        self,        attempt: ExecutionAttempt,    ) -> bool:        ...    def supports(self, capability: str) -> bool:        ...
```

Every executor will declare its supported capabilities.

| Executor               | Execution         | Cancellation                | Live redirection               |
| ---------------------- | ----------------- | --------------------------- | ------------------------------ |
| Filesystem             | Yes               | Cooperative                 | Generally unnecessary          |
| Terminal               | Yes               | Process termination         | Generally no                   |
| Research agent         | Yes               | Cooperative                 | Implementation-dependent       |
| Claude Code            | Yes               | SDK or process interruption | Subject to integration support |
| Future external agents | Adapter-dependent | Adapter-dependent           | Adapter-dependent              |

The orchestrator must accommodate differences between executors without exposing those differences unnecessarily to the user.

## **8. Cancellation architecture**

Cancellation is particularly important because Voi operates autonomously.

The user must always retain the ability to interrupt its work.

Process SupervisorWorkerOrchestratorUserProcess SupervisorWorkerOrchestratorUser#chatgpt-mermaid-\_r_2ie\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_2ie\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2ie\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2ie\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_2ie\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ie\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_2ie\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_2ie\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_2ie\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_2ie\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_2ie\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_2ie\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ie\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ie\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_2ie\_ p{margin:0;}#chatgpt-mermaid-\_r_2ie\_ .actor{stroke:rgb(83, 154, 248);fill:rgb(222, 234, 251);stroke-width:1;}#chatgpt-mermaid-\_r_2ie\_ rect.actor.outer-path[data-look="neo"]{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ie\_ rect.note[data-look="neo"]{stroke:rgb(107, 198, 127);fill:rgb(243, 243, 243);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ie\_ text.actor>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_2ie\_ .actor-line{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ie\_ .innerArc{stroke-width:1.5;stroke-dasharray:none;}#chatgpt-mermaid-\_r_2ie\_ .messageLine0{stroke-width:1.5;stroke-dasharray:none;stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_2ie\_ .messageLine1{stroke-width:1.5;stroke-dasharray:2,2;stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_2ie\_ [id$="-arrowhead"] path{fill:rgb(97, 97, 97);stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_2ie\_ .sequenceNumber{fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2ie\_ [id$="-sequencenumber"]{fill:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_2ie\_ [id$="-crosshead"] path{fill:rgb(97, 97, 97);stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_2ie\_ .messageText{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_2ie\_ .labelBox{stroke:rgba(0, 0, 0, 0.1);fill:rgb(252, 252, 252);filter:none;}#chatgpt-mermaid-\_r_2ie\_ .labelText,#chatgpt-mermaid-\_r_2ie\_ .labelText>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_2ie\_ .loopText,#chatgpt-mermaid-\_r_2ie\_ .loopText>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_2ie\_ .sectionTitle,#chatgpt-mermaid-\_r_2ie\_ .sectionTitle>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_2ie\_ .loopLine{stroke-width:2px;stroke-dasharray:2,2;stroke:rgba(0, 0, 0, 0.1);fill:rgba(0, 0, 0, 0.1);}#chatgpt-mermaid-\_r_2ie\_ .note{stroke:rgb(107, 198, 127);fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_2ie\_ .noteText,#chatgpt-mermaid-\_r_2ie\_ .noteText>tspan{fill:rgb(13, 13, 13);stroke:none;font-weight:normal;}#chatgpt-mermaid-\_r_2ie\_ .activation0{fill:rgb(243, 243, 243);stroke:hsl(0, 0%, 85.2941176471%);}#chatgpt-mermaid-\_r_2ie\_ .activation1{fill:rgb(243, 243, 243);stroke:hsl(0, 0%, 85.2941176471%);}#chatgpt-mermaid-\_r_2ie\_ .activation2{fill:rgb(243, 243, 243);stroke:hsl(0, 0%, 85.2941176471%);}#chatgpt-mermaid-\_r_2ie\_ .actorPopupMenu{position:absolute;}#chatgpt-mermaid-\_r_2ie\_ .actorPopupMenuPanel{position:absolute;fill:rgb(222, 234, 251);box-shadow:0px 8px 16px 0px rgba(0,0,0,0.2);filter:drop-shadow(3px 5px 2px rgb(0 0 0 / 0.4));}#chatgpt-mermaid-\_r_2ie\_ .actor-man circle,#chatgpt-mermaid-\_r_2ie\_ line{fill:rgb(222, 234, 251);stroke-width:2px;}#chatgpt-mermaid-\_r_2ie\_ g rect.rect{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_2ie\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_2ie\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_2ie\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_2ie\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_2ie\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ie\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_2ie\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_2ie\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_2ie\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ie\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_2ie\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_2ie\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ie\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_2ie\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_2ie\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ie\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_2ie\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ie\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Stop the researchMark task CANCELLINGSignal cancellationInterrupt managed executionTermination statusConfirm execution stoppedMark task CANCELLEDResearch stopped

### **Cancellation token**

```
import asyncioclass CancellationToken:    def __init__(self):        self._event = asyncio.Event()    def cancel(self):        self._event.set()    @property    def is_cancelled(self) -> bool:        return self._event.is_set()    async def wait(self):        await self._event.wait()
```

Cooperative cancellation allows tools and agents to stop at safe execution boundaries.

For external processes, the escalation sequence is:

| Stage | Action                                    |
| ----- | ----------------------------------------- |
| 1     | Request cooperative interruption          |
| 2     | Send an appropriate termination signal    |
| 3     | Force termination after the grace period  |
| 4     | Verify that managed execution has stopped |
| 5     | Update authoritative task state           |

If termination cannot be verified, Voi must report that uncertainty rather than claim the assignment was successfully cancelled.

Cancellation also does not imply rollback. Any completed side effects must be recorded.

## **9. Dynamic task redirection**

This is one of Voi's defining capabilities.

Consider the user saying:

> Have Claude implement authentication.

Then, while Claude is working:

> Actually, use OAuth instead, and don't change the public API.

The orchestrator must safely revise the existing assignment.

\#chatgpt-mermaid-\_r_2ir\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_2ir\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2ir\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2ir\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_2ir\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ir\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_2ir\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_2ir\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_2ir\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_2ir\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_2ir\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_2ir\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ir\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ir\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_2ir\_ p{margin:0;}#chatgpt-mermaid-\_r_2ir\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ir\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ir\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ir\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_2ir\_ .label text,#chatgpt-mermaid-\_r_2ir\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ir\_ .node rect,#chatgpt-mermaid-\_r_2ir\_ .node circle,#chatgpt-mermaid-\_r_2ir\_ .node ellipse,#chatgpt-mermaid-\_r_2ir\_ .node polygon,#chatgpt-mermaid-\_r_2ir\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_2ir\_ .rough-node .label text,#chatgpt-mermaid-\_r_2ir\_ .node .label text,#chatgpt-mermaid-\_r_2ir\_ .image-shape .label,#chatgpt-mermaid-\_r_2ir\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_2ir\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_2ir\_ .rough-node .label,#chatgpt-mermaid-\_r_2ir\_ .node .label,#chatgpt-mermaid-\_r_2ir\_ .image-shape .label,#chatgpt-mermaid-\_r_2ir\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_2ir\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_2ir\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ir\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ir\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_2ir\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_2ir\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_2ir\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2ir\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2ir\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_2ir\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_2ir\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ir\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ir\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_2ir\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ir\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_2ir\_ .icon-shape,#chatgpt-mermaid-\_r_2ir\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_2ir\_ .icon-shape p,#chatgpt-mermaid-\_r_2ir\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_2ir\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_2ir\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2ir\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_2ir\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_2ir\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_2ir\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_2ir\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_2ir\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_2ir\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ir\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_2ir\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_2ir\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_2ir\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ir\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_2ir\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_2ir\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ir\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_2ir\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_2ir\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ir\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_2ir\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ir\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_2ir\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_2ir\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_2ir\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_2ir\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_2ir\_ .node rect,#chatgpt-mermaid-\_r_2ir\_ .node circle,#chatgpt-mermaid-\_r_2ir\_ .node ellipse,#chatgpt-mermaid-\_r_2ir\_ .node polygon,#chatgpt-mermaid-\_r_2ir\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_2ir\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_2ir\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_2ir\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_2ir\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ir\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Modification requestIdentify existing taskValidate revised objectiveValidate permissionsSafe live redirectionsupported?Update executor contractCancel existing attemptVerify terminationIncrement task revisionContinue or restart executionYesNo

### **Revision management**

| Event                    | Revision | Attempt |
| ------------------------ | -------- | ------- |
| Implement authentication | 1        | 1       |
| Change to OAuth          | 2        | 2       |
| Preserve public API      | 3        | 3       |
| Retry after failure      | 3        | 4       |

For the MVP, I recommend **controlled cancellation and restart** as the default redirection mechanism.

It is easier to reason about and prevents an older execution attempt from continuing under obsolete instructions.

Live redirection can be introduced for agents that reliably acknowledge and enforce revised instructions.

Importantly, restarting an assignment must account for any files or resources already modified by its previous attempt.

## **10. Resource conflict management**

Because the human and multiple agents may be working simultaneously, resource conflicts are inevitable.

### **Example**

Two agents receive assignments involving the same repository.

\#chatgpt-mermaid-\_r_2j2\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_2j2\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2j2\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2j2\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_2j2\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2j2\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_2j2\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_2j2\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_2j2\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_2j2\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_2j2\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_2j2\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2j2\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2j2\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_2j2\_ p{margin:0;}#chatgpt-mermaid-\_r_2j2\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2j2\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2j2\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2j2\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_2j2\_ .label text,#chatgpt-mermaid-\_r_2j2\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2j2\_ .node rect,#chatgpt-mermaid-\_r_2j2\_ .node circle,#chatgpt-mermaid-\_r_2j2\_ .node ellipse,#chatgpt-mermaid-\_r_2j2\_ .node polygon,#chatgpt-mermaid-\_r_2j2\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_2j2\_ .rough-node .label text,#chatgpt-mermaid-\_r_2j2\_ .node .label text,#chatgpt-mermaid-\_r_2j2\_ .image-shape .label,#chatgpt-mermaid-\_r_2j2\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_2j2\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_2j2\_ .rough-node .label,#chatgpt-mermaid-\_r_2j2\_ .node .label,#chatgpt-mermaid-\_r_2j2\_ .image-shape .label,#chatgpt-mermaid-\_r_2j2\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_2j2\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_2j2\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2j2\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2j2\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_2j2\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_2j2\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_2j2\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2j2\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2j2\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_2j2\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_2j2\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2j2\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2j2\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_2j2\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2j2\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_2j2\_ .icon-shape,#chatgpt-mermaid-\_r_2j2\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_2j2\_ .icon-shape p,#chatgpt-mermaid-\_r_2j2\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_2j2\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_2j2\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2j2\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_2j2\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_2j2\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_2j2\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_2j2\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_2j2\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_2j2\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2j2\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_2j2\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_2j2\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_2j2\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2j2\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_2j2\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_2j2\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2j2\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_2j2\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_2j2\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2j2\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_2j2\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2j2\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_2j2\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_2j2\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_2j2\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_2j2\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_2j2\_ .node rect,#chatgpt-mermaid-\_r_2j2\_ .node circle,#chatgpt-mermaid-\_r_2j2\_ .node ellipse,#chatgpt-mermaid-\_r_2j2\_ .node polygon,#chatgpt-mermaid-\_r_2j2\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_2j2\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_2j2\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_2j2\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_2j2\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2j2\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Git RepositoryHuman WorkspaceAgent A WorktreeAgent B WorktreeFrontend DevelopmentAuthentication ChangesDatabase ChangesReviewable Changes

| Resource               | Protection mechanism                             |
| ---------------------- | ------------------------------------------------ |
| Source-code repository | Git worktrees for independent coding assignments |
| Individual files       | Resource locks and content-hash validation       |
| Output documents       | Unique artifact paths and atomic writes          |
| Browser sessions       | Independent browser contexts                     |
| Agent conversations    | Separate session identifiers                     |
| Terminal processes     | Independent managed process groups               |
| SQLite writes          | Transactional state updates                      |

Git worktrees will allow Voi to avoid modifying the user's active codebase while the user is working.

However, worktrees do not automatically include uncommitted changes from the user's working directory. Voi must explicitly account for this when establishing the agent's context.

Resource locks protect cooperating Voi components, not arbitrary external applications. Content validation and execution restrictions are therefore also necessary.

## **11. Task dependencies**

Although dependencies are an expansion feature, our architecture should accommodate them without major redesign.

**User:** Have Claude implement the feature, then run the tests and generate documentation if they pass.

\#chatgpt-mermaid-\_r_2j9\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_2j9\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2j9\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2j9\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_2j9\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2j9\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_2j9\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_2j9\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_2j9\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_2j9\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_2j9\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_2j9\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2j9\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2j9\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_2j9\_ p{margin:0;}#chatgpt-mermaid-\_r_2j9\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2j9\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2j9\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2j9\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_2j9\_ .label text,#chatgpt-mermaid-\_r_2j9\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2j9\_ .node rect,#chatgpt-mermaid-\_r_2j9\_ .node circle,#chatgpt-mermaid-\_r_2j9\_ .node ellipse,#chatgpt-mermaid-\_r_2j9\_ .node polygon,#chatgpt-mermaid-\_r_2j9\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_2j9\_ .rough-node .label text,#chatgpt-mermaid-\_r_2j9\_ .node .label text,#chatgpt-mermaid-\_r_2j9\_ .image-shape .label,#chatgpt-mermaid-\_r_2j9\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_2j9\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_2j9\_ .rough-node .label,#chatgpt-mermaid-\_r_2j9\_ .node .label,#chatgpt-mermaid-\_r_2j9\_ .image-shape .label,#chatgpt-mermaid-\_r_2j9\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_2j9\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_2j9\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2j9\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2j9\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_2j9\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_2j9\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_2j9\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2j9\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2j9\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_2j9\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_2j9\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2j9\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2j9\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_2j9\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2j9\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_2j9\_ .icon-shape,#chatgpt-mermaid-\_r_2j9\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_2j9\_ .icon-shape p,#chatgpt-mermaid-\_r_2j9\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_2j9\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_2j9\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2j9\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_2j9\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_2j9\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_2j9\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_2j9\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_2j9\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_2j9\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2j9\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_2j9\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_2j9\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_2j9\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2j9\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_2j9\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_2j9\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2j9\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_2j9\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_2j9\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2j9\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_2j9\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2j9\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_2j9\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_2j9\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_2j9\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_2j9\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_2j9\_ .node rect,#chatgpt-mermaid-\_r_2j9\_ .node circle,#chatgpt-mermaid-\_r_2j9\_ .node ellipse,#chatgpt-mermaid-\_r_2j9\_ .node polygon,#chatgpt-mermaid-\_r_2j9\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_2j9\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_2j9\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_2j9\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_2j9\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2j9\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Implement featureRun testsTests passed?Generate documentationReport or investigate failureYesNo

Each assignment may reference preceding assignments through dependency identifiers.

The scheduler must prevent dependent assignments from executing prematurely.

| Dependency outcome     | Behaviour                                           |
| ---------------------- | --------------------------------------------------- |
| Completed successfully | Dependent assignment becomes eligible               |
| Still running          | Dependent assignment waits                          |
| Failed                 | Dependent assignment remains blocked                |
| Cancelled              | Dependent assignment does not automatically proceed |

Circular dependencies must be rejected before execution.

For the MVP, we will establish the necessary data contracts but defer sophisticated workflow planning until the concurrent execution foundation is stable.

## **12. Failure handling and retries**

Voi must distinguish between transient failures and failures that require intervention.

| Failure                       | Response                                          |
| ----------------------------- | ------------------------------------------------- |
| Temporary network outage      | Bounded retry                                     |
| API rate limit                | Respect provider retry guidance                   |
| Invalid tool parameters       | Correct if safe or request clarification          |
| Permission denied             | Block and request authorisation where appropriate |
| Agent crash                   | Record failure and evaluate recovery              |
| Invalid file path             | Resolve safely or ask the user                    |
| Execution timeout             | Cancel the affected assignment                    |
| Conflicting file modification | Preserve changes and report conflict              |
| Exhausted financial budget    | Stop further expenditure                          |
| Unknown execution outcome     | Mark interrupted and reconcile                    |

Automatic retries are appropriate only when the operation is safe to repeat.

An operation that may already have produced an external side effect must not be repeated blindly.

## **13. Orchestrator public interface**

The Conversation Controller and Terminal Interface should interact with the orchestrator through a relatively small public API.

```
from uuid import UUIDclass TaskOrchestrator:    async def submit(        self,        command: CreateTaskPayload,    ) -> Task:        ...    async def cancel(        self,        task_id: UUID,    ) -> None:        ...    async def modify(        self,        task_id: UUID,        instruction: str,    ) -> Task:        ...    async def get_task(        self,        task_id: UUID,    ) -> Task:        ...    async def list_tasks(        self,        status: TaskStatus | None = None,    ) -> list[Task]:        ...
```

These methods represent preliminary interfaces. Trusted command metadata and permission context must be supplied by the application layer rather than generated by the reasoning model.

## **14. Task state consistency**

All task state transitions should pass through a single authoritative orchestration path.

Consider this race condition:

1. Claude finishes an assignment.
2. The user simultaneously requests cancellation.
3. Both operations attempt to update the same task.

Voi must resolve this deterministically.

The winning transition is established by the committed state change, with subsequent requests evaluated against the updated state.

A completed task cannot subsequently be reported as cancelled, and a cancellation-in-progress task cannot silently transition to completed because an outdated execution result arrives.

We will use serialised state transitions, revision validation and atomic database transactions.

## **15. Repository structure**

```
src/voi/orchestration/
├── __init__.py
├── orchestrator.py
├── task_manager.py
├── scheduler.py
├── worker.py
├── cancellation.py
├── lifecycle.py
├── resources.py
├── retry.py
└── dependencies.py

tests/
├── unit/
│   ├── test_scheduler.py
│   ├── test_cancellation.py
│   ├── test_lifecycle.py
│   └── test_resources.py
├── integration/
│   ├── test_concurrent_execution.py
│   ├── test_task_redirection.py
│   └── test_fault_isolation.py
└── property/
    ├── test_scheduler_invariants.py
    └── test_cancellation_races.py
```

## **16. Testing and acceptance criteria**

This component should be thoroughly tested using simulated executors before we connect real AI agents.

| Test                                              | Expected result                                               |
| ------------------------------------------------- | ------------------------------------------------------------- |
| Execute three five-second asynchronous test tasks | All overlap and finish in approximately five seconds          |
| Submit a fourth assignment                        | It waits until a worker is available                          |
| Cancel one assignment                             | Unrelated assignments continue                                |
| Modify an active assignment                       | Obsolete results cannot overwrite revised results             |
| Simulate a worker exception                       | Orchestrator remains operational                              |
| Submit duplicate commands                         | No duplicate consequential execution                          |
| Submit conflicting file operations                | Conflict is prevented or safely handled                       |
| Exceed task timeout                               | Affected assignment is terminated or marked interrupted       |
| Disconnect conversational model                   | Background assignments continue                               |
| Restart application unexpectedly                  | Previous records are recovered without blindly repeating work |
| Complete three assignments simultaneously         | All results remain independently associated                   |

### **Property-based testing invariants**

| ID         | Property                                                         |
| ---------- | ---------------------------------------------------------------- |
| ORC-INV-01 | Active execution never exceeds the concurrency limit.            |
| ORC-INV-02 | Cancellation never affects unrelated assignments.                |
| ORC-INV-03 | Obsolete execution attempts cannot overwrite current results.    |
| ORC-INV-04 | Invalid lifecycle transitions are rejected.                      |
| ORC-INV-05 | Every completed assignment has an associated execution result.   |
| ORC-INV-06 | Dependent assignments cannot execute before their prerequisites. |
| ORC-INV-07 | Revoked permissions prevent further protected operations.        |
| ORC-INV-08 | Every accepted assignment remains accounted for.                 |

These are particularly suitable for Kiro's spec-driven testing workflow.

## **17. Alternative Angles — Orchestration architecture**

| Approach                     | Advantages                                      | Disadvantages                           | Best Suited When                       |
| ---------------------------- | ----------------------------------------------- | --------------------------------------- | -------------------------------------- |
| Native AsyncIO orchestration | Lightweight, controllable, minimal dependencies | Requires custom lifecycle management    | **Voi MVP — recommended**              |
| LangGraph                    | Sophisticated agent workflows                   | Additional abstractions and complexity  | Complex reasoning workflows            |
| Celery                       | Distributed task execution                      | Requires additional infrastructure      | Multi-machine systems                  |
| Temporal                     | Durable workflow execution and recovery         | Disproportionate infrastructure for MVP | Production-grade distributed workflows |

Native AsyncIO remains the most appropriate choice. Voi requires reliable local orchestration, not distributed computing infrastructure.

## **18. Implementation priority**

| Priority | Capability                          |
| -------- | ----------------------------------- |
| P0       | Task submission                     |
| P0       | Concurrent execution                |
| P0       | Task lifecycle management           |
| P0       | Status retrieval                    |
| P0       | Cancellation                        |
| P0       | Safe task redirection               |
| P0       | Fault isolation                     |
| P0       | Resource limits                     |
| P1       | Dynamic priority management         |
| P1       | Automatic retries                   |
| P1       | Task dependencies                   |
| P2       | Pause and resume                    |
| P2       | Autonomous task decomposition       |
| P2       | Collaborative multi-agent execution |

## **Low-Level Design Progress**

| Component                                        | Status   |
| ------------------------------------------------ | -------- |
| 1. Core domain models, commands and events       | Defined  |
| 2. Task Orchestrator and Scheduler               | Defined  |
| **3. Audio Manager and Wake-Word Detection**     | **Next** |
| 4. Realtime Voice Session                        | Pending  |
| 5. Conversation Controller                       | Pending  |
| 6. Execution Gateway and Tool Registry           | Pending  |
| 7. Agent Manager and Claude Code Adapter         | Pending  |
| 8. macOS Context Manager                         | Pending  |
| 9. State Store and Memory                        | Pending  |
| 10. Permission Engine                            | Pending  |
| 11. Notification Manager                         | Pending  |
| 12. Process Supervisor and Application Lifecycle | Pending  |

**Architectural decisions introduced in this component:** bounded priority scheduling, controlled restart as the default task-redirection strategy, serialised state transitions and cooperative cancellation with process-termination escalation.

These remain design specifications, not tested implementations. External agent cancellation, resource containment and safe modification of active assignments require particular attention during feasibility testing.

Next, we will design the **Audio Manager and Wake-Word Detection subsystem**, including microphone streaming, audio buffering, voice activity detection, echo cancellation, interruption handling and the transition between standby and active conversation.

### **Vocabulary of Note**

| Term                     | Meaning                                                    | Example                                                           |
| ------------------------ | ---------------------------------------------------------- | ----------------------------------------------------------------- |
| Preemption               | Interrupting existing work to prioritise another operation | "We will defer automatic task preemption."                        |
| Race condition           | A failure arising from the timing of concurrent operations | "Serialised state transitions prevent lifecycle race conditions." |
| Cooperative cancellation | Allowing an operation to stop at a safe execution boundary | "Research workers support cooperative cancellation."              |
| Atomic                   | Occurring as one indivisible operation                     | "Task state changes require atomic database transactions."        |
