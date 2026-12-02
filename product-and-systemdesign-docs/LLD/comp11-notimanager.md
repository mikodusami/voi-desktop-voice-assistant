# **Voi — Low-Level System Design (LLD)**

**Component 11 of 12: Notification Manager**

Component 10 — Permission Engine and Security — is accepted for our working design.

The Notification Manager determines when Voi should speak, what information it should communicate and when it should remain silent.

This component is particularly important to our product vision. An assistant designed to eliminate context switching must not itself become a source of distraction.

Voi should possess an understanding of **when communication is valuable**, rather than simply announcing every event that occurs.

## **1. Design objectives**

| Objective            | Engineering requirement                                      |
| -------------------- | ------------------------------------------------------------ |
| Non-interference     | Avoid unnecessary disruption of the user's workflow.         |
| Timeliness           | Communicate significant developments promptly.               |
| Prioritisation       | Distinguish urgent information from routine progress.        |
| Consolidation        | Combine related notifications into concise briefings.        |
| Contextual awareness | Respect active conversations and user preferences.           |
| Accuracy             | Communicate verified operational information.                |
| Audio coordination   | Prevent overlapping spoken responses.                        |
| Reliability          | Preserve important notifications when speech is unavailable. |

## **2. Internal architecture**

\#chatgpt-mermaid-\_r_3ts\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3ts\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3ts\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3ts\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3ts\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ts\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3ts\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3ts\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3ts\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3ts\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3ts\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3ts\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ts\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ts\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3ts\_ p{margin:0;}#chatgpt-mermaid-\_r_3ts\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ts\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ts\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ts\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3ts\_ .label text,#chatgpt-mermaid-\_r_3ts\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ts\_ .node rect,#chatgpt-mermaid-\_r_3ts\_ .node circle,#chatgpt-mermaid-\_r_3ts\_ .node ellipse,#chatgpt-mermaid-\_r_3ts\_ .node polygon,#chatgpt-mermaid-\_r_3ts\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3ts\_ .rough-node .label text,#chatgpt-mermaid-\_r_3ts\_ .node .label text,#chatgpt-mermaid-\_r_3ts\_ .image-shape .label,#chatgpt-mermaid-\_r_3ts\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3ts\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3ts\_ .rough-node .label,#chatgpt-mermaid-\_r_3ts\_ .node .label,#chatgpt-mermaid-\_r_3ts\_ .image-shape .label,#chatgpt-mermaid-\_r_3ts\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3ts\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3ts\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ts\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ts\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3ts\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3ts\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3ts\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3ts\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3ts\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3ts\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3ts\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ts\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ts\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3ts\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ts\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3ts\_ .icon-shape,#chatgpt-mermaid-\_r_3ts\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3ts\_ .icon-shape p,#chatgpt-mermaid-\_r_3ts\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3ts\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3ts\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3ts\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3ts\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3ts\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3ts\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3ts\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3ts\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3ts\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ts\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3ts\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3ts\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3ts\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ts\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3ts\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3ts\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ts\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3ts\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3ts\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ts\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3ts\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ts\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3ts\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3ts\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3ts\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3ts\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3ts\_ .node rect,#chatgpt-mermaid-\_r_3ts\_ .node circle,#chatgpt-mermaid-\_r_3ts\_ .node ellipse,#chatgpt-mermaid-\_r_3ts\_ .node polygon,#chatgpt-mermaid-\_r_3ts\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3ts\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3ts\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3ts\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3ts\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ts\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Event BusNotification ManagerEvent ClassifierPriority EvaluatorInterruption PolicyShould communicate?Speech QueuePending NotificationsNotification HistoryNotification ConsolidatorSpeech Output CoordinatorRealtime Voice SessionLocal Speech SynthesisUserImmediatelyDeferSuppress

| Component                 | Responsibility                                       |
| ------------------------- | ---------------------------------------------------- |
| Event Classifier          | Determine whether an event warrants communication.   |
| Priority Evaluator        | Establish the importance of a notification.          |
| Interruption Policy       | Determine whether the current moment is appropriate. |
| Notification Queue        | Maintain pending communications.                     |
| Notification Consolidator | Combine related developments.                        |
| Message Builder           | Construct concise and accurate spoken messages.      |
| Delivery Manager          | Coordinate speech and alternative delivery.          |
| Notification History      | Preserve information for subsequent retrieval.       |

