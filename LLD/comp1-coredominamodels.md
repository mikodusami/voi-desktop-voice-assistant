# **Voi — Low-Level System Design (LLD)**

**Component 1 of 12: Core Domain Models, Commands and Events**

We are now defining implementation contracts. Unlike our previous specifications, these decisions will directly determine the code that Kiro and Claude Code generate.

The core domain layer establishes a common language across Voi. Every component must agree on what constitutes a task, an instruction, a permission, an execution result and a system event.

## **1. Design objectives**

| Objective             | Rationale                                                       |
| --------------------- | --------------------------------------------------------------- |
| Type safety           | Prevent malformed AI-generated operational requests.            |
| Provider independence | Avoid coupling core functionality to Gemini or Claude.          |
| Deterministic state   | Prevent AI models from inventing operational status.            |
| Immutability          | Preserve the integrity of historical commands and events.       |
| Serialisability       | Support persistence, logging and interprocess communication.    |
| Extensibility         | Introduce new capabilities without changing existing contracts. |
| Testability           | Allow components to be tested independently.                    |

**Technology:** Python 3.12, Pydantic and standard Python enumerations.

## **2. Core domain entities**

These are the fundamental objects that comprise Voi.

| Entity              | Responsibility                                                  |
| ------------------- | --------------------------------------------------------------- |
| Task                | Represents an objective delegated by the user.                  |
| ExecutionAttempt    | Represents a particular attempt to complete a task.             |
| Agent               | Represents an available intelligent executor.                   |
| Tool                | Represents an executable capability.                            |
| ContextSnapshot     | Captures the environment in which an instruction originated.    |
| ConversationSession | Represents an active conversational interaction.                |
| PermissionGrant     | Defines authorised operational boundaries.                      |
| ExecutionBudget     | Defines resource and spending limits.                           |
| ExecutionResult     | Contains the outcome of an operation.                           |
| Artifact            | Represents a tangible output such as a document or code change. |
| Command             | Requests an operation.                                          |
| Event               | Records an occurrence within the system.                        |
| Notification        | Represents information intended for the user.                   |

The most important relationship is between a task and its execution attempts.

A task represents **what the user wants accomplished**. An execution attempt represents **how Voi is currently trying to accomplish it**.

\#chatgpt-mermaid-\_r_212\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_212\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_212\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_212\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_212\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_212\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_212\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_212\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_212\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_212\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_212\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_212\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_212\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_212\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_212\_ p{margin:0;}#chatgpt-mermaid-\_r_212\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_212\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_212\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_212\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_212\_ .label text,#chatgpt-mermaid-\_r_212\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_212\_ .node rect,#chatgpt-mermaid-\_r_212\_ .node circle,#chatgpt-mermaid-\_r_212\_ .node ellipse,#chatgpt-mermaid-\_r_212\_ .node polygon,#chatgpt-mermaid-\_r_212\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_212\_ .rough-node .label text,#chatgpt-mermaid-\_r_212\_ .node .label text,#chatgpt-mermaid-\_r_212\_ .image-shape .label,#chatgpt-mermaid-\_r_212\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_212\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_212\_ .rough-node .label,#chatgpt-mermaid-\_r_212\_ .node .label,#chatgpt-mermaid-\_r_212\_ .image-shape .label,#chatgpt-mermaid-\_r_212\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_212\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_212\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_212\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_212\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_212\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_212\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_212\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_212\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_212\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_212\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_212\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_212\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_212\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_212\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_212\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_212\_ .icon-shape,#chatgpt-mermaid-\_r_212\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_212\_ .icon-shape p,#chatgpt-mermaid-\_r_212\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_212\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_212\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_212\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_212\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_212\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_212\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_212\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_212\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_212\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_212\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_212\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_212\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_212\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_212\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_212\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_212\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_212\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_212\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_212\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_212\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_212\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_212\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_212\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_212\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_212\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_212\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_212\_ .node rect,#chatgpt-mermaid-\_r_212\_ .node circle,#chatgpt-mermaid-\_r_212\_ .node ellipse,#chatgpt-mermaid-\_r_212\_ .node polygon,#chatgpt-mermaid-\_r_212\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_212\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_212\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_212\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_212\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_212\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}TaskContext SnapshotPermission GrantExecution BudgetExecution Attempt 1Execution Attempt 2Failed ResultSuccessful ResultArtifact

