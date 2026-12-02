# **Voi — Low-Level System Design (LLD)**

**Component 12 of 12: Process Supervisor and Application Lifecycle**

Component 11 — Notification Manager — is accepted for our working design.

This is the final component of Voi's low-level system design.

The Process Supervisor transforms Voi from a collection of independent software components into a continuously available desktop assistant. It manages startup, background operation, subprocesses, configuration, graceful shutdown and recovery.

Voi should function as an operating-system companion rather than an application the user must continually open and manage.

## **1. Design objectives**

| Objective           | Engineering requirement                                           |
| ------------------- | ----------------------------------------------------------------- |
| Availability        | Remain operational in the background.                             |
| Fault isolation     | Prevent individual component failures from crashing Voi.          |
| Process ownership   | Track and control processes launched by Voi.                      |
| Recoverability      | Recover safely from unexpected termination.                       |
| Resource management | Release audio, network and computational resources appropriately. |
| Administrability    | Support complete terminal-based management.                       |
| Portability         | Isolate macOS-specific implementation details.                    |
| Simplicity          | Avoid unnecessary infrastructure and graphical interfaces.        |

## **2. Internal architecture**

\#chatgpt-mermaid-\_r_40v\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_40v\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_40v\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_40v\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_40v\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_40v\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_40v\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_40v\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_40v\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_40v\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_40v\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_40v\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_40v\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_40v\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_40v\_ p{margin:0;}#chatgpt-mermaid-\_r_40v\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_40v\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_40v\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_40v\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_40v\_ .label text,#chatgpt-mermaid-\_r_40v\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_40v\_ .node rect,#chatgpt-mermaid-\_r_40v\_ .node circle,#chatgpt-mermaid-\_r_40v\_ .node ellipse,#chatgpt-mermaid-\_r_40v\_ .node polygon,#chatgpt-mermaid-\_r_40v\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_40v\_ .rough-node .label text,#chatgpt-mermaid-\_r_40v\_ .node .label text,#chatgpt-mermaid-\_r_40v\_ .image-shape .label,#chatgpt-mermaid-\_r_40v\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_40v\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_40v\_ .rough-node .label,#chatgpt-mermaid-\_r_40v\_ .node .label,#chatgpt-mermaid-\_r_40v\_ .image-shape .label,#chatgpt-mermaid-\_r_40v\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_40v\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_40v\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_40v\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_40v\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_40v\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_40v\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_40v\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_40v\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_40v\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_40v\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_40v\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_40v\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_40v\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_40v\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_40v\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_40v\_ .icon-shape,#chatgpt-mermaid-\_r_40v\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_40v\_ .icon-shape p,#chatgpt-mermaid-\_r_40v\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_40v\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_40v\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_40v\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_40v\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_40v\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_40v\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_40v\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_40v\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_40v\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_40v\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_40v\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_40v\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_40v\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_40v\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_40v\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_40v\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_40v\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_40v\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_40v\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_40v\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_40v\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_40v\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_40v\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_40v\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_40v\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_40v\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_40v\_ .node rect,#chatgpt-mermaid-\_r_40v\_ .node circle,#chatgpt-mermaid-\_r_40v\_ .node ellipse,#chatgpt-mermaid-\_r_40v\_ .node polygon,#chatgpt-mermaid-\_r_40v\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_40v\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_40v\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_40v\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_40v\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_40v\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Terminal CLIVoi DaemonApplication SupervisorAudio ManagerRealtime Voice SessionTask OrchestratorNotification ManagerProcess SupervisorState StoreClaude WorkerResearch WorkerTerminal ProcessesmacOS launchd - optionalUnix socket

| Component              | Responsibility                             |
| ---------------------- | ------------------------------------------ |
| Application Supervisor | Coordinate component startup and shutdown. |
| Process Supervisor     | Manage external execution lifecycles.      |
| Daemon                 | Host Voi's continuously running services.  |
| IPC Server             | Accept local administrative commands.      |
| Configuration Manager  | Load and validate application settings.    |
| Health Monitor         | Detect component failures.                 |
| Recovery Manager       | Reconcile interrupted execution.           |
| CLI                    | Provide terminal-based administration.     |

Voi will not require a browser interface, desktop chat window, dashboard or separate server application.

## **3. Application execution model**

Voi will operate as a single, long-running Python application with independently managed worker processes.

| Component              | Execution environment                       |
| ---------------------- | ------------------------------------------- |
| Application Supervisor | Main Python process                         |
| Audio Manager          | Main process with dedicated audio callbacks |
| Realtime Voice Session | Asynchronous services                       |
| Task Orchestrator      | Asynchronous services                       |
| State Store            | Coordinated database access                 |
| Notification Manager   | Asynchronous service                        |
| Claude Code            | Independent worker process                  |
| Terminal commands      | Managed subprocesses                        |
| Native macOS helper    | Separate process, if required               |
| CLI                    | Short-lived administrative process          |

This preserves our modular monolith architecture while isolating external workloads that could otherwise destabilise Voi.

## **4. Application lifecycle**