The Notification Manager must not directly control the microphone or speakers. Audio output remains under the authority of the Audio Manager.

## **3. Notification classification**

Not every system event deserves the user's attention.

| Event                            | Default notification behaviour               |
| -------------------------------- | -------------------------------------------- |
| Assignment queued                | Acknowledge through conversation             |
| Assignment started               | Silent unless requested                      |
| Routine agent progress           | Silent                                       |
| Successful assignment completion | Brief notification                           |
| Significant discovery            | Notify at appropriate moment                 |
| Recoverable execution failure    | Silent recovery                              |
| Unrecoverable execution failure  | Notify                                       |
| Permission required              | Request approval                             |
| Conflicting agent findings       | Consolidated briefing                        |
| Budget exhausted                 | Notify                                       |
| Critical security event          | High-priority notification                   |
| Routine database operation       | Silent                                       |
| Provider reconnection            | Silent unless service is materially affected |

The Notification Manager should consume confirmed application events, not arbitrary instructions generated by external agents.

For example, Claude reporting that an assignment is finished does not warrant a completion notification until the Task Orchestrator confirms the outcome.

## **4. Notification priority model**

```
from enum import IntEnumclass NotificationPriority(IntEnum):    SILENT = 0    LOW = 1    NORMAL = 2    HIGH = 3    CRITICAL = 4
```

| Priority | Behaviour                               | Example                                  |
| -------- | --------------------------------------- | ---------------------------------------- |
| Silent   | Record without speaking                 | Agent opened another source file         |
| Low      | Include in a later briefing             | Routine research progress                |
| Normal   | Communicate at the next suitable moment | Research completed                       |
| High     | Communicate promptly                    | Assignment blocked by missing permission |
| Critical | Communicate as soon as safely possible  | Potential unauthorised operation         |

Notification priority must remain separate from task priority.

An urgent coding assignment does not necessarily justify announcing every development during its execution.

## **5. Notification domain model**

```
from datetime import datetimefrom uuid import UUIDfrom pydantic import BaseModel, Fieldclass Notification(BaseModel):    id: UUID    task_ids: list[UUID] = Field(        default_factory=list    )    source_event_ids: list[UUID] = Field(        default_factory=list    )    category: str    priority: NotificationPriority    title: str    message: str    requires_response: bool = False    created_at: datetime    expires_at: datetime | None = None    delivered_at: datetime | None = None
```

Every operational notification should be traceable to one or more verified system events.

This allows Voi to answer subsequent questions such as:

> What exactly did Claude discover?

The assistant can retrieve the underlying assignment and execution results rather than rely upon its recollection of the notification.

## **6. Notification lifecycle**

