# **Voi — Requirements Engineering**

**Domain 4 of 8: Task Orchestration**

Domain 3 — Context and Environmental Awareness — is accepted for our working specification.

Task Orchestration is arguably the most important domain in Voi. Without it, Voi would merely be a conventional voice assistant with access to computer tools.

## **4.1. Objective**

Voi must coordinate multiple independent assignments concurrently, manage their execution throughout their lifecycles and remain available for further instructions without disrupting the user's workflow.

The user delegates objectives. Voi assumes responsibility for managing their execution.

## **4.2. Core operating principles**

| Principle              | Definition                                                               |
| ---------------------- | ------------------------------------------------------------------------ |
| Non-blocking execution | An ongoing assignment never prevents further conversation or delegation. |
| Concurrency            | Multiple assignments can progress simultaneously.                        |
| Task isolation         | Each assignment maintains its own execution context.                     |
| Fault isolation        | Failure of one assignment does not terminate others.                     |
| Dynamic control        | Assignments can be modified, cancelled or reprioritised.                 |
| Context preservation   | Assignments retain their original working context.                       |
| Resource awareness     | Voi manages computational resources and execution limits.                |
| User sovereignty       | The user retains ultimate control over every assignment.                 |

## **4.3. Functional requirements**

| ID     | Requirement                                                 | Priority    |
| ------ | ----------------------------------------------------------- | ----------- |
| ORC-01 | Create assignments from natural-language instructions       | MVP         |
| ORC-02 | Execute at least three independent assignments concurrently | MVP         |
| ORC-03 | Accept additional assignments during execution              | MVP         |
| ORC-04 | Maintain independent execution contexts                     | MVP         |
| ORC-05 | Track assignment status                                     | MVP         |
| ORC-06 | Retrieve assignment progress through voice                  | MVP         |
| ORC-07 | Cancel individual assignments                               | MVP         |
| ORC-08 | Modify ongoing assignments safely                           | MVP         |
| ORC-09 | Handle assignment failures independently                    | MVP         |
| ORC-10 | Associate results with originating assignments              | MVP         |
| ORC-11 | Notify the user of significant developments                 | MVP         |
| ORC-12 | Delegate assignments to appropriate tools and agents        | MVP         |
| ORC-13 | Prioritise assignments dynamically                          | High        |
| ORC-14 | Retry failed assignments safely                             | High        |
| ORC-15 | Establish dependencies between assignments                  | High        |
| ORC-16 | Decompose complex objectives into subtasks                  | High        |
| ORC-17 | Pause and resume supported assignments                      | High        |
| ORC-18 | Coordinate collaboration between agents                     | Enhancement |
| ORC-19 | Persist and recover assignments after a restart             | Enhancement |
| ORC-20 | Independently verify agent-generated results                | Enhancement |
| ORC-21 | Manage overarching objectives through Mission Mode          | Enhancement |

## **4.4. Assignment lifecycle**

Every assignment must have an identifiable lifecycle. Voi should always know whether work is awaiting execution, progressing, blocked, completed or unsuccessful.