\#chatgpt-mermaid-\_r_41s\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_41s\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_41s\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_41s\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_41s\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_41s\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_41s\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_41s\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_41s\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_41s\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_41s\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_41s\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_41s\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_41s\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_41s\_ p{margin:0;}#chatgpt-mermaid-\_r_41s\_ defs [id$="-barbEnd"]{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_41s\_ g.stateGroup text{fill:rgb(83, 154, 248);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_41s\_ g.stateGroup text{fill:rgb(13, 13, 13);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_41s\_ g.stateGroup .state-title{font-weight:bolder;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_41s\_ g.stateGroup rect{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_41s\_ g.stateGroup line{stroke:rgb(143, 143, 143);stroke-width:1;}#chatgpt-mermaid-\_r_41s\_ .transition{stroke:rgb(143, 143, 143);stroke-width:1;fill:none;}#chatgpt-mermaid-\_r_41s\_ .stateGroup .composit{fill:transparent;border-bottom:1px;}#chatgpt-mermaid-\_r_41s\_ .stateGroup .alt-composit{fill:#e0e0e0;border-bottom:1px;}#chatgpt-mermaid-\_r_41s\_ .state-note{stroke:rgb(107, 198, 127);fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_41s\_ .state-note text{fill:rgb(13, 13, 13);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_41s\_ .stateLabel .box{stroke:none;stroke-width:0;fill:rgb(222, 234, 251);opacity:0.5;}#chatgpt-mermaid-\_r_41s\_ .edgeLabel .label rect{fill:rgb(222, 234, 251);opacity:0.5;}#chatgpt-mermaid-\_r_41s\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_41s\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_41s\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_41s\_ .edgeLabel .label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_41s\_ .label div .edgeLabel{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_41s\_ .stateLabel text{fill:rgb(13, 13, 13);font-size:10px;font-weight:bold;}#chatgpt-mermaid-\_r_41s\_ .node circle.state-start{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_41s\_ .node .fork-join{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_41s\_ .node circle.state-end{fill:rgb(83, 154, 248);stroke:transparent;stroke-width:1.5;}#chatgpt-mermaid-\_r_41s\_ .end-state-inner{fill:transparent;stroke-width:1.5;}#chatgpt-mermaid-\_r_41s\_ .node rect{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_41s\_ .node polygon{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_41s\_ [id$="-barbEnd"]{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_41s\_ .statediagram-cluster rect{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_41s\_ .cluster-label,#chatgpt-mermaid-\_r_41s\_ .nodeLabel{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_41s\_ .statediagram-cluster rect.outer{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_41s\_ .statediagram-state .divider{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_41s\_ .statediagram-state .title-state{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_41s\_ .statediagram-cluster.statediagram-cluster .inner{fill:transparent;}#chatgpt-mermaid-\_r_41s\_ .statediagram-cluster.statediagram-cluster-alt .inner{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_41s\_ .statediagram-cluster .inner{rx:0;ry:0;}#chatgpt-mermaid-\_r_41s\_ .statediagram-state rect.basic{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_41s\_ .statediagram-state rect.divider{stroke-dasharray:10,10;fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_41s\_ .note-edge{stroke-dasharray:5;}#chatgpt-mermaid-\_r_41s\_ .statediagram-note rect{fill:rgb(243, 243, 243);stroke:rgb(107, 198, 127);stroke-width:1px;rx:0;ry:0;}#chatgpt-mermaid-\_r_41s\_ .statediagram-note rect{fill:rgb(243, 243, 243);stroke:rgb(107, 198, 127);stroke-width:1px;rx:0;ry:0;}#chatgpt-mermaid-\_r_41s\_ .statediagram-note text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_41s\_ .statediagram-note .nodeLabel{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_41s\_ .statediagram .edgeLabel{color:red;}#chatgpt-mermaid-\_r_41s\_ [id$="-dependencyStart"],#chatgpt-mermaid-\_r_41s\_ [id$="-dependencyEnd"]{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);stroke-width:1;}#chatgpt-mermaid-\_r_41s\_ .statediagramTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_41s\_ [data-look="neo"].statediagram-cluster rect{fill:rgb(222, 234, 251);stroke:url(#chatgpt-mermaid-\_r_41s\_-gradient);stroke-width:1;}#chatgpt-mermaid-\_r_41s\_ [data-look="neo"].statediagram-cluster rect.outer{rx:5px;ry:5px;filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_41s\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_41s\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_41s\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_41s\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_41s\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_41s\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_41s\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_41s\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_41s\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_41s\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_41s\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_41s\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_41s\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_41s\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_41s\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_41s\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_41s\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_41s\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}StoppedStartingInitialisingReadyFailedDegradedShuttingDownLockdown

| State           | Meaning                                      |
| --------------- | -------------------------------------------- |
| `STOPPED`       | Voi is not operating                         |
| `STARTING`      | Application process has launched             |
| `INITIALISING`  | Dependencies and services are being prepared |
| `READY`         | Core capabilities are operational            |
| `DEGRADED`      | Some capabilities are unavailable            |
| `LOCKDOWN`      | Emergency restrictions are active            |
| `SHUTTING_DOWN` | Resources are being released                 |
| `FAILED`        | Essential initialisation failed              |

Degraded operation is particularly important.

