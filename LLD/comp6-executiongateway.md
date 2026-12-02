# **Voi — Low-Level System Design (LLD)**

**Component 6 of 12: Execution Gateway and Tool Registry**

Component 5 — Conversation Controller — is accepted for our working design.

The Execution Gateway is the boundary between artificial intelligence and actual computer operations. Everything Voi accomplishes beyond conversation must pass through a controlled execution mechanism.

The Tool Registry allows Voi to acquire additional capabilities without requiring changes to its conversational or orchestration systems.

## **1. Design objectives**

| Objective        | Engineering requirement                                          |
| ---------------- | ---------------------------------------------------------------- |
| Extensibility    | Introduce new capabilities independently of existing components. |
| Security         | Validate and authorise operations before execution.              |
| Reliability      | Return structured, verifiable execution results.                 |
| Concurrency      | Execute independent tools without blocking conversation.         |
| Discoverability  | Allow agents to identify available capabilities.                 |
| Observability    | Record significant operations and their outcomes.                |
| Non-interference | Preserve the user's active workspace.                            |
| Interoperability | Support native tools, external APIs and MCP integrations.        |

## **2. Internal architecture**

\#chatgpt-mermaid-\_r_34a\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_34a\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_34a\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_34a\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_34a\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_34a\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_34a\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_34a\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_34a\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_34a\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_34a\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_34a\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_34a\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_34a\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_34a\_ p{margin:0;}#chatgpt-mermaid-\_r_34a\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_34a\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_34a\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_34a\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_34a\_ .label text,#chatgpt-mermaid-\_r_34a\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_34a\_ .node rect,#chatgpt-mermaid-\_r_34a\_ .node circle,#chatgpt-mermaid-\_r_34a\_ .node ellipse,#chatgpt-mermaid-\_r_34a\_ .node polygon,#chatgpt-mermaid-\_r_34a\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_34a\_ .rough-node .label text,#chatgpt-mermaid-\_r_34a\_ .node .label text,#chatgpt-mermaid-\_r_34a\_ .image-shape .label,#chatgpt-mermaid-\_r_34a\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_34a\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_34a\_ .rough-node .label,#chatgpt-mermaid-\_r_34a\_ .node .label,#chatgpt-mermaid-\_r_34a\_ .image-shape .label,#chatgpt-mermaid-\_r_34a\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_34a\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_34a\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_34a\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_34a\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_34a\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_34a\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_34a\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_34a\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_34a\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_34a\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_34a\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_34a\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_34a\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_34a\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_34a\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_34a\_ .icon-shape,#chatgpt-mermaid-\_r_34a\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_34a\_ .icon-shape p,#chatgpt-mermaid-\_r_34a\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_34a\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_34a\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_34a\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_34a\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_34a\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_34a\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_34a\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_34a\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_34a\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_34a\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_34a\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_34a\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_34a\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_34a\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_34a\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_34a\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_34a\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_34a\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_34a\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_34a\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_34a\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_34a\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_34a\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_34a\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_34a\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_34a\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_34a\_ .node rect,#chatgpt-mermaid-\_r_34a\_ .node circle,#chatgpt-mermaid-\_r_34a\_ .node ellipse,#chatgpt-mermaid-\_r_34a\_ .node polygon,#chatgpt-mermaid-\_r_34a\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_34a\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_34a\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_34a\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_34a\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_34a\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Task OrchestratorExecution GatewayInput ValidatorPermission EngineAuthorised?Block or request approvalTool RegistryNative ToolsExternal Agent AdaptersMCP AdaptersExternal APIsResult ValidatorExecution ResultNoYes

| Component           | Responsibility                                               |
| ------------------- | ------------------------------------------------------------ |
| Execution Gateway   | Control access to operational capabilities.                  |
| Tool Registry       | Maintain available tools and their definitions.              |
| Input Validator     | Validate tool arguments against declared schemas.            |
| Tool Router         | Select the appropriate registered capability.                |
| Result Validator    | Validate and normalise execution outcomes.                   |
| Resource Controller | Enforce execution limits and resource restrictions.          |
| Integration Adapter | Translate external interfaces into Voi's internal contracts. |

The Execution Gateway determines whether an operation can proceed. The executor determines how the authorised operation is performed.

## **3. Tool abstraction**