This distinction allows Voi to retry or redirect work without losing the original objective or execution history.

## **3. Task domain model**

### **3.1. Task status**

```
from enum import StrEnumclass TaskStatus(StrEnum):    QUEUED = "queued"    RUNNING = "running"    BLOCKED = "blocked"    CANCELLING = "cancelling"    CANCELLED = "cancelled"    COMPLETED = "completed"    FAILED = "failed"    INTERRUPTED = "interrupted"
```

I have introduced `INTERRUPTED` to represent assignments whose execution was disrupted by an unexpected application shutdown or connection failure and cannot presently be verified.

`PAUSED` can be introduced later when we support executors capable of genuine pause-and-resume functionality.

### **3.2. Task priority**

```
class TaskPriority(StrEnum):    LOW = "low"    NORMAL = "normal"    HIGH = "high"    URGENT = "urgent"
```

Task priority influences scheduling. It does not automatically grant additional permissions or terminate existing assignments.

### **3.3. Task specification**

```
from datetime import datetimefrom uuid import UUIDfrom pydantic import BaseModel, Fieldclass Task(BaseModel):    id: UUID    title: str    objective: str    status: TaskStatus = TaskStatus.QUEUED    priority: TaskPriority = TaskPriority.NORMAL    executor_id: str | None = None    context_id: UUID | None = None    permission_grant_id: UUID    revision: int = 1    active_attempt_id: UUID | None = None    dependency_ids: list[UUID] = Field(        default_factory=list    )    created_at: datetime    updated_at: datetime    completed_at: datetime | None = None
```

Only the Task Orchestrator may transition a task's operational status.

Neither Gemini, Claude nor individual tools may directly declare a task completed.

## **4. Task lifecycle**

The task lifecycle must be governed by an explicit state machine.

\#chatgpt-mermaid-\_r_21r\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_21r\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_21r\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_21r\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_21r\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_21r\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_21r\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_21r\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_21r\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_21r\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_21r\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_21r\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_21r\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_21r\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_21r\_ p{margin:0;}#chatgpt-mermaid-\_r_21r\_ defs [id$="-barbEnd"]{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_21r\_ g.stateGroup text{fill:rgb(83, 154, 248);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_21r\_ g.stateGroup text{fill:rgb(13, 13, 13);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_21r\_ g.stateGroup .state-title{font-weight:bolder;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_21r\_ g.stateGroup rect{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_21r\_ g.stateGroup line{stroke:rgb(143, 143, 143);stroke-width:1;}#chatgpt-mermaid-\_r_21r\_ .transition{stroke:rgb(143, 143, 143);stroke-width:1;fill:none;}#chatgpt-mermaid-\_r_21r\_ .stateGroup .composit{fill:transparent;border-bottom:1px;}#chatgpt-mermaid-\_r_21r\_ .stateGroup .alt-composit{fill:#e0e0e0;border-bottom:1px;}#chatgpt-mermaid-\_r_21r\_ .state-note{stroke:rgb(107, 198, 127);fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_21r\_ .state-note text{fill:rgb(13, 13, 13);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_21r\_ .stateLabel .box{stroke:none;stroke-width:0;fill:rgb(222, 234, 251);opacity:0.5;}#chatgpt-mermaid-\_r_21r\_ .edgeLabel .label rect{fill:rgb(222, 234, 251);opacity:0.5;}#chatgpt-mermaid-\_r_21r\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_21r\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_21r\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_21r\_ .edgeLabel .label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_21r\_ .label div .edgeLabel{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_21r\_ .stateLabel text{fill:rgb(13, 13, 13);font-size:10px;font-weight:bold;}#chatgpt-mermaid-\_r_21r\_ .node circle.state-start{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_21r\_ .node .fork-join{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_21r\_ .node circle.state-end{fill:rgb(83, 154, 248);stroke:transparent;stroke-width:1.5;}#chatgpt-mermaid-\_r_21r\_ .end-state-inner{fill:transparent;stroke-width:1.5;}#chatgpt-mermaid-\_r_21r\_ .node rect{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_21r\_ .node polygon{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_21r\_ [id$="-barbEnd"]{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_21r\_ .statediagram-cluster rect{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_21r\_ .cluster-label,#chatgpt-mermaid-\_r_21r\_ .nodeLabel{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_21r\_ .statediagram-cluster rect.outer{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_21r\_ .statediagram-state .divider{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_21r\_ .statediagram-state .title-state{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_21r\_ .statediagram-cluster.statediagram-cluster .inner{fill:transparent;}#chatgpt-mermaid-\_r_21r\_ .statediagram-cluster.statediagram-cluster-alt .inner{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_21r\_ .statediagram-cluster .inner{rx:0;ry:0;}#chatgpt-mermaid-\_r_21r\_ .statediagram-state rect.basic{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_21r\_ .statediagram-state rect.divider{stroke-dasharray:10,10;fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_21r\_ .note-edge{stroke-dasharray:5;}#chatgpt-mermaid-\_r_21r\_ .statediagram-note rect{fill:rgb(243, 243, 243);stroke:rgb(107, 198, 127);stroke-width:1px;rx:0;ry:0;}#chatgpt-mermaid-\_r_21r\_ .statediagram-note rect{fill:rgb(243, 243, 243);stroke:rgb(107, 198, 127);stroke-width:1px;rx:0;ry:0;}#chatgpt-mermaid-\_r_21r\_ .statediagram-note text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_21r\_ .statediagram-note .nodeLabel{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_21r\_ .statediagram .edgeLabel{color:red;}#chatgpt-mermaid-\_r_21r\_ [id$="-dependencyStart"],#chatgpt-mermaid-\_r_21r\_ [id$="-dependencyEnd"]{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);stroke-width:1;}#chatgpt-mermaid-\_r_21r\_ .statediagramTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_21r\_ [data-look="neo"].statediagram-cluster rect{fill:rgb(222, 234, 251);stroke:url(#chatgpt-mermaid-\_r_21r\_-gradient);stroke-width:1;}#chatgpt-mermaid-\_r_21r\_ [data-look="neo"].statediagram-cluster rect.outer{rx:5px;ry:5px;filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_21r\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_21r\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_21r\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_21r\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_21r\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_21r\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_21r\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_21r\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_21r\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_21r\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_21r\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_21r\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_21r\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_21r\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_21r\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_21r\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_21r\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_21r\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}QueuedRunningCancelledBlockedCompletedFailedCancellingInterruptedRetrySafe restart