If Gemini becomes unavailable, Voi should retain its assignment management capabilities. If screenshot permissions are denied, ordinary conversation should remain available.

A failure in one subsystem should not unnecessarily disable the entire application.

## **5. Startup sequence**

\#chatgpt-mermaid-\_r_42f\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_42f\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_42f\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_42f\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_42f\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_42f\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_42f\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_42f\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_42f\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_42f\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_42f\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_42f\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_42f\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_42f\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_42f\_ p{margin:0;}#chatgpt-mermaid-\_r_42f\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_42f\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_42f\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_42f\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_42f\_ .label text,#chatgpt-mermaid-\_r_42f\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_42f\_ .node rect,#chatgpt-mermaid-\_r_42f\_ .node circle,#chatgpt-mermaid-\_r_42f\_ .node ellipse,#chatgpt-mermaid-\_r_42f\_ .node polygon,#chatgpt-mermaid-\_r_42f\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_42f\_ .rough-node .label text,#chatgpt-mermaid-\_r_42f\_ .node .label text,#chatgpt-mermaid-\_r_42f\_ .image-shape .label,#chatgpt-mermaid-\_r_42f\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_42f\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_42f\_ .rough-node .label,#chatgpt-mermaid-\_r_42f\_ .node .label,#chatgpt-mermaid-\_r_42f\_ .image-shape .label,#chatgpt-mermaid-\_r_42f\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_42f\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_42f\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_42f\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_42f\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_42f\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_42f\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_42f\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_42f\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_42f\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_42f\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_42f\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_42f\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_42f\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_42f\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_42f\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_42f\_ .icon-shape,#chatgpt-mermaid-\_r_42f\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_42f\_ .icon-shape p,#chatgpt-mermaid-\_r_42f\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_42f\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_42f\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_42f\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_42f\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_42f\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_42f\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_42f\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_42f\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_42f\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_42f\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_42f\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_42f\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_42f\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_42f\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_42f\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_42f\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_42f\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_42f\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_42f\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_42f\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_42f\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_42f\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_42f\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_42f\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_42f\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_42f\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_42f\_ .node rect,#chatgpt-mermaid-\_r_42f\_ .node circle,#chatgpt-mermaid-\_r_42f\_ .node ellipse,#chatgpt-mermaid-\_r_42f\_ .node polygon,#chatgpt-mermaid-\_r_42f\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_42f\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_42f\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_42f\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_42f\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_42f\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Start VoiAcquire single-instance lockLoad configurationInitialise loggingInitialise SQLiteApply database migrationsInitialise Permission EngineReconcile previous executionRegister tools and agentsStart Task OrchestratorStart local IPC serverInitialise NotificationManagerInitialise Audio ManagerActivate wake-worddetectionVoi ready

### **Dependency failure policy**

| Dependency                    | Failure response             |
| ----------------------------- | ---------------------------- |
| Invalid configuration         | Reject startup               |
| Database unavailable          | Reject operational startup   |
| Permission Engine unavailable | Reject operational startup   |
| Gemini unavailable            | Degraded operation           |
| Claude unavailable            | Disable Claude assignments   |
| Microphone unavailable        | Terminal-only administration |
| Screen capture unavailable    | Disable visual context       |
| Research provider unavailable | Disable web research         |

Voi must fail closed when essential security or state-management components are unavailable.

## **6. Process Supervisor**

Every external process launched by Voi must have an associated ownership record.

```
class ManagedProcess(BaseModel):    id: UUID    task_id: UUID    attempt_id: UUID    pid: int    process_group_id: int    process_start_identity: str    executable: str    working_directory: str    started_at: datetime    timeout_seconds: int    exit_code: int | None = None    terminated_at: datetime | None = None
```

The supervisor should maintain an in-memory registry of live process handles, supplemented by persistent execution metadata for recovery.

### **Process creation**

Python's asynchronous subprocess interface supports launching external executables without constructing shell commands.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.python.org&sz=32)

Python 3.12.16 documentation

```
process = await asyncio.create_subprocess_exec(    executable,    *arguments,    cwd=approved_workspace,    env=restricted_environment,    stdout=asyncio.subprocess.PIPE,    stderr=asyncio.subprocess.PIPE,    stdin=asyncio.subprocess.DEVNULL,    start_new_session=True,)
```

Creating a new process session allows Voi to manage ordinary descendant processes through their process group.

Both output streams must be consumed concurrently to prevent subprocesses from blocking when their output buffers become full.

## **7. Process termination**

When the user cancels an assignment, Voi should terminate its managed execution without affecting unrelated processes.