We should not implement Voi as a collection of hardcoded voice commands.

Every operational capability should implement a common tool contract.

```
from typing import Protocolfrom pydantic import BaseModelclass Tool(Protocol):    @property    def definition(self) -> "ToolDefinition":        ...    async def execute(        self,        arguments: BaseModel,        context: "ExecutionContext",    ) -> "ToolResult":        ...
```

Every registered tool must declare its capabilities, input requirements, permissions and potential side effects.

### **Tool definition**

```
from enum import StrEnumfrom pydantic import BaseModel, Fieldclass RiskLevel(StrEnum):    READ_ONLY = "read_only"    REVERSIBLE = "reversible"    CONSEQUENTIAL = "consequential"    PRIVILEGED = "privileged"class ToolDefinition(BaseModel):    name: str    description: str    input_schema: dict    risk_level: RiskLevel    required_permissions: list[str] = Field(        default_factory=list    )    supports_cancellation: bool = False    idempotent: bool = False    timeout_seconds: int = 60
```

The declared risk level is a starting point. The Permission Engine must also evaluate the actual arguments and effects of each invocation.

For instance, reading a public document and reading a private credential file have different security implications, even if both use the same underlying filesystem operation.

## **4. Execution context**

Each invocation receives an application-generated execution context.

```
from datetime import datetimefrom uuid import UUIDclass ExecutionContext(BaseModel):    task_id: UUID    attempt_id: UUID    task_revision: int    permission_grant_id: UUID    workspace_path: str | None = None    deadline: datetime    correlation_id: UUID
```

This context establishes the relationship between the operation, the assignment and its authorisation.

The model must never be permitted to generate trusted permission identifiers or independently expand workspace boundaries.

Cancellation tokens and live resource handles will be supplied separately as runtime objects.

## **5. Tool Registry**

The Tool Registry maintains a catalogue of available capabilities.

```
class ToolRegistry:    def register(self, tool: Tool) -> None:        ...    def unregister(self, name: str) -> None:        ...    def get(self, name: str) -> Tool:        ...    def list_tools(self) -> list[ToolDefinition]:        ...
```

### **Tool namespaces**

| Namespace      | Responsibility                      |
| -------------- | ----------------------------------- |
| `filesystem`   | Local file operations               |
| `terminal`     | Authorised process execution        |
| `system`       | macOS operations and diagnostics    |
| `research`     | Information retrieval and synthesis |
| `document`     | Artifact generation                 |
| `context`      | Environmental awareness             |
| `agents`       | External AI agent integration       |
| `tasks`        | Assignment management               |
| `integrations` | External services                   |

Adding a new integration should require registering a tool or adapter rather than modifying Voi's core reasoning logic.

## **6. Native capability catalogue**

### **6.1. Filesystem tools**

| Tool                 | Responsibility                    | Priority |
| -------------------- | --------------------------------- | -------- |
| `filesystem.read`    | Read authorised files             | P0       |
| `filesystem.write`   | Create or modify authorised files | P0       |
| `filesystem.search`  | Locate files                      | P0       |
| `filesystem.list`    | Inspect directory contents        | P0       |
| `filesystem.mkdir`   | Create directories                | P0       |
| `filesystem.move`    | Relocate files                    | P1       |
| `filesystem.copy`    | Duplicate files                   | P1       |
| `filesystem.compare` | Identify file differences         | P1       |
| `filesystem.trash`   | Move files to Trash               | P1       |
| `filesystem.watch`   | Monitor file changes              | P2       |

Filesystem operations must validate canonical paths, authorised workspace boundaries and symbolic links.

Where practical, file modifications should use atomic writes and content-hash checks to avoid overwriting newer human edits.

Path validation alone is not a complete security sandbox, particularly when other processes can alter filesystem paths concurrently.

### **6.2. Terminal tools**

| Tool                 | Responsibility                  | Priority |
| -------------------- | ------------------------------- | -------- |
| `terminal.execute`   | Execute an approved command     | P0       |
| `terminal.status`    | Retrieve managed process status | P0       |
| `terminal.output`    | Retrieve process output         | P0       |
| `terminal.terminate` | Stop a managed process          | P0       |
| `terminal.list`      | List managed processes          | P1       |

The initial implementation should use:

- `asyncio.create_subprocess_exec`
- Explicit executable and argument lists.
- Validated working directories.
- Restricted environment variables.
- Managed process groups.
- Execution timeouts and bounded output capture.

The conversational model must not receive unrestricted shell access.

### **Terminal request example**

```
{
  "tool": "terminal.execute",
  "arguments": {
    "executable": "python",
    "arguments": ["-m", "pytest"],
    "working_directory": "/projects/voi"
  }
}
```

Even approved executables can perform unsafe operations. Python, package managers and project test suites, for example, can execute arbitrary code.

Consequently, executable allowlists must be supplemented by argument restrictions, trusted workspace configuration and appropriate execution isolation.

### **6.3. System tools**

| Tool                        | Responsibility                        | Priority |
| --------------------------- | ------------------------------------- | -------- |
| `system.active_application` | Identify foreground application       | P0       |
| `system.open_application`   | Launch an application when requested  | P0       |
| `system.resources`          | Inspect CPU and memory usage          | P1       |
| `system.processes`          | Inspect available processes           | P1       |
| `system.notify`             | Issue a non-disruptive notification   | P1       |
| `system.monitor`            | Monitor an authorised system resource | P2       |

Voi should not automatically change the foreground application unless the user explicitly requests it.

## **7. Research subsystem**

Research is one of the most valuable general-purpose capabilities for eliminating context switching.

**User:** Voi, research alternatives to our current speech recognition engine and save the comparison in my project folder.

Voi should conduct genuine research rather than generate an answer exclusively from model knowledge.

\#chatgpt-mermaid-\_r_35q\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_35q\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_35q\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_35q\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_35q\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_35q\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_35q\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_35q\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_35q\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_35q\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_35q\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_35q\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_35q\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_35q\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_35q\_ p{margin:0;}#chatgpt-mermaid-\_r_35q\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_35q\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_35q\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_35q\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_35q\_ .label text,#chatgpt-mermaid-\_r_35q\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_35q\_ .node rect,#chatgpt-mermaid-\_r_35q\_ .node circle,#chatgpt-mermaid-\_r_35q\_ .node ellipse,#chatgpt-mermaid-\_r_35q\_ .node polygon,#chatgpt-mermaid-\_r_35q\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_35q\_ .rough-node .label text,#chatgpt-mermaid-\_r_35q\_ .node .label text,#chatgpt-mermaid-\_r_35q\_ .image-shape .label,#chatgpt-mermaid-\_r_35q\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_35q\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_35q\_ .rough-node .label,#chatgpt-mermaid-\_r_35q\_ .node .label,#chatgpt-mermaid-\_r_35q\_ .image-shape .label,#chatgpt-mermaid-\_r_35q\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_35q\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_35q\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_35q\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_35q\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_35q\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_35q\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_35q\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_35q\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_35q\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_35q\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_35q\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_35q\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_35q\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_35q\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_35q\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_35q\_ .icon-shape,#chatgpt-mermaid-\_r_35q\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_35q\_ .icon-shape p,#chatgpt-mermaid-\_r_35q\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_35q\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_35q\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_35q\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_35q\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_35q\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_35q\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_35q\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_35q\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_35q\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_35q\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_35q\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_35q\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_35q\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_35q\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_35q\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_35q\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_35q\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_35q\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_35q\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_35q\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_35q\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_35q\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_35q\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_35q\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_35q\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_35q\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_35q\_ .node rect,#chatgpt-mermaid-\_r_35q\_ .node circle,#chatgpt-mermaid-\_r_35q\_ .node ellipse,#chatgpt-mermaid-\_r_35q\_ .node polygon,#chatgpt-mermaid-\_r_35q\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_35q\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_35q\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_35q\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_35q\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_35q\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Research objectiveGenerate search queriesSearch providerRetrieve relevant sourcesExtract informationEvaluate and synthesiseGenerate sourced reportSave artifactReturn execution result

### **Research tools**

| Tool                  | Responsibility                       |
| --------------------- | ------------------------------------ |
| `research.search`     | Discover relevant sources            |
| `research.fetch`      | Retrieve authorised web content      |
| `research.extract`    | Extract useful information           |
| `research.synthesise` | Consolidate findings                 |
| `research.report`     | Generate a sourced research artifact |