### **State transition rules**

| Current state | Permitted transition                                    |
| ------------- | ------------------------------------------------------- |
| Queued        | Running, Cancelled                                      |
| Running       | Blocked, Completed, Failed, Cancelling, Interrupted     |
| Blocked       | Running, Cancelling, Failed, Interrupted                |
| Cancelling    | Cancelled, Interrupted                                  |
| Failed        | Queued through authorised retry                         |
| Interrupted   | Queued after reconciliation and approval where required |
| Completed     | Terminal state                                          |
| Cancelled     | Terminal state                                          |

Important invariants:

- A cancelled task cannot resume spontaneously.
- A completed task cannot be completed again.
- A failed task cannot silently become successful.
- A task cannot enter `CANCELLED` while its managed execution remains active.
- An outdated execution attempt cannot complete a newer task revision.

These invariants will become property-based tests in Kiro.

## **5. Execution attempts and revisions**

Consider the following interaction:

**You:** Voi, research speech recognition models.

**You:** Actually, focus exclusively on open-source models.

Voi must distinguish the original instruction from the revised objective.

```
class ExecutionAttempt(BaseModel):    id: UUID    task_id: UUID    task_revision: int    attempt_number: int    executor_id: str    external_session_id: str | None = None    started_at: datetime    finished_at: datetime | None = None    error: str | None = None
```

| Event                                       | Task revision | Execution attempt |
| ------------------------------------------- | ------------- | ----------------- |
| Original research instruction               | 1             | 1                 |
| User modifies the objective                 | 2             | 2                 |
| Revised research encounters a network error | 2             | 2                 |
| Voi retries the revised assignment          | 2             | 3                 |
| Research completes                          | 2             | 3                 |

A revision represents a change in the assignment. An attempt represents an execution instance.

If attempt 1 returns a result after revision 2 has started, Voi records it as historical information but does not accept it as the current result.

Where an executor genuinely supports live redirection, the adapter may update its active execution contract without restarting the underlying process.

## **6. Context Snapshot**

Context snapshots preserve the environment in which a task originated.