\#chatgpt-mermaid-\_r_43e\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_43e\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_43e\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_43e\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_43e\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_43e\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_43e\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_43e\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_43e\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_43e\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_43e\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_43e\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_43e\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_43e\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_43e\_ p{margin:0;}#chatgpt-mermaid-\_r_43e\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_43e\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_43e\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_43e\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_43e\_ .label text,#chatgpt-mermaid-\_r_43e\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_43e\_ .node rect,#chatgpt-mermaid-\_r_43e\_ .node circle,#chatgpt-mermaid-\_r_43e\_ .node ellipse,#chatgpt-mermaid-\_r_43e\_ .node polygon,#chatgpt-mermaid-\_r_43e\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_43e\_ .rough-node .label text,#chatgpt-mermaid-\_r_43e\_ .node .label text,#chatgpt-mermaid-\_r_43e\_ .image-shape .label,#chatgpt-mermaid-\_r_43e\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_43e\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_43e\_ .rough-node .label,#chatgpt-mermaid-\_r_43e\_ .node .label,#chatgpt-mermaid-\_r_43e\_ .image-shape .label,#chatgpt-mermaid-\_r_43e\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_43e\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_43e\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_43e\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_43e\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_43e\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_43e\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_43e\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_43e\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_43e\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_43e\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_43e\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_43e\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_43e\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_43e\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_43e\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_43e\_ .icon-shape,#chatgpt-mermaid-\_r_43e\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_43e\_ .icon-shape p,#chatgpt-mermaid-\_r_43e\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_43e\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_43e\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_43e\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_43e\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_43e\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_43e\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_43e\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_43e\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_43e\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_43e\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_43e\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_43e\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_43e\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_43e\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_43e\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_43e\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_43e\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_43e\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_43e\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_43e\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_43e\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_43e\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_43e\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_43e\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_43e\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_43e\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_43e\_ .node rect,#chatgpt-mermaid-\_r_43e\_ .node circle,#chatgpt-mermaid-\_r_43e\_ .node ellipse,#chatgpt-mermaid-\_r_43e\_ .node polygon,#chatgpt-mermaid-\_r_43e\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_43e\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_43e\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_43e\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_43e\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_43e\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Cancellation requestedIdentify owned executionRequest cooperativeinterruptionExecution stopped?Verify terminationSend SIGTERMExecution stopped?Send SIGKILLTermination verified?Report cancellationReport unresolved executionYesNoYesNoYesNo

| Stage                    | Proposed grace period              |
| ------------------------ | ---------------------------------- |
| Cooperative interruption | 5 seconds                          |
| Graceful termination     | 2 seconds                          |
| Forced termination       | Immediate escalation               |
| Verification             | Bounded, with uncertainty reported |

Process groups are a lifecycle-management mechanism, not a security sandbox. Descendant processes that deliberately create separate sessions may escape ordinary process-group termination.

This remains a feasibility and containment issue that must be tested before unrestricted workloads are supported.

## **8. Fault supervision**

Each major subsystem should have an independent failure policy.

| Component            | Recovery strategy                           |
| -------------------- | ------------------------------------------- |
| Voice Session        | Bounded reconnection                        |
| Audio Manager        | Device reinitialisation                     |
| Agent Worker         | Record failure; retry only if safe          |
| Research Worker      | Bounded retry for transient errors          |
| Notification Manager | Restart and reconcile pending notifications |
| State Store          | Suspend protected operations                |
| Permission Engine    | Activate execution lockdown                 |
| IPC Server           | Attempt controlled restart                  |

A worker exception must not propagate into unrelated workers.

Care is required when using `asyncio.TaskGroup`, because an unhandled exception can cancel sibling tasks. Independent services should have explicit supervision boundaries.

Repeated crashes should eventually disable the affected service rather than create an infinite restart loop.

## **9. Local interprocess communication**

Voi's CLI will communicate with the running application through a Unix domain socket.

OrchestratorIPC ServerVoi CLITerminalOrchestratorIPC ServerVoi CLITerminal#chatgpt-mermaid-\_r_441\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_441\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_441\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_441\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_441\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_441\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_441\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_441\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_441\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_441\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_441\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_441\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_441\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_441\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_441\_ p{margin:0;}#chatgpt-mermaid-\_r_441\_ .actor{stroke:rgb(83, 154, 248);fill:rgb(222, 234, 251);stroke-width:1;}#chatgpt-mermaid-\_r_441\_ rect.actor.outer-path[data-look="neo"]{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_441\_ rect.note[data-look="neo"]{stroke:rgb(107, 198, 127);fill:rgb(243, 243, 243);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_441\_ text.actor>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_441\_ .actor-line{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_441\_ .innerArc{stroke-width:1.5;stroke-dasharray:none;}#chatgpt-mermaid-\_r_441\_ .messageLine0{stroke-width:1.5;stroke-dasharray:none;stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_441\_ .messageLine1{stroke-width:1.5;stroke-dasharray:2,2;stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_441\_ [id$="-arrowhead"] path{fill:rgb(97, 97, 97);stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_441\_ .sequenceNumber{fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_441\_ [id$="-sequencenumber"]{fill:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_441\_ [id$="-crosshead"] path{fill:rgb(97, 97, 97);stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_441\_ .messageText{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_441\_ .labelBox{stroke:rgba(0, 0, 0, 0.1);fill:rgb(252, 252, 252);filter:none;}#chatgpt-mermaid-\_r_441\_ .labelText,#chatgpt-mermaid-\_r_441\_ .labelText>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_441\_ .loopText,#chatgpt-mermaid-\_r_441\_ .loopText>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_441\_ .sectionTitle,#chatgpt-mermaid-\_r_441\_ .sectionTitle>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_441\_ .loopLine{stroke-width:2px;stroke-dasharray:2,2;stroke:rgba(0, 0, 0, 0.1);fill:rgba(0, 0, 0, 0.1);}#chatgpt-mermaid-\_r_441\_ .note{stroke:rgb(107, 198, 127);fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_441\_ .noteText,#chatgpt-mermaid-\_r_441\_ .noteText>tspan{fill:rgb(13, 13, 13);stroke:none;font-weight:normal;}#chatgpt-mermaid-\_r_441\_ .activation0{fill:rgb(243, 243, 243);stroke:hsl(0, 0%, 85.2941176471%);}#chatgpt-mermaid-\_r_441\_ .activation1{fill:rgb(243, 243, 243);stroke:hsl(0, 0%, 85.2941176471%);}#chatgpt-mermaid-\_r_441\_ .activation2{fill:rgb(243, 243, 243);stroke:hsl(0, 0%, 85.2941176471%);}#chatgpt-mermaid-\_r_441\_ .actorPopupMenu{position:absolute;}#chatgpt-mermaid-\_r_441\_ .actorPopupMenuPanel{position:absolute;fill:rgb(222, 234, 251);box-shadow:0px 8px 16px 0px rgba(0,0,0,0.2);filter:drop-shadow(3px 5px 2px rgb(0 0 0 / 0.4));}#chatgpt-mermaid-\_r_441\_ .actor-man circle,#chatgpt-mermaid-\_r_441\_ line{fill:rgb(222, 234, 251);stroke-width:2px;}#chatgpt-mermaid-\_r_441\_ g rect.rect{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_441\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_441\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_441\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_441\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_441\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_441\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_441\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_441\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_441\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_441\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_441\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_441\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_441\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_441\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_441\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_441\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_441\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_441\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}voi taskslist_tasks requestValidate identity and requestRetrieve assignmentsAuthoritative task recordsStructured responseDisplay assignments