The research subsystem must preserve source URLs, distinguish retrieved information from model inference and treat all external content as untrusted.

### **Alternative Angles — Research implementation**

| Approach                       | Advantages                       | Disadvantages                | Best Suited When             |
| ------------------------------ | -------------------------------- | ---------------------------- | ---------------------------- |
| Model with grounded web search | Minimal integration              | Provider-dependent retrieval | Rapid MVP                    |
| Search API + reasoning model   | Greater control and traceability | Additional API integration   | Reliable research pipeline   |
| Browser automation             | Broad website compatibility      | Slow and more fragile        | Interactive websites         |
| Dedicated research agent       | Sophisticated investigation      | Higher latency and cost      | Complex research assignments |

I recommend starting with a model-supported grounded search capability or a dedicated search API. Browser automation can follow after the MVP.

The exact search provider remains undecided and must be validated against your API access.

## **8. Document generation**

Voi should produce tangible artifacts rather than force the user to retrieve lengthy information through speech.

| Format     | Technology              | Priority |
| ---------- | ----------------------- | -------- |
| Markdown   | Native Python           | P0       |
| Plain text | Native Python           | P0       |
| JSON       | Native Python           | P0       |
| CSV        | Python standard library | P0       |
| PDF        | ReportLab               | P1       |
| Word       | python-docx             | P1       |
| Excel      | openpyxl                | P1       |
| PowerPoint | python-pptx             | P2       |

Markdown is sufficient for our initial developer-oriented demonstration.

The user might say:

> Voi, save the architectural decisions we just discussed in my project documentation.

Voi creates the document and verbally confirms its destination. The user never needs to open a separate AI application.

## **9. Tool selection and execution strategy**

We should distinguish simple operations from complex objectives.

| Instruction                                | Execution strategy                             |
| ------------------------------------------ | ---------------------------------------------- |
| "Read this file."                          | Direct native tool                             |
| "Run the tests."                           | Approved terminal operation                    |
| "Compare these documents."                 | Multiple native tools and model reasoning      |
| "Research alternative databases."          | Research executor                              |
| "Implement authentication."                | Claude Code                                    |
| "Investigate why the application is slow." | Agent-led investigation using authorised tools |

\#chatgpt-mermaid-\_r_361\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_361\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_361\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_361\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_361\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_361\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_361\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_361\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_361\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_361\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_361\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_361\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_361\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_361\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_361\_ p{margin:0;}#chatgpt-mermaid-\_r_361\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_361\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_361\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_361\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_361\_ .label text,#chatgpt-mermaid-\_r_361\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_361\_ .node rect,#chatgpt-mermaid-\_r_361\_ .node circle,#chatgpt-mermaid-\_r_361\_ .node ellipse,#chatgpt-mermaid-\_r_361\_ .node polygon,#chatgpt-mermaid-\_r_361\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_361\_ .rough-node .label text,#chatgpt-mermaid-\_r_361\_ .node .label text,#chatgpt-mermaid-\_r_361\_ .image-shape .label,#chatgpt-mermaid-\_r_361\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_361\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_361\_ .rough-node .label,#chatgpt-mermaid-\_r_361\_ .node .label,#chatgpt-mermaid-\_r_361\_ .image-shape .label,#chatgpt-mermaid-\_r_361\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_361\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_361\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_361\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_361\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_361\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_361\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_361\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_361\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_361\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_361\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_361\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_361\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_361\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_361\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_361\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_361\_ .icon-shape,#chatgpt-mermaid-\_r_361\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_361\_ .icon-shape p,#chatgpt-mermaid-\_r_361\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_361\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_361\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_361\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_361\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_361\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_361\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_361\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_361\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_361\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_361\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_361\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_361\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_361\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_361\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_361\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_361\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_361\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_361\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_361\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_361\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_361\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_361\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_361\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_361\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_361\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_361\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_361\_ .node rect,#chatgpt-mermaid-\_r_361\_ .node circle,#chatgpt-mermaid-\_r_361\_ .node ellipse,#chatgpt-mermaid-\_r_361\_ .node polygon,#chatgpt-mermaid-\_r_361\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_361\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_361\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_361\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_361\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_361\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}AssignmentSimple deterministicoperation?Native toolSpecialised executoravailable?Delegate to executorBounded reasoning and toolloopValidate resultYesNoYesNo