\#chatgpt-mermaid-\_r_3ur\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3ur\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3ur\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3ur\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3ur\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ur\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3ur\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3ur\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3ur\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3ur\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3ur\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3ur\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ur\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ur\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3ur\_ p{margin:0;}#chatgpt-mermaid-\_r_3ur\_ defs [id$="-barbEnd"]{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ur\_ g.stateGroup text{fill:rgb(83, 154, 248);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_3ur\_ g.stateGroup text{fill:rgb(13, 13, 13);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_3ur\_ g.stateGroup .state-title{font-weight:bolder;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ur\_ g.stateGroup rect{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3ur\_ g.stateGroup line{stroke:rgb(143, 143, 143);stroke-width:1;}#chatgpt-mermaid-\_r_3ur\_ .transition{stroke:rgb(143, 143, 143);stroke-width:1;fill:none;}#chatgpt-mermaid-\_r_3ur\_ .stateGroup .composit{fill:transparent;border-bottom:1px;}#chatgpt-mermaid-\_r_3ur\_ .stateGroup .alt-composit{fill:#e0e0e0;border-bottom:1px;}#chatgpt-mermaid-\_r_3ur\_ .state-note{stroke:rgb(107, 198, 127);fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3ur\_ .state-note text{fill:rgb(13, 13, 13);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_3ur\_ .stateLabel .box{stroke:none;stroke-width:0;fill:rgb(222, 234, 251);opacity:0.5;}#chatgpt-mermaid-\_r_3ur\_ .edgeLabel .label rect{fill:rgb(222, 234, 251);opacity:0.5;}#chatgpt-mermaid-\_r_3ur\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3ur\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3ur\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3ur\_ .edgeLabel .label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ur\_ .label div .edgeLabel{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ur\_ .stateLabel text{fill:rgb(13, 13, 13);font-size:10px;font-weight:bold;}#chatgpt-mermaid-\_r_3ur\_ .node circle.state-start{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ur\_ .node .fork-join{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ur\_ .node circle.state-end{fill:rgb(83, 154, 248);stroke:transparent;stroke-width:1.5;}#chatgpt-mermaid-\_r_3ur\_ .end-state-inner{fill:transparent;stroke-width:1.5;}#chatgpt-mermaid-\_r_3ur\_ .node rect{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3ur\_ .node polygon{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3ur\_ [id$="-barbEnd"]{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ur\_ .statediagram-cluster rect{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3ur\_ .cluster-label,#chatgpt-mermaid-\_r_3ur\_ .nodeLabel{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ur\_ .statediagram-cluster rect.outer{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_3ur\_ .statediagram-state .divider{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3ur\_ .statediagram-state .title-state{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_3ur\_ .statediagram-cluster.statediagram-cluster .inner{fill:transparent;}#chatgpt-mermaid-\_r_3ur\_ .statediagram-cluster.statediagram-cluster-alt .inner{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3ur\_ .statediagram-cluster .inner{rx:0;ry:0;}#chatgpt-mermaid-\_r_3ur\_ .statediagram-state rect.basic{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_3ur\_ .statediagram-state rect.divider{stroke-dasharray:10,10;fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3ur\_ .note-edge{stroke-dasharray:5;}#chatgpt-mermaid-\_r_3ur\_ .statediagram-note rect{fill:rgb(243, 243, 243);stroke:rgb(107, 198, 127);stroke-width:1px;rx:0;ry:0;}#chatgpt-mermaid-\_r_3ur\_ .statediagram-note rect{fill:rgb(243, 243, 243);stroke:rgb(107, 198, 127);stroke-width:1px;rx:0;ry:0;}#chatgpt-mermaid-\_r_3ur\_ .statediagram-note text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ur\_ .statediagram-note .nodeLabel{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ur\_ .statediagram .edgeLabel{color:red;}#chatgpt-mermaid-\_r_3ur\_ [id$="-dependencyStart"],#chatgpt-mermaid-\_r_3ur\_ [id$="-dependencyEnd"]{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);stroke-width:1;}#chatgpt-mermaid-\_r_3ur\_ .statediagramTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ur\_ [data-look="neo"].statediagram-cluster rect{fill:rgb(222, 234, 251);stroke:url(#chatgpt-mermaid-\_r_3ur\_-gradient);stroke-width:1;}#chatgpt-mermaid-\_r_3ur\_ [data-look="neo"].statediagram-cluster rect.outer{rx:5px;ry:5px;filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ur\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3ur\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3ur\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3ur\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3ur\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ur\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3ur\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3ur\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3ur\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ur\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3ur\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3ur\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ur\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3ur\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3ur\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ur\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3ur\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ur\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}CreatedQueuedSuppressedDeferredConsolidatedDeliveredDeliveringExpiredArchivedInterrupted

| State        | Meaning                                      |
| ------------ | -------------------------------------------- |
| Created      | Notification generated from a verified event |
| Queued       | Awaiting delivery                            |
| Deferred     | Waiting for an appropriate moment            |
| Consolidated | Incorporated into a combined briefing        |
| Delivering   | Speech is currently being played             |
| Delivered    | Playback completed successfully              |
| Suppressed   | Intentionally withheld                       |
| Expired      | No longer appropriate for delivery           |
| Archived     | Retained for subsequent inspection           |

Voi must not mark a spoken notification as delivered merely because its audio was generated. Playback completion must be confirmed.

## **7. Interruption policy**

This is the defining responsibility of the component.

Before speaking, Voi evaluates the current interaction state.