\#chatgpt-mermaid-\_r_11p\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_11p\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_11p\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_11p\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_11p\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11p\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_11p\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_11p\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_11p\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_11p\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_11p\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_11p\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_11p\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_11p\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_11p\_ p{margin:0;}#chatgpt-mermaid-\_r_11p\_ defs [id$="-barbEnd"]{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_11p\_ g.stateGroup text{fill:rgb(83, 154, 248);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_11p\_ g.stateGroup text{fill:rgb(13, 13, 13);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_11p\_ g.stateGroup .state-title{font-weight:bolder;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11p\_ g.stateGroup rect{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_11p\_ g.stateGroup line{stroke:rgb(143, 143, 143);stroke-width:1;}#chatgpt-mermaid-\_r_11p\_ .transition{stroke:rgb(143, 143, 143);stroke-width:1;fill:none;}#chatgpt-mermaid-\_r_11p\_ .stateGroup .composit{fill:transparent;border-bottom:1px;}#chatgpt-mermaid-\_r_11p\_ .stateGroup .alt-composit{fill:#e0e0e0;border-bottom:1px;}#chatgpt-mermaid-\_r_11p\_ .state-note{stroke:rgb(107, 198, 127);fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_11p\_ .state-note text{fill:rgb(13, 13, 13);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_11p\_ .stateLabel .box{stroke:none;stroke-width:0;fill:rgb(222, 234, 251);opacity:0.5;}#chatgpt-mermaid-\_r_11p\_ .edgeLabel .label rect{fill:rgb(222, 234, 251);opacity:0.5;}#chatgpt-mermaid-\_r_11p\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_11p\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_11p\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_11p\_ .edgeLabel .label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11p\_ .label div .edgeLabel{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11p\_ .stateLabel text{fill:rgb(13, 13, 13);font-size:10px;font-weight:bold;}#chatgpt-mermaid-\_r_11p\_ .node circle.state-start{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_11p\_ .node .fork-join{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_11p\_ .node circle.state-end{fill:rgb(83, 154, 248);stroke:transparent;stroke-width:1.5;}#chatgpt-mermaid-\_r_11p\_ .end-state-inner{fill:transparent;stroke-width:1.5;}#chatgpt-mermaid-\_r_11p\_ .node rect{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_11p\_ .node polygon{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_11p\_ [id$="-barbEnd"]{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_11p\_ .statediagram-cluster rect{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_11p\_ .cluster-label,#chatgpt-mermaid-\_r_11p\_ .nodeLabel{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11p\_ .statediagram-cluster rect.outer{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_11p\_ .statediagram-state .divider{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_11p\_ .statediagram-state .title-state{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_11p\_ .statediagram-cluster.statediagram-cluster .inner{fill:transparent;}#chatgpt-mermaid-\_r_11p\_ .statediagram-cluster.statediagram-cluster-alt .inner{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_11p\_ .statediagram-cluster .inner{rx:0;ry:0;}#chatgpt-mermaid-\_r_11p\_ .statediagram-state rect.basic{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_11p\_ .statediagram-state rect.divider{stroke-dasharray:10,10;fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_11p\_ .note-edge{stroke-dasharray:5;}#chatgpt-mermaid-\_r_11p\_ .statediagram-note rect{fill:rgb(243, 243, 243);stroke:rgb(107, 198, 127);stroke-width:1px;rx:0;ry:0;}#chatgpt-mermaid-\_r_11p\_ .statediagram-note rect{fill:rgb(243, 243, 243);stroke:rgb(107, 198, 127);stroke-width:1px;rx:0;ry:0;}#chatgpt-mermaid-\_r_11p\_ .statediagram-note text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11p\_ .statediagram-note .nodeLabel{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11p\_ .statediagram .edgeLabel{color:red;}#chatgpt-mermaid-\_r_11p\_ [id$="-dependencyStart"],#chatgpt-mermaid-\_r_11p\_ [id$="-dependencyEnd"]{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);stroke-width:1;}#chatgpt-mermaid-\_r_11p\_ .statediagramTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11p\_ [data-look="neo"].statediagram-cluster rect{fill:rgb(222, 234, 251);stroke:url(#chatgpt-mermaid-\_r_11p\_-gradient);stroke-width:1;}#chatgpt-mermaid-\_r_11p\_ [data-look="neo"].statediagram-cluster rect.outer{rx:5px;ry:5px;filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_11p\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_11p\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_11p\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_11p\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_11p\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_11p\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_11p\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_11p\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_11p\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_11p\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_11p\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_11p\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_11p\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_11p\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_11p\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_11p\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_11p\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_11p\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}QueuedRunningCompletedFailedBlockedPausedCancelledRetry

| State     | Meaning                                           |
| --------- | ------------------------------------------------- |
| Queued    | Accepted and awaiting execution.                  |
| Running   | Currently being executed.                         |
| Blocked   | Requires information, permission or a dependency. |
| Paused    | Temporarily suspended, where supported.           |
| Completed | Successfully fulfilled its objective.             |
| Failed    | Could not successfully fulfil its objective.      |
| Cancelled | Execution has been stopped.                       |

Cancellation does not necessarily reverse actions already performed. Voi must communicate any remaining effects accurately.

## **4.5. Assignment attributes**

Every assignment should conceptually contain the following information. This is a preliminary information model, not a technical database schema.