```
class ContextSnapshot(BaseModel):    id: UUID    application_name: str | None = None    application_bundle_id: str | None = None    window_title: str | None = None    workspace_path: str | None = None    active_file: str | None = None    selected_text: str | None = None    screenshot_reference: str | None = None    content_hash: str | None = None    git_revision: str | None = None    captured_at: datetime
```

A context snapshot represents a captured moment, not the current state of the computer.

For example, if a research assignment originates in VS Code and the user subsequently opens Safari, the assignment retains its VS Code context.

Sensitive content such as screenshots and selected text should not be persisted by default. References to temporary content may expire.

## **7. Execution budgets**

Autonomous assignments must operate within measurable boundaries.

```
from decimal import Decimalclass ExecutionBudget(BaseModel):    max_duration_seconds: int    max_tool_calls: int    max_model_calls: int    max_cost_usd: Decimal | None = None    max_retries: int = 0
```

### **Proposed initial defaults**

| Constraint                         | Default                           |
| ---------------------------------- | --------------------------------- |
| Concurrent assignments             | 3                                 |
| Maximum assignment duration        | 30 minutes                        |
| Maximum tool calls per assignment  | 50                                |
| Maximum model calls per assignment | 25                                |
| Automatic retries                  | 1 for eligible transient failures |
| Financial budget                   | Configurable                      |

These are proposed defaults rather than performance requirements. They should be configurable.

Financial limits must account for provider reporting delays. Voi cannot guarantee an exact monetary ceiling unless the provider exposes an enforceable spending mechanism.

## **8. Execution results and artifacts**

An assignment should produce a structured outcome rather than merely return conversational text.

```
class Artifact(BaseModel):    id: UUID    task_id: UUID    name: str    path: str    media_type: str    content_hash: str | None = None    created_at: datetimeclass ExecutionResult(BaseModel):    task_id: UUID    attempt_id: UUID    task_revision: int    success: bool    summary: str    artifacts: list[Artifact] = Field(        default_factory=list    )    error_code: str | None = None    error_message: str | None = None    finished_at: datetime
```

An execution result can contain:

| Artifact            | Example                        |
| ------------------- | ------------------------------ |
| Research document   | `speech-model-comparison.md`   |
| Source-code changes | Git worktree or patch          |
| Test results        | `test-results.json`            |
| Spreadsheet         | `comparison.csv`               |
| Generated report    | `analysis.pdf`                 |
| Execution output    | Command output and exit status |

An executor's reported success is evidence, not automatic proof that the user's objective has been achieved. The orchestrator applies the relevant completion criteria.

## **9. Command architecture**

Commands represent requests to change the system.

```
class CommandType(StrEnum):    CREATE_TASK = "create_task"    CANCEL_TASK = "cancel_task"    MODIFY_TASK = "modify_task"    RETRY_TASK = "retry_task"    GET_TASK_STATUS = "get_task_status"    LIST_TASKS = "list_tasks"    GRANT_PERMISSION = "grant_permission"    REVOKE_PERMISSION = "revoke_permission"    MUTE = "mute"    UNMUTE = "unmute"    CANCEL_ALL = "cancel_all"
```

### **Command envelope**

```
class Command(BaseModel):    id: UUID    type: CommandType    correlation_id: UUID    source: str    payload: dict    created_at: datetime
```

The envelope is a common transport structure. Before execution, its payload must be validated against a command-specific schema.

For example:

```
class CreateTaskPayload(BaseModel):    title: str    objective: str    preferred_executor: str | None = None    priority: TaskPriority = TaskPriority.NORMAL    context_id: UUID | None = None
```

The conversational model may generate this request. The application—not the model—assigns trusted identity, permissions and operational state.

## **10. Event architecture**

Events represent facts about the system.

```
class EventType(StrEnum):    TASK_CREATED = "task.created"    TASK_STARTED = "task.started"    TASK_PROGRESS = "task.progress"    TASK_MODIFIED = "task.modified"    TASK_BLOCKED = "task.blocked"    TASK_COMPLETED = "task.completed"    TASK_FAILED = "task.failed"    TASK_INTERRUPTED = "task.interrupted"    TASK_CANCELLING = "task.cancelling"    TASK_CANCELLED = "task.cancelled"    AGENT_STARTED = "agent.started"    AGENT_STOPPED = "agent.stopped"    PERMISSION_REQUESTED = "permission.requested"    PERMISSION_GRANTED = "permission.granted"    PERMISSION_DENIED = "permission.denied"    PERMISSION_REVOKED = "permission.revoked"    VOICE_CONNECTED = "voice.connected"    VOICE_DISCONNECTED = "voice.disconnected"    ARTIFACT_CREATED = "artifact.created"
```