### **IPC specification**

| Parameter            | Selection                                                                 |
| -------------------- | ------------------------------------------------------------------------- |
| Transport            | Unix domain socket                                                        |
| Message encoding     | UTF-8 JSON                                                                |
| Message framing      | Length-prefixed                                                           |
| Remote connections   | Disabled                                                                  |
| Request validation   | Pydantic                                                                  |
| Access control       | Private socket directory, filesystem permissions and peer identity checks |
| Socket permissions   | `0600`                                                                    |
| Maximum request size | 64 KiB, initially                                                         |
| Protocol version     | Version 1                                                                 |

### **Example request**

```
{
  "version": 1,
  "request_id": "req_001",
  "command": "list_tasks",
  "arguments": {
    "status": "running"
  }
}
```

Both terminal and voice commands must pass through the same authoritative application control layer.

Local IPC access does not establish protection against every malicious process already running under the user's account.

## **10. Terminal interface**

The CLI will serve as Voi's administrative interface, not its primary conversational interface.

**Technology:** Typer.

| Command                  | Responsibility                        |
| ------------------------ | ------------------------------------- |
| `voi start`              | Start background operation            |
| `voi start --foreground` | Run interactively for debugging       |
| `voi stop`               | Gracefully terminate Voi              |
| `voi restart`            | Controlled application restart        |
| `voi status`             | Retrieve application health           |
| `voi doctor`             | Validate dependencies and permissions |
| `voi tasks`              | List assignments                      |
| `voi task show ID`       | Inspect an assignment                 |
| `voi task cancel ID`     | Cancel an assignment                  |
| `voi cancel-all`         | Cancel all managed assignments        |
| `voi mute`               | Disable microphone capture            |
| `voi unmute`             | Restore microphone capture            |
| `voi emergency-stop`     | Activate emergency lockdown           |
| `voi permissions`        | Inspect authorisation scopes          |
| `voi logs`               | Inspect application logs              |
| `voi config`             | Manage settings                       |
| `voi version`            | Display installed version             |

### **Illustrative application status**

```
$ voi status

VOI v0.1.0
────────────────────────────────────
Application       READY
Uptime            42m 18s

Microphone        Standby
Wake word         Listening
Voice provider    Disconnected (idle)

Active tasks      3 / 3
Queued tasks      0
Claude agents     1
Research agents   1
Managed processes 1

Notification mode Normal
Security          Active
────────────────────────────────────
```

This is purely administrative output. Voi's principal experience remains voice-native.

## **11. Health monitoring**

The supervisor should maintain a lightweight internal health registry.

| Subsystem     | Health indicators                   |
| ------------- | ----------------------------------- |
| Audio         | Device availability, dropped frames |
| Voice         | Connection state, response latency  |
| Orchestrator  | Active workers, queued tasks        |
| Agents        | Worker liveness, execution duration |
| Database      | Connectivity, transaction errors    |
| Notifications | Pending messages, delivery failures |
| Security      | Enforcement availability            |
| IPC           | Local request availability          |

Health monitoring should rely primarily on actual events and service state rather than constant expensive polling.

## **12. Configuration management**

Voi's non-sensitive settings will reside in a local TOML configuration file.