| Attribute           | Example                                    |
| ------------------- | ------------------------------------------ |
| Identity            | Task 004                                   |
| Objective           | Investigate authentication failure         |
| Description         | Identify the cause of expired token errors |
| Assigned agent      | Claude Code                                |
| Originating context | VS Code, authentication project            |
| Status              | Running                                    |
| Priority            | High                                       |
| Dependencies        | None                                       |
| Creation time       | 8:15 PM                                    |
| Constraints         | Do not modify source files                 |
| Permissions         | Read-only repository access                |
| Progress            | Reviewing token validation logic           |
| Result destination  | Project directory                          |
| Result              | Diagnostic report                          |

This allows Voi to understand assignments as persistent units of work rather than transient conversations.

## **4.6. Concurrent execution**

Consider the following interaction.

**User:** Voi, have Claude investigate the authentication issue, research alternatives to Whisper and organise my Downloads folder.

**Voi:** All three are underway.

\#chatgpt-mermaid-\_r_11q\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_11q\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_11q\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_11q\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_11q\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11q\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_11q\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_11q\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_11q\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_11q\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_11q\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_11q\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_11q\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_11q\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_11q\_ p{margin:0;}#chatgpt-mermaid-\_r_11q\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11q\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11q\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11q\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_11q\_ .label text,#chatgpt-mermaid-\_r_11q\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11q\_ .node rect,#chatgpt-mermaid-\_r_11q\_ .node circle,#chatgpt-mermaid-\_r_11q\_ .node ellipse,#chatgpt-mermaid-\_r_11q\_ .node polygon,#chatgpt-mermaid-\_r_11q\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_11q\_ .rough-node .label text,#chatgpt-mermaid-\_r_11q\_ .node .label text,#chatgpt-mermaid-\_r_11q\_ .image-shape .label,#chatgpt-mermaid-\_r_11q\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_11q\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_11q\_ .rough-node .label,#chatgpt-mermaid-\_r_11q\_ .node .label,#chatgpt-mermaid-\_r_11q\_ .image-shape .label,#chatgpt-mermaid-\_r_11q\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_11q\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_11q\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_11q\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_11q\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_11q\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_11q\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_11q\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_11q\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_11q\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_11q\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_11q\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11q\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11q\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_11q\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11q\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_11q\_ .icon-shape,#chatgpt-mermaid-\_r_11q\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_11q\_ .icon-shape p,#chatgpt-mermaid-\_r_11q\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_11q\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_11q\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_11q\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_11q\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_11q\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_11q\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_11q\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_11q\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_11q\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_11q\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_11q\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_11q\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_11q\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_11q\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_11q\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_11q\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_11q\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_11q\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_11q\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_11q\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_11q\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_11q\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_11q\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_11q\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_11q\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_11q\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_11q\_ .node rect,#chatgpt-mermaid-\_r_11q\_ .node circle,#chatgpt-mermaid-\_r_11q\_ .node ellipse,#chatgpt-mermaid-\_r_11q\_ .node polygon,#chatgpt-mermaid-\_r_11q\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_11q\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_11q\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_11q\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_11q\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_11q\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}UserVoi conversationTask orchestrationAuthentication investigationSpeech model researchFile organisationTask results

The user subsequently issues another instruction.

**User:** Actually, don't move any PDF files. And prioritise the authentication issue.

**Voi:** I've updated both assignments.

The research continues unaffected.

This is the central behaviour that distinguishes Voi from a sequential voice assistant.

## **4.7. Task modification and redirection**

Voi must support natural instructions for managing ongoing work.

| Instruction                        | Expected behaviour                       |
| ---------------------------------- | ---------------------------------------- |
| "Stop the research."               | Cancel the identified assignment.        |
| "Focus on cheaper alternatives."   | Revise the relevant objective.           |
| "Make that a priority."            | Increase execution priority.             |
| "Don't change any existing files." | Introduce an execution constraint.       |
| "Try that again."                  | Retry the appropriate failed assignment. |
| "Put that on hold."                | Pause execution where supported.         |
| "What are you working on?"         | Summarise active assignments.            |
| "Forget everything you're doing."  | Cancel all active assignments safely.    |