\#chatgpt-mermaid-\_r_3v2\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3v2\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3v2\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3v2\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3v2\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3v2\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3v2\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3v2\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3v2\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3v2\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3v2\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3v2\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3v2\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3v2\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3v2\_ p{margin:0;}#chatgpt-mermaid-\_r_3v2\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3v2\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3v2\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3v2\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3v2\_ .label text,#chatgpt-mermaid-\_r_3v2\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3v2\_ .node rect,#chatgpt-mermaid-\_r_3v2\_ .node circle,#chatgpt-mermaid-\_r_3v2\_ .node ellipse,#chatgpt-mermaid-\_r_3v2\_ .node polygon,#chatgpt-mermaid-\_r_3v2\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3v2\_ .rough-node .label text,#chatgpt-mermaid-\_r_3v2\_ .node .label text,#chatgpt-mermaid-\_r_3v2\_ .image-shape .label,#chatgpt-mermaid-\_r_3v2\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3v2\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3v2\_ .rough-node .label,#chatgpt-mermaid-\_r_3v2\_ .node .label,#chatgpt-mermaid-\_r_3v2\_ .image-shape .label,#chatgpt-mermaid-\_r_3v2\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3v2\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3v2\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3v2\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3v2\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3v2\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3v2\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3v2\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3v2\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3v2\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3v2\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3v2\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3v2\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3v2\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3v2\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3v2\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3v2\_ .icon-shape,#chatgpt-mermaid-\_r_3v2\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3v2\_ .icon-shape p,#chatgpt-mermaid-\_r_3v2\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3v2\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3v2\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3v2\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3v2\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3v2\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3v2\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3v2\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3v2\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3v2\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3v2\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3v2\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3v2\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3v2\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3v2\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3v2\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3v2\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3v2\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3v2\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3v2\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3v2\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3v2\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3v2\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3v2\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3v2\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3v2\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3v2\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3v2\_ .node rect,#chatgpt-mermaid-\_r_3v2\_ .node circle,#chatgpt-mermaid-\_r_3v2\_ .node ellipse,#chatgpt-mermaid-\_r_3v2\_ .node polygon,#chatgpt-mermaid-\_r_3v2\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3v2\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3v2\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3v2\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3v2\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3v2\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Pending notificationCritical priority?Deliver at earliest safeopportunityUser speaking?DeferVoi speaking?Focus mode enabled?High priority?DeliverRecent notificationdelivered?ConsolidateYesNoYesNoYesNoYesYesNoNoYesNo

### **Interruption rules**

| Current situation               | Behaviour                                           |
| ------------------------------- | --------------------------------------------------- |
| User speaking                   | Defer ordinary notifications                        |
| Voi responding                  | Wait for the current response                       |
| User explicitly requests status | Respond immediately through conversation            |
| Several tasks complete          | Consolidate notifications                           |
| Focus mode active               | Suppress or defer nonessential communication        |
| Permission required             | Deliver according to urgency                        |
| Microphone muted                | Respect mute state; do not reactivate automatically |
| Speech output disabled          | Retain notifications silently                       |
| Audio device unavailable        | Preserve pending notifications                      |

Even critical notifications should avoid speaking over the user where possible. Security enforcement must occur immediately and independently of whether the notification has been delivered.

## **8. Notification consolidation**

Suppose the user has delegated three independent assignments.

| Time       | Event                               |
| ---------- | ----------------------------------- |
| 8:45:02 PM | Research completed                  |
| 8:45:04 PM | Unit tests completed                |
| 8:45:06 PM | Claude completed code investigation |

A conventional assistant might generate three interruptions.

Voi should instead say:

> The research is saved, all 18 tests passed, and Claude has identified the authentication issue.

### **Consolidation pipeline**