### **Event envelope**

```
class Event(BaseModel):    id: UUID    type: EventType    correlation_id: UUID    task_id: UUID | None = None    task_revision: int | None = None    attempt_id: UUID | None = None    source: str    payload: dict    occurred_at: datetime
```

### **Command versus event**

| Command                      | Event                             |
| ---------------------------- | --------------------------------- |
| Cancel this assignment       | Assignment cancellation requested |
| Create a research assignment | Research assignment created       |
| Grant filesystem permission  | Filesystem permission granted     |
| Start Claude Code            | Claude Code process started       |

Commands can be rejected. Events describe something that has actually occurred.

## **11. Internal Event Bus**

The Event Bus allows components to communicate without directly depending upon each other.

\#chatgpt-mermaid-\_r_240\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_240\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_240\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_240\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_240\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_240\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_240\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_240\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_240\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_240\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_240\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_240\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_240\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_240\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_240\_ p{margin:0;}#chatgpt-mermaid-\_r_240\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_240\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_240\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_240\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_240\_ .label text,#chatgpt-mermaid-\_r_240\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_240\_ .node rect,#chatgpt-mermaid-\_r_240\_ .node circle,#chatgpt-mermaid-\_r_240\_ .node ellipse,#chatgpt-mermaid-\_r_240\_ .node polygon,#chatgpt-mermaid-\_r_240\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_240\_ .rough-node .label text,#chatgpt-mermaid-\_r_240\_ .node .label text,#chatgpt-mermaid-\_r_240\_ .image-shape .label,#chatgpt-mermaid-\_r_240\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_240\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_240\_ .rough-node .label,#chatgpt-mermaid-\_r_240\_ .node .label,#chatgpt-mermaid-\_r_240\_ .image-shape .label,#chatgpt-mermaid-\_r_240\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_240\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_240\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_240\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_240\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_240\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_240\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_240\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_240\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_240\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_240\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_240\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_240\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_240\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_240\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_240\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_240\_ .icon-shape,#chatgpt-mermaid-\_r_240\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_240\_ .icon-shape p,#chatgpt-mermaid-\_r_240\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_240\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_240\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_240\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_240\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_240\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_240\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_240\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_240\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_240\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_240\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_240\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_240\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_240\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_240\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_240\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_240\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_240\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_240\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_240\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_240\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_240\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_240\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_240\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_240\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_240\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_240\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_240\_ .node rect,#chatgpt-mermaid-\_r_240\_ .node circle,#chatgpt-mermaid-\_r_240\_ .node ellipse,#chatgpt-mermaid-\_r_240\_ .node polygon,#chatgpt-mermaid-\_r_240\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_240\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_240\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_240\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_240\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_240\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Task OrchestratorEvent BusAgent ManagerExecution GatewayVoice SessionNotification ManagerAudit LoggerDiagnostics

For example, when Claude finishes an assignment, the Agent Manager emits an execution-result event. The orchestrator validates it and updates the task state. The Notification Manager then receives the confirmed task completion event.

Claude never independently speaks to the user.

### **MVP implementation**

| Mechanism                  | Selection                               |
| -------------------------- | --------------------------------------- |
| Event distribution         | `asyncio.Queue` with subscriber fan-out |
| Communication model        | Publish/subscribe                       |
| Event schema validation    | Pydantic                                |
| Critical event persistence | SQLite                                  |
| Duplicate handling         | Unique event and command identifiers    |
| Ordering                   | Per-task sequencing and revisions       |
| Queue limits               | Bounded queues                          |

We should not implement full event sourcing. The current task record remains the authoritative persisted state, supplemented by an event history.

Critical state updates and their associated persistent events should be committed together. The in-memory event bus alone must not be responsible for preserving important state.

## **12. System-wide engineering invariants**

These rules apply across the entire codebase.