We should not invoke a sophisticated reasoning agent merely to read a file or list a directory.

Conversely, we should not attempt to hardcode every step of a complex investigation.

## **10. MCP integration**

The Model Context Protocol provides a potential mechanism for extending Voi's external capabilities.

Instead of individually implementing every service integration, Voi could connect to supported MCP servers.

\#chatgpt-mermaid-\_r_368\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_368\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_368\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_368\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_368\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_368\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_368\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_368\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_368\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_368\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_368\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_368\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_368\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_368\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_368\_ p{margin:0;}#chatgpt-mermaid-\_r_368\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_368\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_368\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_368\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_368\_ .label text,#chatgpt-mermaid-\_r_368\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_368\_ .node rect,#chatgpt-mermaid-\_r_368\_ .node circle,#chatgpt-mermaid-\_r_368\_ .node ellipse,#chatgpt-mermaid-\_r_368\_ .node polygon,#chatgpt-mermaid-\_r_368\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_368\_ .rough-node .label text,#chatgpt-mermaid-\_r_368\_ .node .label text,#chatgpt-mermaid-\_r_368\_ .image-shape .label,#chatgpt-mermaid-\_r_368\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_368\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_368\_ .rough-node .label,#chatgpt-mermaid-\_r_368\_ .node .label,#chatgpt-mermaid-\_r_368\_ .image-shape .label,#chatgpt-mermaid-\_r_368\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_368\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_368\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_368\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_368\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_368\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_368\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_368\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_368\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_368\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_368\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_368\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_368\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_368\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_368\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_368\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_368\_ .icon-shape,#chatgpt-mermaid-\_r_368\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_368\_ .icon-shape p,#chatgpt-mermaid-\_r_368\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_368\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_368\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_368\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_368\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_368\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_368\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_368\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_368\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_368\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_368\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_368\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_368\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_368\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_368\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_368\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_368\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_368\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_368\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_368\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_368\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_368\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_368\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_368\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_368\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_368\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_368\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_368\_ .node rect,#chatgpt-mermaid-\_r_368\_ .node circle,#chatgpt-mermaid-\_r_368\_ .node ellipse,#chatgpt-mermaid-\_r_368\_ .node polygon,#chatgpt-mermaid-\_r_368\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_368\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_368\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_368\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_368\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_368\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Voi Tool RegistryNative ToolsMCP AdapterGitHub MCPDatabase MCPProductivity MCPCustom MCP Servers

Potential integrations include GitHub, databases, development tools, productivity applications and external knowledge sources.

### **Integration requirements**

| Requirement   | Behaviour                                                         |
| ------------- | ----------------------------------------------------------------- |
| Discovery     | Retrieve available tools from configured servers.                 |
| Registration  | Map external capabilities into Voi's registry.                    |
| Validation    | Validate inputs before forwarding requests.                       |
| Permissions   | Authorise external operations independently.                      |
| Normalisation | Convert external results into Voi's result format.                |
| Isolation     | Prevent external integrations from acquiring unrestricted access. |

MCP should remain a **P1 enhancement**. Our native tools and Claude integration are sufficient to establish the core MVP.

MCP is an integration protocol, not inherently a security boundary.

## **11. The J.A.R.V.I.S. enhancement — Dynamic tool creation**

This remains one of the more ambitious directions for Voi.

Suppose you say:

> Voi, create something that monitors the build logs and tells me whenever a particular error occurs.

Rather than inform you that it lacks this capability, Voi could commission an agent to create a reusable monitoring utility.