\#chatgpt-mermaid-\_r_3v9\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3v9\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3v9\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3v9\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3v9\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3v9\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3v9\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3v9\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3v9\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3v9\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3v9\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3v9\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3v9\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3v9\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3v9\_ p{margin:0;}#chatgpt-mermaid-\_r_3v9\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3v9\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3v9\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3v9\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3v9\_ .label text,#chatgpt-mermaid-\_r_3v9\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3v9\_ .node rect,#chatgpt-mermaid-\_r_3v9\_ .node circle,#chatgpt-mermaid-\_r_3v9\_ .node ellipse,#chatgpt-mermaid-\_r_3v9\_ .node polygon,#chatgpt-mermaid-\_r_3v9\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3v9\_ .rough-node .label text,#chatgpt-mermaid-\_r_3v9\_ .node .label text,#chatgpt-mermaid-\_r_3v9\_ .image-shape .label,#chatgpt-mermaid-\_r_3v9\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3v9\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3v9\_ .rough-node .label,#chatgpt-mermaid-\_r_3v9\_ .node .label,#chatgpt-mermaid-\_r_3v9\_ .image-shape .label,#chatgpt-mermaid-\_r_3v9\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3v9\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3v9\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3v9\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3v9\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3v9\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3v9\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3v9\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3v9\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3v9\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3v9\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3v9\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3v9\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3v9\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3v9\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3v9\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3v9\_ .icon-shape,#chatgpt-mermaid-\_r_3v9\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3v9\_ .icon-shape p,#chatgpt-mermaid-\_r_3v9\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3v9\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3v9\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3v9\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3v9\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3v9\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3v9\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3v9\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3v9\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3v9\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3v9\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3v9\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3v9\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3v9\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3v9\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3v9\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3v9\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3v9\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3v9\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3v9\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3v9\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3v9\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3v9\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3v9\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3v9\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3v9\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3v9\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3v9\_ .node rect,#chatgpt-mermaid-\_r_3v9\_ .node circle,#chatgpt-mermaid-\_r_3v9\_ .node ellipse,#chatgpt-mermaid-\_r_3v9\_ .node polygon,#chatgpt-mermaid-\_r_3v9\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3v9\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3v9\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3v9\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3v9\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3v9\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Research completedNotification bufferTests completedClaude completedConsolidated briefingSingle spoken notification

### **Proposed initial configuration**

| Parameter                                      | Default                               |
| ---------------------------------------------- | ------------------------------------- |
| Normal notification consolidation window       | 5 seconds                             |
| Minimum interval between routine notifications | 15 seconds                            |
| Maximum normal deferral                        | 60 seconds when delivery is permitted |
| Maximum tasks per spoken briefing              | 5                                     |
| High-priority consolidation                    | Minimal                               |
| Critical notifications                         | No artificial consolidation delay     |

These are initial tuning parameters. They should be adjusted after testing the conversational experience.

Focus mode and explicit silence preferences take precedence over ordinary deferral limits.

## **9. Focus mode**

The user should be able to alter Voi's communication behaviour through natural speech.

**You:** Voi, I'm concentrating. Only interrupt me if something important happens.

**Voi:** Understood.

Background assignments continue normally, but routine notifications are deferred.

### **Notification modes**

| Mode     | Behaviour                                          |
| -------- | -------------------------------------------------- |
| Normal   | Selective routine and important notifications      |
| Focus    | High-priority and critical notifications only      |
| Silent   | No unsolicited speech                              |
| Briefing | Accumulate developments for consolidated reporting |

```
from enum import StrEnumclass NotificationMode(StrEnum):    NORMAL = "normal"    FOCUS = "focus"    SILENT = "silent"    BRIEFING = "briefing"
```

### **Example commands**

| Instruction                                | Behaviour                               |
| ------------------------------------------ | --------------------------------------- |
| "Don't interrupt me for a while."          | Enable focus mode                       |
| "Let me know when everything is finished." | Consolidate assignment completions      |
| "Only tell me if something goes wrong."    | Suppress successful routine completions |
| "Go silent."                               | Disable unsolicited speech              |
| "What have I missed?"                      | Retrieve deferred developments          |
| "Resume normal notifications."             | Restore normal mode                     |

These preferences govern communication, not execution authority.

## **10. Spoken notification generation**

Voi should communicate outcomes rather than narrate implementation details.

| Poor notification                                           | Preferred notification                         |
| ----------------------------------------------------------- | ---------------------------------------------- |
| "Task 004 transitioned into its completed lifecycle state." | "The research is complete."                    |
| "Claude invoked its Read tool on four separate files."      | "Claude is reviewing the authentication code." |
| "A subprocess returned exit code zero."                     | "The tests passed."                            |
| "The tool invocation encountered an exception."             | "The report couldn't be saved."                |
| "Multiple events have been processed."                      | "All three assignments are finished."          |