```
[application]
name = "Voi"
environment = "production"

[voice]
provider = "gemini"
inactivity_timeout_seconds = 30

[audio]
wake_word = "Hey Voi"
wake_word_sensitivity = 0.5
input_device = "default"
output_device = "default"

[orchestration]
max_concurrent_tasks = 3
max_queued_tasks = 50
default_timeout_seconds = 1800

[agents.claude]
enabled = true
max_concurrent_sessions = 2
max_turns = 25

[notifications]
mode = "normal"
consolidation_window_seconds = 5

[security]
allow_arbitrary_shell = false
allow_privileged_operations = false

[logging]
level = "INFO"
retention_days = 30
```

Provider model identifiers must also be configurable.

API credentials remain in macOS Keychain and should never appear in the configuration file.

## **13. Background operation and macOS integration**

There are several possible mechanisms for keeping Voi operational.

### **Alternative Angles — Application hosting**

| Approach                        | Advantages                                                | Disadvantages                                  | Best Suited When                              |
| ------------------------------- | --------------------------------------------------------- | ---------------------------------------------- | --------------------------------------------- |
| Foreground Python process       | Simple debugging and permission testing                   | Requires an active terminal process            | Initial development                           |
| Detached user process           | Lightweight background operation                          | Manual lifecycle supervision                   | **Hackathon MVP — recommended after testing** |
| macOS LaunchAgent               | Native login integration and lifecycle management         | Additional permission and packaging complexity | Product refinement                            |
| Native macOS application bundle | Professional distribution and stable application identity | Greater development overhead                   | Public release                                |

Apple distinguishes per-user LaunchAgents from system-level LaunchDaemons. Since Voi requires access to the logged-in user's desktop environment, a user-level agent is the appropriate eventual deployment mechanism.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://developer.apple.com&sz=32)

Apple Developer+1

Voi should never require root privileges.

For the hackathon, we should first validate foreground operation, then test detached execution. Automatic login startup should follow only once microphone and screen permissions work reliably under the selected hosting mechanism.

## **14. Graceful shutdown**

\#chatgpt-mermaid-\_r_456\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_456\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_456\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_456\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_456\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_456\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_456\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_456\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_456\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_456\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_456\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_456\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_456\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_456\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_456\_ p{margin:0;}#chatgpt-mermaid-\_r_456\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_456\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_456\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_456\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_456\_ .label text,#chatgpt-mermaid-\_r_456\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_456\_ .node rect,#chatgpt-mermaid-\_r_456\_ .node circle,#chatgpt-mermaid-\_r_456\_ .node ellipse,#chatgpt-mermaid-\_r_456\_ .node polygon,#chatgpt-mermaid-\_r_456\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_456\_ .rough-node .label text,#chatgpt-mermaid-\_r_456\_ .node .label text,#chatgpt-mermaid-\_r_456\_ .image-shape .label,#chatgpt-mermaid-\_r_456\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_456\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_456\_ .rough-node .label,#chatgpt-mermaid-\_r_456\_ .node .label,#chatgpt-mermaid-\_r_456\_ .image-shape .label,#chatgpt-mermaid-\_r_456\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_456\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_456\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_456\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_456\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_456\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_456\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_456\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_456\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_456\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_456\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_456\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_456\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_456\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_456\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_456\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_456\_ .icon-shape,#chatgpt-mermaid-\_r_456\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_456\_ .icon-shape p,#chatgpt-mermaid-\_r_456\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_456\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_456\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_456\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_456\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_456\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_456\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_456\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_456\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_456\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_456\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_456\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_456\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_456\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_456\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_456\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_456\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_456\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_456\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_456\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_456\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_456\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_456\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_456\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_456\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_456\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_456\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_456\_ .node rect,#chatgpt-mermaid-\_r_456\_ .node circle,#chatgpt-mermaid-\_r_456\_ .node ellipse,#chatgpt-mermaid-\_r_456\_ .node polygon,#chatgpt-mermaid-\_r_456\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_456\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_456\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_456\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_456\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_456\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Shutdown requestedReject new assignmentsStop microphone captureClose conversational sessionInterrupt active assignmentsTerminate managed workersReconcile execution statePersist final recordsClose database and IPCRelease instance lockApplication stopped

Graceful shutdown must preserve completed artifacts and unfinished workspaces.

Voi must not delete an agent's incomplete code changes merely because the application is shutting down.

If any execution remains unverified, the corresponding task must be recorded as interrupted or unresolved, not falsely marked cancelled.

## **15. Sleep, wake and unexpected termination**

| Operating-system event        | Voi behaviour                                        |
| ----------------------------- | ---------------------------------------------------- |
| Mac enters sleep              | Suspend audio and network interaction where possible |
| Mac wakes                     | Reinitialise audio and reconcile execution           |
| Network changes               | Reconnect affected providers                         |
| User logs out                 | Perform bounded shutdown                             |
| Application crashes           | Reconcile unfinished assignments on restart          |
| Unexpected worker termination | Record affected assignment failure                   |
| Another Voi instance starts   | Reject duplicate instance                            |

Background assignments are not guaranteed to continue while the Mac is asleep. Remote execution may behave differently from local execution and must be reconciled accordingly.

## **16. Packaging and installation**

The initial distribution should be a Python package managed through `uv`.