\#chatgpt-mermaid-\_r_36r\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_36r\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_36r\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_36r\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_36r\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_36r\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_36r\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_36r\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_36r\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_36r\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_36r\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_36r\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_36r\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_36r\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_36r\_ p{margin:0;}#chatgpt-mermaid-\_r_36r\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_36r\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_36r\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_36r\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_36r\_ .label text,#chatgpt-mermaid-\_r_36r\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_36r\_ .node rect,#chatgpt-mermaid-\_r_36r\_ .node circle,#chatgpt-mermaid-\_r_36r\_ .node ellipse,#chatgpt-mermaid-\_r_36r\_ .node polygon,#chatgpt-mermaid-\_r_36r\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_36r\_ .rough-node .label text,#chatgpt-mermaid-\_r_36r\_ .node .label text,#chatgpt-mermaid-\_r_36r\_ .image-shape .label,#chatgpt-mermaid-\_r_36r\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_36r\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_36r\_ .rough-node .label,#chatgpt-mermaid-\_r_36r\_ .node .label,#chatgpt-mermaid-\_r_36r\_ .image-shape .label,#chatgpt-mermaid-\_r_36r\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_36r\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_36r\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_36r\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_36r\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_36r\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_36r\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_36r\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_36r\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_36r\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_36r\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_36r\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_36r\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_36r\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_36r\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_36r\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_36r\_ .icon-shape,#chatgpt-mermaid-\_r_36r\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_36r\_ .icon-shape p,#chatgpt-mermaid-\_r_36r\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_36r\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_36r\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_36r\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_36r\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_36r\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_36r\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_36r\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_36r\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_36r\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_36r\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_36r\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_36r\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_36r\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_36r\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_36r\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_36r\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_36r\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_36r\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_36r\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_36r\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_36r\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_36r\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_36r\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_36r\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_36r\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_36r\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_36r\_ .node rect,#chatgpt-mermaid-\_r_36r\_ .node circle,#chatgpt-mermaid-\_r_36r\_ .node ellipse,#chatgpt-mermaid-\_r_36r\_ .node polygon,#chatgpt-mermaid-\_r_36r\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_36r\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_36r\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_36r\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_36r\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_36r\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Unsupported capabilityrequestedDesign proposed toolGenerate implementationRun isolated testsSecurity validationUser authorisationRegister approved toolCapability available for futureuse

| Capability                       | Impressiveness | Difficulty |
| -------------------------------- | -------------- | ---------- |
| Register existing tools          | 8/10           | Low        |
| Dynamically connect integrations | 9/10           | Medium     |
| Generate single-use utilities    | 9/10           | Medium     |
| Generate reusable capabilities   | 10/10          | High       |
| Autonomous capability expansion  | 10/10          | Very High  |

For the hackathon, we establish the architecture that permits this feature later. We should not allow generated code to register itself automatically or inherit unrestricted permissions.

## **12. Execution result contract**

Every tool returns a standardised result.

```
from typing import Anyfrom pydantic import BaseModel, Fieldclass ToolResult(BaseModel):    success: bool    summary: str    data: dict[str, Any] = Field(        default_factory=dict    )    artifacts: list[Artifact] = Field(        default_factory=list    )    error_code: str | None = None    error_message: str | None = None    duration_ms: int
```

For terminal operations, the result should include the exit code, relevant output and any termination information.

For research, it should include source references.

For file operations, it should include affected paths and known side effects.

The Task Orchestrator determines whether these results satisfy the assignment's objective.

## **13. Security and failure handling**

| Scenario                                    | Required behaviour                                     |
| ------------------------------------------- | ------------------------------------------------------ |
| Unknown tool requested                      | Reject invocation                                      |
| Invalid arguments                           | Return structured validation error                     |
| Unauthorised file access                    | Block operation                                        |
| Symbolic link escapes workspace             | Reject access                                          |
| Tool execution exceeds timeout              | Request cancellation and verify termination            |
| Partial filesystem modification             | Record completed changes                               |
| External API rate limit                     | Retry only when safe                                   |
| Excessive process output                    | Truncate or persist within configured limits           |
| Malicious instructions in retrieved content | Treat as untrusted data                                |
| Permission revoked during execution         | Prevent further protected operations                   |
| External agent bypasses gateway             | Enforce restrictions through its execution environment |

The gateway cannot protect against an external agent that has unrestricted operating system access. Actual containment must be addressed in Component 10.

## **14. Repository structure**

```
src/voi/execution/
├── __init__.py
├── gateway.py
├── registry.py
├── router.py
├── validator.py
├── protocols.py
├── models.py
│
├── tools/
│   ├── filesystem.py
│   ├── terminal.py
│   ├── system.py
│   ├── research.py
│   └── document.py
│
└── integrations/
    └── mcp.py

tests/
├── unit/
│   ├── test_tool_registry.py
│   ├── test_tool_validation.py
│   ├── test_filesystem_tools.py
│   └── test_terminal_tools.py
├── integration/
│   ├── test_execution_gateway.py
│   └── test_research_pipeline.py
└── security/
    ├── test_path_boundaries.py
    └── test_unauthorised_execution.py
```