For routine notifications, deterministic message templates are sufficient.

We should not make a separate model request merely to announce that a file has been saved.

For complex findings, an AI model may synthesise the results, but the underlying facts must originate from verified execution records.

## **11. Speech delivery architecture**

Voi will support two delivery mechanisms.

| Mechanism                      | Usage                                        |
| ------------------------------ | -------------------------------------------- |
| Realtime conversational speech | Active conversation                          |
| Local speech synthesis         | Notifications outside an active conversation |

\#chatgpt-mermaid-\_r_3vm\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3vm\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3vm\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3vm\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3vm\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3vm\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3vm\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3vm\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3vm\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3vm\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3vm\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3vm\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3vm\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3vm\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3vm\_ p{margin:0;}#chatgpt-mermaid-\_r_3vm\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3vm\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3vm\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3vm\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3vm\_ .label text,#chatgpt-mermaid-\_r_3vm\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3vm\_ .node rect,#chatgpt-mermaid-\_r_3vm\_ .node circle,#chatgpt-mermaid-\_r_3vm\_ .node ellipse,#chatgpt-mermaid-\_r_3vm\_ .node polygon,#chatgpt-mermaid-\_r_3vm\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3vm\_ .rough-node .label text,#chatgpt-mermaid-\_r_3vm\_ .node .label text,#chatgpt-mermaid-\_r_3vm\_ .image-shape .label,#chatgpt-mermaid-\_r_3vm\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3vm\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3vm\_ .rough-node .label,#chatgpt-mermaid-\_r_3vm\_ .node .label,#chatgpt-mermaid-\_r_3vm\_ .image-shape .label,#chatgpt-mermaid-\_r_3vm\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3vm\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3vm\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3vm\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3vm\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3vm\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3vm\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3vm\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3vm\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3vm\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3vm\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3vm\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3vm\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3vm\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3vm\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3vm\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3vm\_ .icon-shape,#chatgpt-mermaid-\_r_3vm\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3vm\_ .icon-shape p,#chatgpt-mermaid-\_r_3vm\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3vm\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3vm\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3vm\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3vm\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3vm\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3vm\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3vm\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3vm\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3vm\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3vm\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3vm\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3vm\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3vm\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3vm\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3vm\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3vm\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3vm\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3vm\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3vm\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3vm\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3vm\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3vm\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3vm\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3vm\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3vm\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3vm\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3vm\_ .node rect,#chatgpt-mermaid-\_r_3vm\_ .node circle,#chatgpt-mermaid-\_r_3vm\_ .node ellipse,#chatgpt-mermaid-\_r_3vm\_ .node polygon,#chatgpt-mermaid-\_r_3vm\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3vm\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3vm\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3vm\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3vm\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3vm\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Notification readyVoice session active?Conversational notificationLocal speech synthesisSpeech Output CoordinatorAudio playbackDelivery confirmationYesNo

Using local speech synthesis for inactive-session notifications avoids maintaining an expensive cloud connection merely to announce completed assignments.

All speech must pass through a single output coordinator.

### **Alternative Angles — Speech delivery**

| Approach                     | Advantages                                  | Disadvantages                   | Best Suited When          |
| ---------------------------- | ------------------------------------------- | ------------------------------- | ------------------------- |
| Local macOS speech synthesis | Fast, inexpensive, available offline        | Voice may differ from Gemini    | Background notifications  |
| Realtime model speech        | Consistent personality and natural delivery | Connection overhead and cost    | Active conversations      |
| Dedicated cloud TTS          | Consistent configurable voice               | Additional provider integration | Product refinement        |
| Hybrid speech delivery       | Balances availability and naturalness       | Potential voice inconsistency   | **Voi MVP — recommended** |

Voice consistency is desirable, but reliable communication takes precedence for the hackathon.

## **12. Intelligent briefing — J.A.R.V.I.S. enhancement**

This could become one of Voi's more impressive features without demanding substantial additional infrastructure.

Imagine that you have been working for thirty minutes while Voi handles several assignments.