### **Proposed developer installation**

```
git clone <repository-url>
cd voi

uv sync
uv run voi doctor
uv run voi start --foreground
```

These commands describe the intended installation experience. They are not yet executable against an implemented Voi repository.

### **Distribution progression**

| Phase                | Distribution                             |
| -------------------- | ---------------------------------------- |
| Development          | Local Python environment                 |
| Hackathon submission | GitHub repository and reproducible setup |
| Early release        | Installable CLI package                  |
| Mature release       | Signed and notarised macOS application   |

We should not spend hackathon development time on elaborate installer design or graphical onboarding.

## **17. Repository structure**

```
src/voi/
├── main.py
├── config.py
├── logging.py
│
├── runtime/
│   ├── supervisor.py
│   ├── process_manager.py
│   ├── lifecycle.py
│   ├── health.py
│   ├── recovery.py
│   └── instance_lock.py
│
├── ipc/
│   ├── server.py
│   ├── client.py
│   └── protocol.py
│
└── cli/
    ├── app.py
    ├── commands.py
    └── diagnostics.py

scripts/
├── setup.sh
├── doctor.sh
└── demo.sh

tests/
├── unit/
├── integration/
│   ├── test_application_lifecycle.py
│   ├── test_process_supervision.py
│   ├── test_ipc.py
│   └── test_fault_recovery.py
└── e2e/
    └── test_golden_workflow.py
```

## **18. Testing and acceptance criteria**

| Test                              | Expected result                                |
| --------------------------------- | ---------------------------------------------- |
| Start Voi                         | Required services initialise successfully      |
| Start a second instance           | Duplicate operation prevented                  |
| Execute three assignments         | Independent execution remains stable           |
| Crash one agent                   | Voice and other assignments remain operational |
| Cancel one subprocess             | Unrelated processes remain unaffected          |
| Cancel a process with descendants | Termination verified or uncertainty reported   |
| Disconnect Gemini                 | Background work continues                      |
| Deny microphone permission        | Terminal administration remains available      |
| Restart Voi                       | Historical records recovered                   |
| Emergency stop                    | New execution prevented immediately            |
| Shut down gracefully              | Managed resources released                     |
| Operate for 60 minutes            | No unbounded resource growth                   |

These are acceptance targets, not completed test results.

## **19. Implementation priority**

| Priority | Capability                  |
| -------- | --------------------------- |
| P0       | Application Supervisor      |
| P0       | Process Supervisor          |
| P0       | Single-instance enforcement |
| P0       | Startup and shutdown        |
| P0       | Configuration management    |
| P0       | Local IPC                   |
| P0       | Administrative CLI          |
| P0       | Fault isolation             |
| P0       | Emergency controls          |
| P0       | Crash reconciliation        |
| P0       | Reproducible installation   |
| P1       | Native macOS LaunchAgent    |
| P1       | Automatic login startup     |
| P1       | Advanced health monitoring  |
| P2       | Signed macOS application    |
| P2       | Automatic updates           |

# **Low-Level System Design — Complete**

All twelve components of Voi's initial architecture have now been defined.

| Component                                        | Design status |
| ------------------------------------------------ | ------------- |
| 1. Core Domain Models, Commands and Events       | Defined       |
| 2. Task Orchestrator and Scheduler               | Defined       |
| 3. Audio Manager and Wake-Word Detection         | Defined       |
| 4. Realtime Voice Session                        | Defined       |
| 5. Conversation Controller                       | Defined       |
| 6. Execution Gateway and Tool Registry           | Defined       |
| 7. Agent Manager and Claude Code Adapter         | Defined       |
| 8. macOS Context Manager                         | Defined       |
| 9. State Store and Memory                        | Defined       |
| 10. Permission Engine                            | Defined       |
| 11. Notification Manager                         | Defined       |
| 12. Process Supervisor and Application Lifecycle | Defined       |

**Design progress: 12/12 components (100%).**

Implementation and empirical validation remain outstanding.

# **Overall Engineering Progress**

| Phase                             | Status      |
| --------------------------------- | ----------- |
| Product ideation                  | Complete    |
| Product vision                    | Complete    |
| Functional requirements           | Complete    |
| Non-functional requirements       | Complete    |
| MVP scope                         | Defined     |
| Feature expansion roadmap         | Defined     |
| Technology selection              | Provisional |
| High-level system design          | Complete    |
| Low-level system design           | Complete    |
| Specification consolidation       | Next        |
| Technical feasibility experiments | Pending     |
| Implementation                    | Pending     |
| Testing and validation            | Pending     |
| Hackathon submission              | Pending     |

# **Next Phase — Specification Consolidation**

We now have sufficient architectural detail to begin engineering work. Further speculative design would offer diminishing returns.

Our next step should be to consolidate everything into a coherent repository specification that Kiro and Claude Code can consume without contradictory requirements or unnecessarily large prompts.

## **Proposed engineering documentation**