| ID     | Invariant                                                                    |
| ------ | ---------------------------------------------------------------------------- |
| INV-01 | Every assignment has a unique identity.                                      |
| INV-02 | Every execution attempt belongs to exactly one assignment.                   |
| INV-03 | Every operational action requires an applicable permission.                  |
| INV-04 | Only the orchestrator controls task lifecycle transitions.                   |
| INV-05 | Stale execution results cannot overwrite newer revisions.                    |
| INV-06 | Cancelling a task cannot inadvertently cancel unrelated tasks.               |
| INV-07 | Conversation remains independent of background execution.                    |
| INV-08 | External agents cannot directly invoke spoken notifications.                 |
| INV-09 | Untrusted content cannot grant permissions.                                  |
| INV-10 | Consequential actions cannot be automatically repeated after a crash.        |
| INV-11 | Duplicate command delivery must not produce duplicate consequential actions. |
| INV-12 | Revoked permissions prevent further affected operations.                     |

These should be included in Kiro's steering documents and acceptance criteria.

## **13. Repository structure — Core domain**

```
src/voi/
├── core/
│   ├── __init__.py
│   ├── enums.py
│   ├── task.py
│   ├── attempt.py
│   ├── context.py
│   ├── result.py
│   ├── budget.py
│   ├── permission.py
│   ├── commands.py
│   ├── events.py
│   ├── errors.py
│   └── protocols.py
│
└── events/
    ├── bus.py
    └── subscribers.py

tests/
├── unit/
│   ├── test_domain_models.py
│   ├── test_task_transitions.py
│   └── test_event_bus.py
└── property/
    ├── test_task_invariants.py
    └── test_revision_isolation.py
```

The core domain must not import Gemini, Claude, PyObjC, SQLite or audio libraries.

External dependencies belong in the components that implement those capabilities.

## **14. Alternative Angles**

| Approach                  | Advantages                              | Disadvantages                          | Best Suited When            |
| ------------------------- | --------------------------------------- | -------------------------------------- | --------------------------- |
| Pydantic domain models    | Strong validation and serialisation     | Additional dependency                  | **Voi MVP — recommended**   |
| Python dataclasses        | Lightweight and native                  | Requires manual input validation       | Small deterministic systems |
| Full event sourcing       | Comprehensive historical reconstruction | Considerable implementation complexity | Large transactional systems |
| Unstructured dictionaries | Rapid initial implementation            | Weak contracts and difficult debugging | Disposable prototypes       |

Pydantic models with structured commands, authoritative state and an append-only event history provide sufficient engineering discipline without introducing disproportionate infrastructure.

## **15. Acceptance criteria**

Component 1 is complete when:

- Valid domain objects can be constructed and serialised.
- Malformed commands are rejected.
- Invalid task transitions are prevented.
- Duplicate consequential commands are handled safely.
- Outdated execution attempts cannot overwrite current results.
- Task events are distributed to their intended subscribers.
- Core domain tests run without API keys, network access or macOS permissions.

## **Low-Level Design Progress**

| Component                                        | Status   |
| ------------------------------------------------ | -------- |
| 1. Core domain models, commands and events       | Defined  |
| **2. Task Orchestrator and scheduler**           | **Next** |
| 3. Audio Manager and wake-word detection         | Pending  |
| 4. Realtime Voice Session                        | Pending  |
| 5. Conversation Controller                       | Pending  |
| 6. Execution Gateway and Tool Registry           | Pending  |
| 7. Agent Manager and Claude Code adapter         | Pending  |
| 8. macOS Context Manager                         | Pending  |
| 9. State Store and memory                        | Pending  |
| 10. Permission Engine                            | Pending  |
| 11. Notification Manager                         | Pending  |
| 12. Process Supervisor and application lifecycle | Pending  |

The code above constitutes preliminary implementation contracts, not a tested implementation. Detailed permission schemas, cancellation mechanics, persistence transactions and provider-specific contracts will be established in their respective components.

**Next: Task Orchestrator and Scheduler — the central execution engine of Voi.** We will define its asynchronous workers, scheduling policy, task lifecycle enforcement, cancellation tokens, execution isolation and dynamic redirection mechanisms.

### **Vocabulary of Note**

| Term          | Meaning                                                                | Example                                        |
| ------------- | ---------------------------------------------------------------------- | ---------------------------------------------- |
| Invariant     | A condition that must always remain true                               | "Task isolation is a system-wide invariant."   |
| Idempotency   | Repeating an operation without producing additional unintended effects | "Command processing must support idempotency." |
| Serialisation | Converting an object into a transferable or storable representation    | "Domain models must support serialisation."    |
| Fan-out       | Distributing information to multiple recipients                        | "The event bus supports subscriber fan-out."   |