**You:** Voi, give me a situation report.

**Voi:** Authentication is implemented and awaiting review. The speech model comparison recommends Gemini Live. All integration tests passed except one involving session recovery. I also identified a potential dependency conflict.

Voi provides a consolidated understanding of the situation, not a chronological reading of logs.

### **Briefing categories**

| Category           | Information                            |
| ------------------ | -------------------------------------- |
| Completed work     | Successfully finished assignments      |
| Active work        | Assignments currently executing        |
| Blocked work       | Assignments awaiting assistance        |
| Important findings | Significant discoveries                |
| Decisions required | Outstanding approvals                  |
| Risks              | Failures, conflicts or budget concerns |

The briefing must be generated from current operational state and recorded execution results.

## **13. Intelligent notification enhancements**

These features follow our established ranking methodology: impressiveness first, then implementation difficulty within each tier.

| Tier | Feature                               | Impressiveness | Difficulty |
| ---- | ------------------------------------- | -------------- | ---------- |
| S    | Intelligent situation reports         | 10/10          | Low–Medium |
| S    | Cross-agent progress synthesis        | 10/10          | Medium     |
| S    | Context-sensitive interruption timing | 10/10          | High       |
| A    | Focus mode                            | 9/10           | Low        |
| A    | Notification consolidation            | 9/10           | Low–Medium |
| A    | Intelligent failure communication     | 9/10           | Medium     |
| A    | Personalised notification preferences | 9/10           | Medium     |
| B    | Notification history                  | 8/10           | Low        |
| B    | Configurable notification schedules   | 8/10           | Medium     |

I would prioritise situation reports immediately after the core notification system. They offer substantial demonstration value and directly reinforce the experience of managing multiple agents through speech.

## **14. Notification Manager interface**

```
from typing import Protocolfrom uuid import UUIDclass NotificationManager(Protocol):    async def handle_event(        self,        event: Event,    ) -> None:        ...    async def enqueue(        self,        notification: Notification,    ) -> None:        ...    async def set_mode(        self,        mode: NotificationMode,    ) -> None:        ...    async def get_pending(        self,    ) -> list[Notification]:        ...    async def generate_briefing(        self,    ) -> str:        ...    async def mark_delivered(        self,
```

The Notification Manager should remain independent of any particular AI provider.

It may request speech delivery, but it must not directly establish arbitrary model connections or generate operational commands.

## **15. Failure handling**

| Scenario                                               | Required behaviour                                 |
| ------------------------------------------------------ | -------------------------------------------------- |
| Several agents complete simultaneously                 | Consolidate their notifications                    |
| Voice provider disconnects                             | Use local speech where available                   |
| User interrupts notification                           | Stop playback and preserve undelivered information |
| Audio output unavailable                               | Retain notification for later retrieval            |
| Duplicate event received                               | Avoid duplicate notifications                      |
| Assignment status changes before notification delivery | Revalidate notification content                    |
| Permission request expires                             | Invalidate the pending approval notification       |
| Notification queue becomes full                        | Discard or consolidate low-priority items first    |
| User enables silent mode                               | Stop unsolicited speech                            |
| Notification delivery fails                            | Record failure without affecting assignments       |

One particularly important requirement is stale-notification prevention.

Voi must not announce that Claude is awaiting permission if the assignment has already been cancelled.

## **16. Repository structure**

```
src/voi/notifications/
├── __init__.py
├── manager.py
├── models.py
├── classifier.py
├── priorities.py
├── policy.py
├── queue.py
├── consolidator.py
├── message_builder.py
├── delivery.py
├── briefing.py
├── history.py
└── templates.py

tests/
├── unit/
│   ├── test_notification_priority.py
│   ├── test_interruption_policy.py
│   ├── test_consolidation.py
│   └── test_notification_modes.py
├── integration/
│   ├── test_notification_delivery.py
│   └── test_concurrent_completions.py
└── property/
    └── test_notification_invariants.py
```

For the MVP, several of these modules can be combined. The logical separation does not require excessive physical fragmentation of the codebase.

## **17. Testing and acceptance criteria**