Where an external agent cannot accept modifications during execution, Voi should safely stop and restart the assignment with the revised instructions, or explain the limitation.

It must never falsely claim that a modification has taken effect.

## **4.8. Assignment dependencies**

This is a relatively impressive enhancement because it transforms Voi from an assistant executing isolated instructions into a system coordinating workflows.

**User:** Have Claude implement authentication. Once it's finished, run the tests, and if they pass, generate the documentation.

\#chatgpt-mermaid-\_r_11r\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_11r\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_11r\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_11r\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_11r\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11r\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_11r\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_11r\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_11r\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_11r\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_11r\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_11r\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_11r\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_11r\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_11r\_ p{margin:0;}#chatgpt-mermaid-\_r_11r\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11r\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11r\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11r\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_11r\_ .label text,#chatgpt-mermaid-\_r_11r\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11r\_ .node rect,#chatgpt-mermaid-\_r_11r\_ .node circle,#chatgpt-mermaid-\_r_11r\_ .node ellipse,#chatgpt-mermaid-\_r_11r\_ .node polygon,#chatgpt-mermaid-\_r_11r\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_11r\_ .rough-node .label text,#chatgpt-mermaid-\_r_11r\_ .node .label text,#chatgpt-mermaid-\_r_11r\_ .image-shape .label,#chatgpt-mermaid-\_r_11r\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_11r\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_11r\_ .rough-node .label,#chatgpt-mermaid-\_r_11r\_ .node .label,#chatgpt-mermaid-\_r_11r\_ .image-shape .label,#chatgpt-mermaid-\_r_11r\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_11r\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_11r\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_11r\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_11r\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_11r\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_11r\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_11r\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_11r\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_11r\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_11r\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_11r\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11r\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11r\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_11r\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_11r\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_11r\_ .icon-shape,#chatgpt-mermaid-\_r_11r\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_11r\_ .icon-shape p,#chatgpt-mermaid-\_r_11r\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_11r\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_11r\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_11r\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_11r\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_11r\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_11r\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_11r\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_11r\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_11r\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_11r\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_11r\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_11r\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_11r\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_11r\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_11r\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_11r\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_11r\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_11r\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_11r\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_11r\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_11r\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_11r\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_11r\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_11r\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_11r\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_11r\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_11r\_ .node rect,#chatgpt-mermaid-\_r_11r\_ .node circle,#chatgpt-mermaid-\_r_11r\_ .node ellipse,#chatgpt-mermaid-\_r_11r\_ .node polygon,#chatgpt-mermaid-\_r_11r\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_11r\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_11r\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_11r\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_11r\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_11r\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Implement authenticationRun testsTests pass?Generate documentationReport failure or investigateYesNo

The user should not need to manually initiate each subsequent stage.

Voi maintains the relationship between assignments and determines when dependent work can begin.

## **4.9. Intelligent delegation**

Voi should be capable of selecting the appropriate execution mechanism based on the nature of the assignment.

| Assignment                   | Potential executor           |
| ---------------------------- | ---------------------------- |
| Answer a general question    | Primary conversational model |
| Create or modify a file      | Filesystem tool              |
| Research a subject           | Research agent               |
| Implement a software feature | Coding agent                 |
| Execute automated tests      | Terminal tool                |
| Review an architecture       | Independent reasoning agent  |
| Complete a complex objective | Multiple coordinated agents  |

Voi is the coordinator, not necessarily the executor.

The distinction is important because it allows Voi to incorporate increasingly capable external agents without fundamentally changing the user's experience.

## **4.10. Communication and interruption policy**

Since our principal objective is eliminating context switching, Voi must not become a source of distraction.

| Event                   | Expected behaviour                                     |
| ----------------------- | ------------------------------------------------------ |
| Assignment accepted     | Brief verbal acknowledgement                           |
| Routine progress        | Remain silent                                          |
| Routine completion      | Record completion; notify according to user preference |
| Significant completion  | Brief spoken notification                              |
| Recoverable failure     | Attempt an authorised recovery                         |
| Unrecoverable failure   | Inform the user                                        |
| Permission required     | Request approval                                       |
| User currently speaking | Defer noncritical notification                         |
| Focus mode enabled      | Suppress nonessential notifications                    |

Voi should consolidate notifications when several assignments complete within a short period.