| File                                  | Purpose                                   |
| ------------------------------------- | ----------------------------------------- |
| `README.md`                           | Product introduction and installation     |
| `docs/VISION.md`                      | Product vision and governing principles   |
| `docs/PRD.md`                         | Complete product requirements             |
| `docs/ARCHITECTURE.md`                | High-level system architecture            |
| `docs/LLD.md`                         | Consolidated low-level design             |
| `docs/SECURITY.md`                    | Security model and operational boundaries |
| `docs/ROADMAP.md`                     | MVP and ranked expansion features         |
| `docs/TESTING.md`                     | Testing strategy and acceptance criteria  |
| `docs/DEMO.md`                        | Hackathon demonstration workflow          |
| `.kiro/steering/product.md`           | Persistent product guidance               |
| `.kiro/steering/tech.md`              | Technology and engineering constraints    |
| `.kiro/steering/structure.md`         | Repository conventions                    |
| `.kiro/specs/voi-mvp/requirements.md` | Formal MVP requirements                   |
| `.kiro/specs/voi-mvp/design.md`       | Implementation design                     |
| `.kiro/specs/voi-mvp/tasks.md`        | Ordered implementation tasks              |
| `CLAUDE.md`                           | Claude Code engineering instructions      |

Before implementing the full system, we should prioritise six feasibility experiments:

| Experiment    | What must be proven                                       |
| ------------- | --------------------------------------------------------- |
| Voice         | Natural realtime conversation and barge-in                |
| Wake word     | Reliable local activation                                 |
| Claude        | Genuine programmatic execution and cancellation           |
| Concurrency   | Three assignments alongside uninterrupted conversation    |
| macOS context | Accurate application awareness and screenshot acquisition |
| Security      | Enforceable execution boundaries and process termination  |

Given the approaching hackathon deadline, I recommend developing a working vertical slice immediately after specification consolidation.

**The first engineering milestone should be:**

\#chatgpt-mermaid-\_r_45m\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_45m\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_45m\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_45m\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_45m\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_45m\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_45m\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_45m\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_45m\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_45m\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_45m\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_45m\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_45m\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_45m\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_45m\_ p{margin:0;}#chatgpt-mermaid-\_r_45m\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_45m\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_45m\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_45m\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_45m\_ .label text,#chatgpt-mermaid-\_r_45m\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_45m\_ .node rect,#chatgpt-mermaid-\_r_45m\_ .node circle,#chatgpt-mermaid-\_r_45m\_ .node ellipse,#chatgpt-mermaid-\_r_45m\_ .node polygon,#chatgpt-mermaid-\_r_45m\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_45m\_ .rough-node .label text,#chatgpt-mermaid-\_r_45m\_ .node .label text,#chatgpt-mermaid-\_r_45m\_ .image-shape .label,#chatgpt-mermaid-\_r_45m\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_45m\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_45m\_ .rough-node .label,#chatgpt-mermaid-\_r_45m\_ .node .label,#chatgpt-mermaid-\_r_45m\_ .image-shape .label,#chatgpt-mermaid-\_r_45m\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_45m\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_45m\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_45m\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_45m\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_45m\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_45m\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_45m\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_45m\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_45m\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_45m\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_45m\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_45m\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_45m\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_45m\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_45m\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_45m\_ .icon-shape,#chatgpt-mermaid-\_r_45m\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_45m\_ .icon-shape p,#chatgpt-mermaid-\_r_45m\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_45m\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_45m\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_45m\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_45m\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_45m\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_45m\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_45m\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_45m\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_45m\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_45m\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_45m\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_45m\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_45m\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_45m\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_45m\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_45m\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_45m\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_45m\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_45m\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_45m\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_45m\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_45m\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_45m\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_45m\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_45m\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_45m\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_45m\_ .node rect,#chatgpt-mermaid-\_r_45m\_ .node circle,#chatgpt-mermaid-\_r_45m\_ .node ellipse,#chatgpt-mermaid-\_r_45m\_ .node polygon,#chatgpt-mermaid-\_r_45m\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_45m\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_45m\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_45m\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_45m\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_45m\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Hey VoiVoice conversationDelegate to ClaudeIndependent executionContinue conversationCompleted artifactSpoken notification

Once this works reliably, we expand horizontally into research, contextual awareness, task redirection, security hardening and the highest-ranked enhancement features.

**Outstanding blockers:** Actual runtime API access, macOS permissions, wake-word provisioning, audio quality and agent containment remain unverified. I have also introduced provisional configuration defaults and architectural choices that must be reconciled during specification consolidation. No repository or implementation has yet been created in this phase.

The design is sufficiently developed. Our priority now shifts from architectural completeness to working software.

### **Vocabulary of Note**

| Term                 | Meaning                                                         | Example                                                               |
| -------------------- | --------------------------------------------------------------- | --------------------------------------------------------------------- |
| Vertical slice       | A working end-to-end implementation of a representative feature | "We should implement a vertical slice before expanding the system."   |
| Graceful degradation | Preserving useful functionality when a component fails          | "Voi must support graceful degradation during provider outages."      |
| Idempotent           | Safe to repeat without producing additional unintended effects  | "Administrative startup commands should be idempotent."               |
| Diminishing returns  | Progressively smaller benefits from additional effort           | "Further architectural discussion would produce diminishing returns." |

**Next: Consolidate Voi's complete engineering specification into Kiro-ready documentation and an implementation plan.**