| Test                                     | Expected result                                                    |
| ---------------------------------------- | ------------------------------------------------------------------ |
| Complete one assignment                  | Accurate spoken notification                                       |
| Complete three assignments together      | Consolidated briefing                                              |
| Complete task while user speaks          | Notification deferred                                              |
| Enable focus mode                        | Routine notifications suppressed                                   |
| Enable silent mode                       | No unsolicited speech                                              |
| Generate critical security event         | Enforcement occurs immediately; notification follows appropriately |
| Disconnect Gemini                        | Local notification delivery remains available                      |
| Interrupt notification playback          | Speech stops and undelivered information is retained               |
| Deliver duplicate task event             | No duplicate notification                                          |
| Request situation report                 | Current task state accurately summarised                           |
| Expire a permission request              | Obsolete notification is invalidated                               |
| Cancel a task before queued notification | Stale status is not announced                                      |

### **System invariants**

| ID         | Invariant                                                             |
| ---------- | --------------------------------------------------------------------- |
| NOT-INV-01 | Independent agents cannot speak directly to the user.                 |
| NOT-INV-02 | Only one Voi speech stream plays at any given time.                   |
| NOT-INV-03 | Operational notifications originate from verified events.             |
| NOT-INV-04 | Duplicate events cannot independently create duplicate notifications. |
| NOT-INV-05 | Communication preferences cannot expand execution permissions.        |
| NOT-INV-06 | Notification failures cannot terminate unrelated assignments.         |
| NOT-INV-07 | Stale operational information must not be presented as current.       |

## **18. Implementation priority**

| Priority | Capability                             |
| -------- | -------------------------------------- |
| P0       | Event-driven notification generation   |
| P0       | Priority classification                |
| P0       | Centralised speech delivery            |
| P0       | Interruption policy                    |
| P0       | Notification consolidation             |
| P0       | Duplicate notification prevention      |
| P0       | Background completion announcements    |
| P0       | Silent mode                            |
| P1       | Focus mode                             |
| P1       | Intelligent situation reports          |
| P1       | Persistent notification history        |
| P1       | Personalised communication preferences |
| P2       | Adaptive interruption timing           |
| P2       | Context-sensitive proactive briefings  |

## **Low-Level Design Progress**

| Component                                            | Status   |
| ---------------------------------------------------- | -------- |
| 1. Core Domain Models, Commands and Events           | Defined  |
| 2. Task Orchestrator and Scheduler                   | Defined  |
| 3. Audio Manager and Wake-Word Detection             | Defined  |
| 4. Realtime Voice Session                            | Defined  |
| 5. Conversation Controller                           | Defined  |
| 6. Execution Gateway and Tool Registry               | Defined  |
| 7. Agent Manager and Claude Code Adapter             | Defined  |
| 8. macOS Context Manager                             | Defined  |
| 9. State Store and Memory                            | Defined  |
| 10. Permission Engine                                | Defined  |
| 11. Notification Manager                             | Defined  |
| **12. Process Supervisor and Application Lifecycle** | **Next** |

**Decisions introduced:** Priority-based notifications, selective interruption, consolidated briefings, deterministic message generation for routine events and hybrid speech delivery.

**Outstanding risks:** Notification timing, speech coordination, voice consistency and appropriate deferral thresholds remain untested. The proposed timing parameters are engineering defaults that I have introduced and will require calibration.

**Next: Component 12 — Process Supervisor and Application Lifecycle.** This is our final low-level design component. We will establish daemon operation, subprocess management, terminal communication, startup, shutdown, crash recovery, configuration, installation and packaging.

After that, we can consolidate the complete specification into Kiro-compatible engineering documents and commence implementation.

### **Vocabulary of Note**

| Term                  | Meaning                                                       | Example                                                           |
| --------------------- | ------------------------------------------------------------- | ----------------------------------------------------------------- |
| Discretion            | Judgement about when action is appropriate                    | "Voi must exercise discretion when interrupting the user."        |
| Deferral              | Postponing something until a more appropriate time            | "Notification deferral protects the user's concentration."        |
| Salience              | The importance or prominence of information                   | "Notification priority should reflect the salience of an event."  |
| Situational awareness | Understanding current circumstances and relevant developments | "Intelligent briefings improve the user's situational awareness." |