For example:

> The research is saved, the files are organised, and Claude has identified the authentication issue.

One interruption rather than three.

## **4.11. Edge cases**

| Scenario                                   | Expected behaviour                                     |
| ------------------------------------------ | ------------------------------------------------------ |
| Two agents attempt to modify the same file | Prevent conflicting writes or isolate their changes.   |
| User cancels a running assignment          | Stop execution and prevent further authorised actions. |
| External agent becomes unresponsive        | Detect the failure and report or recover.              |
| An assignment exceeds its execution limit  | Suspend or terminate it safely.                        |
| User provides contradictory instructions   | Clarify or apply the latest instruction where safe.    |
| Dependent assignment fails                 | Prevent invalid downstream execution.                  |
| Too many assignments are active            | Queue additional work.                                 |
| Assignment reference is ambiguous          | Request clarification.                                 |
| Network connection fails                   | Handle affected assignments without crashing Voi.      |
| An agent exceeds its permissions           | Block the unauthorised operation.                      |

## **4.12. Acceptance criteria**

Domain 4 is complete when the following tests pass.

| Test                                   | Expected result                                 |
| -------------------------------------- | ----------------------------------------------- |
| Delegate three independent assignments | All three progress concurrently.                |
| Issue a fourth instruction             | Voi remains responsive.                         |
| Cancel one assignment                  | Other assignments remain unaffected.            |
| Modify an assignment                   | Revised instructions are safely applied.        |
| Simulate an agent failure              | Remaining agents continue execution.            |
| Request a status report                | Voi accurately describes each assignment.       |
| Switch active applications             | Assignments retain their originating contexts.  |
| Complete multiple assignments          | Results are correctly associated and delivered. |
| Attempt conflicting file operations    | Conflicts are prevented or safely resolved.     |
| Attempt an unauthorised operation      | The operation is blocked.                       |

## **4.13. Product decision — Degree of orchestration intelligence**

The fundamental question is how much responsibility Voi should assume when coordinating work.

### **Alternative Angles**

| Approach                         | Advantages                                                   | Disadvantages                      | Best Suited When          |
| -------------------------------- | ------------------------------------------------------------ | ---------------------------------- | ------------------------- |
| Direct delegation                | Predictable and easy to implement                            | User must specify every assignment | Basic MVP                 |
| Intelligent orchestration        | Automatically selects agents and coordinates work            | Moderate planning complexity       | **Voi MVP — recommended** |
| Autonomous orchestration         | Independently decomposes objectives and manages dependencies | Greater unpredictability           | Advanced release          |
| Collaborative multi-agent system | Agents communicate, critique and coordinate with one another | High complexity                    | Mission Mode              |

My recommendation is **intelligent orchestration**, with autonomous orchestration introduced incrementally.

If you say:

> Voi, investigate why my application is slow.

Voi should determine the appropriate tools and agent to use rather than asking you to select them.

Eventually, it should be able to independently commission a code review, examine performance logs, run benchmarks and consolidate the findings into a single conclusion.

For the MVP, however, reliable delegation and concurrency take precedence over sophisticated autonomous planning.

**Proposed decision:** Voi employs intelligent, concurrent task orchestration with independent assignment contexts, dynamic task management, fault isolation and selective spoken notifications.

The three-task concurrency requirement is our proposed minimum, not a permanent system limit. We have deliberately left the concurrency architecture, scheduling algorithms, agent protocols and persistence mechanisms undecided until system design.

Upon approval, we proceed to **Domain 5 — Execution and Tool Integration**, where we establish what Voi can actually do on the computer and how it extends its capabilities through external tools and agents.

### **Vocabulary of Note**

| Term          | Meaning                                           | Example                                                    |
| ------------- | ------------------------------------------------- | ---------------------------------------------------------- |
| Lifecycle     | The stages through which something progresses     | "Every assignment has an independently managed lifecycle." |
| Delegation    | Assigning responsibility to another entity        | "Voi handles intelligent delegation."                      |
| Decomposition | Dividing a complex objective into smaller tasks   | "Task decomposition enables sophisticated workflows."      |
| Consolidation | Combining separate elements into a unified result | "Notification consolidation reduces interruptions."        |