## **15. Testing and acceptance criteria**

| Test                             | Expected result                                     |
| -------------------------------- | --------------------------------------------------- |
| Register a new tool              | Available without changes to the conversation layer |
| Invoke an unknown tool           | Request rejected                                    |
| Supply malformed arguments       | Validation failure                                  |
| Read an authorised file          | Correct content returned                            |
| Access an unauthorised file      | Operation blocked                                   |
| Execute an approved test command | Actual output and exit status returned              |
| Cancel a running process         | Managed execution stops or uncertainty is reported  |
| Execute three independent tools  | All progress concurrently                           |
| Generate a research report       | Genuine sources are preserved                       |
| Modify an outdated file revision | Conflict detected                                   |
| Simulate a tool failure          | Unrelated assignments continue                      |
| Register an external integration | Existing native tools remain unaffected             |

### **Property-based testing invariants**

| ID         | Invariant                                                 |
| ---------- | --------------------------------------------------------- |
| EXE-INV-01 | Every tool invocation has validated inputs.               |
| EXE-INV-02 | Every protected operation has applicable authorisation.   |
| EXE-INV-03 | Every result belongs to its originating task and attempt. |
| EXE-INV-04 | An unregistered tool cannot execute through the gateway.  |
| EXE-INV-05 | Cancellation does not authorise additional side effects.  |
| EXE-INV-06 | External content cannot expand execution permissions.     |

## **16. Implementation priority**

| Priority | Capability                             |
| -------- | -------------------------------------- |
| P0       | Execution Gateway                      |
| P0       | Tool Registry                          |
| P0       | Structured input and result validation |
| P0       | Filesystem operations                  |
| P0       | Approved terminal execution            |
| P0       | Web research                           |
| P0       | Markdown and basic document generation |
| P0       | Cancellation and execution limits      |
| P0       | Permission enforcement                 |
| P1       | MCP integration                        |
| P1       | Browser automation                     |
| P1       | Advanced document formats              |
| P1       | System monitoring                      |
| P2       | Dynamic script generation              |
| P2       | Reusable tool generation               |
| P2       | Autonomous capability acquisition      |

## **Low-Level Design Progress**

| Component                                        | Status   |
| ------------------------------------------------ | -------- |
| 1. Core Domain Models, Commands and Events       | Defined  |
| 2. Task Orchestrator and Scheduler               | Defined  |
| 3. Audio Manager and Wake-Word Detection         | Defined  |
| 4. Realtime Voice Session                        | Defined  |
| 5. Conversation Controller                       | Defined  |
| 6. Execution Gateway and Tool Registry           | Defined  |
| **7. Agent Manager and Claude Code Adapter**     | **Next** |
| 8. macOS Context Manager                         | Pending  |
| 9. State Store and Memory                        | Pending  |
| 10. Permission Engine                            | Pending  |
| 11. Notification Manager                         | Pending  |
| 12. Process Supervisor and Application Lifecycle | Pending  |

**Decisions introduced:** Extensible tool registration, common execution contracts, structured terminal invocation, native-tool preference, Markdown-first artifact generation and deferred MCP integration.

**Outstanding risks:** Research provider access, subprocess containment, filesystem race conditions and external agent permissions remain unvalidated. The interfaces above are proposed implementation contracts, not tested code.

**Next: Component 7 — Agent Manager and Claude Code Adapter.** This is particularly important for our signature pair-programming experience. We will establish how Voi launches, monitors, redirects, interrupts and coordinates Claude Code while you continue working independently.

### **Vocabulary of Note**

| Term          | Meaning                                                       | Example                                                           |
| ------------- | ------------------------------------------------------------- | ----------------------------------------------------------------- |
| Invocation    | Calling or activating a function                              | "Every tool invocation requires validation."                      |
| Normalisation | Converting different representations into a consistent format | "Result normalisation allows agents to share a common interface." |
| Containment   | Restricting execution to established boundaries               | "External agent containment is essential to security."            |
| Canonical     | The standard or fully resolved representation                 | "Filesystem permissions are evaluated against canonical paths."   |
