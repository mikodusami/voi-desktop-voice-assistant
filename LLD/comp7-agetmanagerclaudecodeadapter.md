# **Voi — Low-Level System Design (LLD)**

**Component 7 of 12: Agent Manager and Claude Code Adapter**

Component 6 — Execution Gateway and Tool Registry — is accepted for our working design.

The Agent Manager is what allows Voi to become an intelligence layer above existing AI systems rather than merely another AI assistant.

The user should be able to control Claude Code entirely through natural speech while continuing to program independently.

## **1. Design objectives**

| Objective           | Engineering requirement                                      |
| ------------------- | ------------------------------------------------------------ |
| Delegation          | Translate user objectives into executable agent assignments. |
| Independence        | Agents execute without blocking conversation.                |
| Interoperability    | Support additional AI agents through common interfaces.      |
| Session continuity  | Maintain independent agent sessions.                         |
| Observability       | Monitor agent activity and retrieve meaningful progress.     |
| Controllability     | Interrupt, cancel and redirect assignments.                  |
| Workspace isolation | Prevent agents from interfering with the user's active work. |
| Accountability      | Track changes, resource consumption and execution outcomes.  |
| Security            | Restrict agents to their delegated authority.                |

**Primary integration:** Claude Agent SDK for Python, with a programmatic Claude Code CLI adapter as a fallback.

## **2. Internal architecture**

\#chatgpt-mermaid-\_r_38c\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_38c\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_38c\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_38c\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_38c\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_38c\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_38c\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_38c\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_38c\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_38c\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_38c\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_38c\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_38c\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_38c\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_38c\_ p{margin:0;}#chatgpt-mermaid-\_r_38c\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_38c\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_38c\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_38c\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_38c\_ .label text,#chatgpt-mermaid-\_r_38c\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_38c\_ .node rect,#chatgpt-mermaid-\_r_38c\_ .node circle,#chatgpt-mermaid-\_r_38c\_ .node ellipse,#chatgpt-mermaid-\_r_38c\_ .node polygon,#chatgpt-mermaid-\_r_38c\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_38c\_ .rough-node .label text,#chatgpt-mermaid-\_r_38c\_ .node .label text,#chatgpt-mermaid-\_r_38c\_ .image-shape .label,#chatgpt-mermaid-\_r_38c\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_38c\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_38c\_ .rough-node .label,#chatgpt-mermaid-\_r_38c\_ .node .label,#chatgpt-mermaid-\_r_38c\_ .image-shape .label,#chatgpt-mermaid-\_r_38c\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_38c\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_38c\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_38c\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_38c\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_38c\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_38c\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_38c\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_38c\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_38c\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_38c\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_38c\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_38c\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_38c\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_38c\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_38c\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_38c\_ .icon-shape,#chatgpt-mermaid-\_r_38c\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_38c\_ .icon-shape p,#chatgpt-mermaid-\_r_38c\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_38c\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_38c\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_38c\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_38c\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_38c\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_38c\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_38c\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_38c\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_38c\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_38c\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_38c\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_38c\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_38c\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_38c\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_38c\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_38c\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_38c\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_38c\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_38c\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_38c\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_38c\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_38c\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_38c\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_38c\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_38c\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_38c\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_38c\_ .node rect,#chatgpt-mermaid-\_r_38c\_ .node circle,#chatgpt-mermaid-\_r_38c\_ .node ellipse,#chatgpt-mermaid-\_r_38c\_ .node polygon,#chatgpt-mermaid-\_r_38c\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_38c\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_38c\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_38c\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_38c\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_38c\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Task OrchestratorAgent ManagerAgent RegistryClaude Code AdapterResearch Agent AdapterFuture Agent AdaptersAgent Session ManagerWorkspace ManagerAgent Event NormaliserProcess SupervisorPermission EnforcementEvent BusNotification Manager

| Component         | Responsibility                                               |
| ----------------- | ------------------------------------------------------------ |
| Agent Manager     | Coordinate external AI agents.                               |
| Agent Registry    | Maintain supported agent types and capabilities.             |
| Agent Adapter     | Translate Voi's requests into provider-specific operations.  |
| Session Manager   | Associate execution attempts with agent sessions.            |
| Workspace Manager | Prepare isolated working directories.                        |
| Event Normaliser  | Convert provider-specific events into Voi's internal format. |
| Result Collector  | Collect execution results, changes and artifacts.            |

Individual agents cannot directly access Voi's microphone, speaker, conversational state or unrelated assignments.

## **3. Claude Code integration strategy**

Anthropic's Agent SDK exposes the capabilities required for our integration, including streaming messages, session continuation, interruption, permission callbacks and execution monitoring.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://code.claude.com&sz=32)

Claude Code Docs+1

### **Alternative Angles**

| Approach                      | Advantages                                                | Disadvantages                                  | Best Suited When          |
| ----------------------------- | --------------------------------------------------------- | ---------------------------------------------- | ------------------------- |
| Claude Agent SDK              | Structured events, session control, permission management | Requires runtime API access                    | **Voi MVP — recommended** |
| Claude Code CLI               | Simple subprocess integration                             | More manual session and event management       | Fallback implementation   |
| Direct Claude API             | Maximum architectural control                             | Requires implementing the agent execution loop | Custom agents             |
| Terminal interface automation | Can interact with existing terminal sessions              | Fragile and difficult to validate              | Avoid for MVP             |

We should use the Agent SDK rather than simulate keystrokes or scrape Claude Code's interactive terminal interface.

Anthropic recommends API-key authentication for products built using the Agent SDK. Your existing Claude development credits should not be assumed to cover Voi's runtime usage.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://code.claude.com&sz=32)

Claude Code Docs

## **4. Agent registry**

Every supported agent must advertise its capabilities.

```
class AgentDefinition(BaseModel):    id: str    name: str    provider: str    supports_streaming: bool = True    supports_cancellation: bool = True    supports_live_redirection: bool = False    supports_session_resume: bool = False    requires_workspace: bool = False    supports_file_modification: bool = False
```

### **Initial registry**

| Agent                   | Responsibility                                    | Priority                           |
| ----------------------- | ------------------------------------------------- | ---------------------------------- |
| Claude Code             | Software engineering and code investigation       | P0                                 |
| Research Agent          | Web research and information synthesis            | P0                                 |
| General Reasoning Agent | Analysis, planning and document preparation       | P1                                 |
| Codex                   | Independent coding and review                     | P1                                 |
| Kiro                    | Specification-driven development and verification | P1, subject to integration support |
| Custom Agents           | User-defined specialised capabilities             | P2                                 |

The Agent Manager must not assume that every provider offers equivalent capabilities.

## **5. Common agent interface**

```
from typing import Protocol, AsyncIteratorclass AgentAdapter(Protocol):    async def start(        self,        request: AgentRequest,    ) -> AgentHandle:        ...    def events(        self,        handle: AgentHandle,    ) -> AsyncIterator[AgentEvent]:        ...    async def interrupt(        self,        handle: AgentHandle,    ) -> None:        ...    async def redirect(        self,        handle: AgentHandle,        instruction: str,    ) -> None:        ...    async def close(        self,        handle: AgentHandle,    ) -> None:        ...
```

Provider-specific functionality remains encapsulated within its adapter.

For example, introducing Codex should require a new adapter rather than modifications to the task scheduler or voice subsystem.

## **6. Agent execution request**

Every assignment delegated to an external agent must include sufficient context, explicit constraints and a defined objective.

```
class AgentRequest(BaseModel):    task_id: UUID    attempt_id: UUID    task_revision: int    objective: str    workspace_path: str    constraints: list[str]    allowed_tools: list[str]    permission_grant_id: UUID    max_turns: int    timeout_seconds: int    max_cost_usd: float | None = None
```

### **Example assignment**

```
{
  "objective": "Investigate the authentication failure",
  "workspace_path": "/projects/voi",
  "constraints": [
    "Do not modify existing source files",
    "Do not install dependencies",
    "Return findings with file references"
  ],
  "allowed_tools": [
    "Read",
    "Glob",
    "Grep"
  ],
  "max_turns": 20,
  "timeout_seconds": 600
}
```

The agent receives the relevant working context rather than the user's entire conversation with Voi.

Tool permissions must be derived from the application's authorised scope, not from unrestricted model-generated instructions.

## **7. Claude Code adapter**

### **7.1. Initial SDK integration**

```
from claude_agent_sdk import (    ClaudeSDKClient,    ClaudeAgentOptions,    ResultMessage,)async def run_agent(request: AgentRequest):    options = ClaudeAgentOptions(        cwd=request.workspace_path,        tools=request.allowed_tools,        permission_mode="default",        setting_sources=[],        max_turns=request.max_turns,        max_budget_usd=request.max_cost_usd,    )    async with ClaudeSDKClient(options=options) as client:        await client.query(request.objective)        async for message in client.receive_response():            if isinstance(message, ResultMessage):                return message
```

This illustrates the basic integration, not the complete production adapter. Permission hooks, timeout enforcement, cancellation, event normalisation and restricted execution must be added before enabling consequential operations.

Anthropic documents `ClaudeSDKClient` as an interface for interactive, multi-turn agent sessions with interruption support. Explicitly configuring `setting_sources=[]` also helps avoid unintentionally inheriting personal Claude Code settings.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://code.claude.com&sz=32)

Claude Code Docs+1

### **7.2. Agent execution modes**

| Mode           | Behaviour                             | Example                     |
| -------------- | ------------------------------------- | --------------------------- |
| Investigation  | Read and analyse without modification | Find the authentication bug |
| Implementation | Modify authorised workspace files     | Implement authentication    |
| Review         | Examine changes and identify problems | Review the latest changes   |
| Verification   | Execute approved tests and checks     | Verify the implementation   |
| Planning       | Develop an implementation strategy    | Design the database schema  |

Voi should select the narrowest execution mode appropriate to the user's instruction.

## **8. Agent session management**

Every execution attempt must have a distinct, traceable relationship with its external agent session.

\#chatgpt-mermaid-\_r_3ag\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3ag\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3ag\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3ag\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3ag\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ag\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3ag\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3ag\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3ag\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3ag\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3ag\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3ag\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ag\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ag\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3ag\_ p{margin:0;}#chatgpt-mermaid-\_r_3ag\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ag\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ag\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ag\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3ag\_ .label text,#chatgpt-mermaid-\_r_3ag\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ag\_ .node rect,#chatgpt-mermaid-\_r_3ag\_ .node circle,#chatgpt-mermaid-\_r_3ag\_ .node ellipse,#chatgpt-mermaid-\_r_3ag\_ .node polygon,#chatgpt-mermaid-\_r_3ag\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3ag\_ .rough-node .label text,#chatgpt-mermaid-\_r_3ag\_ .node .label text,#chatgpt-mermaid-\_r_3ag\_ .image-shape .label,#chatgpt-mermaid-\_r_3ag\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3ag\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3ag\_ .rough-node .label,#chatgpt-mermaid-\_r_3ag\_ .node .label,#chatgpt-mermaid-\_r_3ag\_ .image-shape .label,#chatgpt-mermaid-\_r_3ag\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3ag\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3ag\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ag\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ag\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3ag\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3ag\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3ag\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3ag\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3ag\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3ag\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3ag\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ag\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ag\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3ag\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ag\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3ag\_ .icon-shape,#chatgpt-mermaid-\_r_3ag\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3ag\_ .icon-shape p,#chatgpt-mermaid-\_r_3ag\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3ag\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3ag\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3ag\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3ag\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3ag\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3ag\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3ag\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3ag\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3ag\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ag\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3ag\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3ag\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3ag\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ag\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3ag\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3ag\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ag\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3ag\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3ag\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ag\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3ag\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ag\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3ag\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3ag\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3ag\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3ag\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3ag\_ .node rect,#chatgpt-mermaid-\_r_3ag\_ .node circle,#chatgpt-mermaid-\_r_3ag\_ .node ellipse,#chatgpt-mermaid-\_r_3ag\_ .node polygon,#chatgpt-mermaid-\_r_3ag\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3ag\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3ag\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3ag\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3ag\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ag\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}TaskExecution AttemptClaude SessionMessage StreamIsolated WorkspacePermission ScopeExecution Result

### **Session record**

| Attribute           | Example                          |
| ------------------- | -------------------------------- |
| Voi task ID         | `task_001`                       |
| Attempt ID          | `attempt_003`                    |
| Task revision       | 2                                |
| External session ID | Provider-generated identifier    |
| Agent               | Claude Code                      |
| Workspace           | Isolated authentication worktree |
| Status              | Running                          |
| Start time          | 8:46 PM                          |
| Execution mode      | Implementation                   |
| Consumption         | Provider-reported usage          |

One Voi conversation can control numerous independent Claude sessions.

Ending the Voi conversation must not close those sessions automatically.

## **9. Streaming agent events**

The Agent Manager should continuously consume structured events from active agents.

\#chatgpt-mermaid-\_r_3an\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3an\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3an\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3an\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3an\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3an\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3an\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3an\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3an\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3an\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3an\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3an\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3an\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3an\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3an\_ p{margin:0;}#chatgpt-mermaid-\_r_3an\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3an\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3an\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3an\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3an\_ .label text,#chatgpt-mermaid-\_r_3an\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3an\_ .node rect,#chatgpt-mermaid-\_r_3an\_ .node circle,#chatgpt-mermaid-\_r_3an\_ .node ellipse,#chatgpt-mermaid-\_r_3an\_ .node polygon,#chatgpt-mermaid-\_r_3an\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3an\_ .rough-node .label text,#chatgpt-mermaid-\_r_3an\_ .node .label text,#chatgpt-mermaid-\_r_3an\_ .image-shape .label,#chatgpt-mermaid-\_r_3an\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3an\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3an\_ .rough-node .label,#chatgpt-mermaid-\_r_3an\_ .node .label,#chatgpt-mermaid-\_r_3an\_ .image-shape .label,#chatgpt-mermaid-\_r_3an\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3an\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3an\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3an\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3an\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3an\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3an\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3an\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3an\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3an\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3an\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3an\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3an\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3an\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3an\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3an\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3an\_ .icon-shape,#chatgpt-mermaid-\_r_3an\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3an\_ .icon-shape p,#chatgpt-mermaid-\_r_3an\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3an\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3an\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3an\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3an\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3an\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3an\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3an\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3an\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3an\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3an\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3an\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3an\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3an\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3an\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3an\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3an\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3an\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3an\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3an\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3an\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3an\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3an\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3an\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3an\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3an\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3an\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3an\_ .node rect,#chatgpt-mermaid-\_r_3an\_ .node circle,#chatgpt-mermaid-\_r_3an\_ .node ellipse,#chatgpt-mermaid-\_r_3an\_ .node polygon,#chatgpt-mermaid-\_r_3an\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3an\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3an\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3an\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3an\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3an\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Claude AgentSDK Message StreamEvent NormaliserTask OrchestratorAudit LoggerNotification Manager

| Agent event         | Voi interpretation                  |
| ------------------- | ----------------------------------- |
| Session initialised | Agent execution has started         |
| Tool invocation     | Agent is attempting an operation    |
| Tool result         | Operation returned a result         |
| Assistant message   | Potential progress information      |
| Permission request  | Human authorisation may be required |
| Usage report        | Update consumption records          |
| Result message      | Evaluate assignment outcome         |
| Process error       | Investigate execution failure       |
| Session closed      | Reconcile execution status          |

Voi should not read every Claude response aloud.

Instead, it should maintain concise progress summaries derived from observable activity.

**You:** Voi, what is Claude doing?

**Voi:** It's reviewing the token validation logic. It has inspected four relevant files and hasn't made any modifications.

This statement must be based on actual recorded activity, not an estimate generated by the conversational model.

## **10. Workspace isolation — Parallel pair programming**

This is one of the most important technical features of Voi.

We want the human and AI to work on the same project without overwriting each other's work.

### **Git worktree architecture**

\#chatgpt-mermaid-\_r_3b4\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3b4\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3b4\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3b4\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3b4\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3b4\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3b4\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3b4\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3b4\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3b4\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3b4\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3b4\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3b4\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3b4\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3b4\_ p{margin:0;}#chatgpt-mermaid-\_r_3b4\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3b4\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3b4\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3b4\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3b4\_ .label text,#chatgpt-mermaid-\_r_3b4\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3b4\_ .node rect,#chatgpt-mermaid-\_r_3b4\_ .node circle,#chatgpt-mermaid-\_r_3b4\_ .node ellipse,#chatgpt-mermaid-\_r_3b4\_ .node polygon,#chatgpt-mermaid-\_r_3b4\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3b4\_ .rough-node .label text,#chatgpt-mermaid-\_r_3b4\_ .node .label text,#chatgpt-mermaid-\_r_3b4\_ .image-shape .label,#chatgpt-mermaid-\_r_3b4\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3b4\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3b4\_ .rough-node .label,#chatgpt-mermaid-\_r_3b4\_ .node .label,#chatgpt-mermaid-\_r_3b4\_ .image-shape .label,#chatgpt-mermaid-\_r_3b4\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3b4\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3b4\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3b4\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3b4\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3b4\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3b4\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3b4\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3b4\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3b4\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3b4\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3b4\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3b4\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3b4\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3b4\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3b4\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3b4\_ .icon-shape,#chatgpt-mermaid-\_r_3b4\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3b4\_ .icon-shape p,#chatgpt-mermaid-\_r_3b4\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3b4\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3b4\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3b4\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3b4\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3b4\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3b4\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3b4\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3b4\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3b4\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3b4\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3b4\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3b4\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3b4\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3b4\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3b4\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3b4\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3b4\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3b4\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3b4\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3b4\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3b4\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3b4\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3b4\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3b4\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3b4\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3b4\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3b4\_ .node rect,#chatgpt-mermaid-\_r_3b4\_ .node circle,#chatgpt-mermaid-\_r_3b4\_ .node ellipse,#chatgpt-mermaid-\_r_3b4\_ .node polygon,#chatgpt-mermaid-\_r_3b4\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3b4\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3b4\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3b4\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3b4\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3b4\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Git RepositoryMain Human WorkspaceVoi Worktree AVoi Worktree BHuman works on frontendClaude implementsauthenticationClaude investigates databaseReviewable patch AReviewable patch BAuthorised integration

An illustrative worktree creation command:

```
git worktree add \
  -b voi/task-001 \
  ~/.voi/worktrees/task-001 \
  HEAD
```

### **Workspace policy**

| Assignment type              | Workspace policy                                 |
| ---------------------------- | ------------------------------------------------ |
| Read-only investigation      | Authorised source workspace                      |
| Code implementation          | Dedicated worktree                               |
| Independent code review      | Relevant worktree or patch                       |
| Test execution               | Associated task workspace                        |
| Research                     | Dedicated artifact directory                     |
| Non-Git project modification | Explicitly authorised directory or isolated copy |

Before creating a worktree, Voi must establish whether the user has uncommitted changes relevant to the assignment.

A worktree created from `HEAD` does not automatically include those changes.

Git worktrees also share repository metadata. They provide working-file isolation, not a complete security sandbox.

## **11. Result integration**

Agents should not automatically merge their changes into the user's active branch.

\#chatgpt-mermaid-\_r_3bg\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3bg\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3bg\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3bg\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3bg\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3bg\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3bg\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3bg\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3bg\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3bg\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3bg\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3bg\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3bg\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3bg\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3bg\_ p{margin:0;}#chatgpt-mermaid-\_r_3bg\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3bg\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3bg\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3bg\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3bg\_ .label text,#chatgpt-mermaid-\_r_3bg\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3bg\_ .node rect,#chatgpt-mermaid-\_r_3bg\_ .node circle,#chatgpt-mermaid-\_r_3bg\_ .node ellipse,#chatgpt-mermaid-\_r_3bg\_ .node polygon,#chatgpt-mermaid-\_r_3bg\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3bg\_ .rough-node .label text,#chatgpt-mermaid-\_r_3bg\_ .node .label text,#chatgpt-mermaid-\_r_3bg\_ .image-shape .label,#chatgpt-mermaid-\_r_3bg\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3bg\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3bg\_ .rough-node .label,#chatgpt-mermaid-\_r_3bg\_ .node .label,#chatgpt-mermaid-\_r_3bg\_ .image-shape .label,#chatgpt-mermaid-\_r_3bg\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3bg\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3bg\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3bg\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3bg\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3bg\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3bg\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3bg\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3bg\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3bg\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3bg\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3bg\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3bg\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3bg\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3bg\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3bg\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3bg\_ .icon-shape,#chatgpt-mermaid-\_r_3bg\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3bg\_ .icon-shape p,#chatgpt-mermaid-\_r_3bg\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3bg\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3bg\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3bg\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3bg\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3bg\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3bg\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3bg\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3bg\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3bg\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3bg\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3bg\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3bg\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3bg\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3bg\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3bg\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3bg\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3bg\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3bg\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3bg\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3bg\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3bg\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3bg\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3bg\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3bg\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3bg\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3bg\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3bg\_ .node rect,#chatgpt-mermaid-\_r_3bg\_ .node circle,#chatgpt-mermaid-\_r_3bg\_ .node ellipse,#chatgpt-mermaid-\_r_3bg\_ .node polygon,#chatgpt-mermaid-\_r_3bg\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3bg\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3bg\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3bg\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3bg\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3bg\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Claude completesimplementationCollect modified filesInspect diffRun authorised checksPrepare reviewable resultNotify userIntegration authorised?Check for conflicts andintegratePreserve isolated changesYesNo

### **Intended experience**

**Voi:** Claude has completed authentication. Four files changed, and all 18 tests passed.

**You:** What did it change?

**Voi:** Token validation, session expiration and two integration tests.

**You:** Apply the changes.

Voi checks the current repository state and integrates the changes if authorised and safe to do so.

If there is a conflict, Voi preserves both sets of changes and reports the problem.

## **12. Agent interruption and cancellation**

The adapter should maintain access to its active SDK client or managed process.

Process SupervisorClaude SDKAgent AdapterOrchestratorUserProcess SupervisorClaude SDKAgent AdapterOrchestratorUser#chatgpt-mermaid-\_r_3c3\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3c3\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3c3\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3c3\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3c3\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3c3\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3c3\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3c3\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3c3\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3c3\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3c3\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3c3\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3c3\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3c3\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3c3\_ p{margin:0;}#chatgpt-mermaid-\_r_3c3\_ .actor{stroke:rgb(83, 154, 248);fill:rgb(222, 234, 251);stroke-width:1;}#chatgpt-mermaid-\_r_3c3\_ rect.actor.outer-path[data-look="neo"]{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3c3\_ rect.note[data-look="neo"]{stroke:rgb(107, 198, 127);fill:rgb(243, 243, 243);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3c3\_ text.actor>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_3c3\_ .actor-line{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3c3\_ .innerArc{stroke-width:1.5;stroke-dasharray:none;}#chatgpt-mermaid-\_r_3c3\_ .messageLine0{stroke-width:1.5;stroke-dasharray:none;stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_3c3\_ .messageLine1{stroke-width:1.5;stroke-dasharray:2,2;stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_3c3\_ [id$="-arrowhead"] path{fill:rgb(97, 97, 97);stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_3c3\_ .sequenceNumber{fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3c3\_ [id$="-sequencenumber"]{fill:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_3c3\_ [id$="-crosshead"] path{fill:rgb(97, 97, 97);stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_3c3\_ .messageText{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_3c3\_ .labelBox{stroke:rgba(0, 0, 0, 0.1);fill:rgb(252, 252, 252);filter:none;}#chatgpt-mermaid-\_r_3c3\_ .labelText,#chatgpt-mermaid-\_r_3c3\_ .labelText>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_3c3\_ .loopText,#chatgpt-mermaid-\_r_3c3\_ .loopText>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_3c3\_ .sectionTitle,#chatgpt-mermaid-\_r_3c3\_ .sectionTitle>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_3c3\_ .loopLine{stroke-width:2px;stroke-dasharray:2,2;stroke:rgba(0, 0, 0, 0.1);fill:rgba(0, 0, 0, 0.1);}#chatgpt-mermaid-\_r_3c3\_ .note{stroke:rgb(107, 198, 127);fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3c3\_ .noteText,#chatgpt-mermaid-\_r_3c3\_ .noteText>tspan{fill:rgb(13, 13, 13);stroke:none;font-weight:normal;}#chatgpt-mermaid-\_r_3c3\_ .activation0{fill:rgb(243, 243, 243);stroke:hsl(0, 0%, 85.2941176471%);}#chatgpt-mermaid-\_r_3c3\_ .activation1{fill:rgb(243, 243, 243);stroke:hsl(0, 0%, 85.2941176471%);}#chatgpt-mermaid-\_r_3c3\_ .activation2{fill:rgb(243, 243, 243);stroke:hsl(0, 0%, 85.2941176471%);}#chatgpt-mermaid-\_r_3c3\_ .actorPopupMenu{position:absolute;}#chatgpt-mermaid-\_r_3c3\_ .actorPopupMenuPanel{position:absolute;fill:rgb(222, 234, 251);box-shadow:0px 8px 16px 0px rgba(0,0,0,0.2);filter:drop-shadow(3px 5px 2px rgb(0 0 0 / 0.4));}#chatgpt-mermaid-\_r_3c3\_ .actor-man circle,#chatgpt-mermaid-\_r_3c3\_ line{fill:rgb(222, 234, 251);stroke-width:2px;}#chatgpt-mermaid-\_r_3c3\_ g rect.rect{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3c3\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3c3\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3c3\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3c3\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3c3\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3c3\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3c3\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3c3\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3c3\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3c3\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3c3\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3c3\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3c3\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3c3\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3c3\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3c3\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3c3\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3c3\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}alt[Agent stopped][Termination unconfirmed]Stop ClaudeCancel execution attemptInterruptVerify execution terminationTermination confirmedClaude has stoppedEscalate terminationReport actual outcome

The initial SDK mechanism is:

```
await client.interrupt()
```

However, successful interruption of the SDK interaction must not be treated as proof that every underlying subprocess has terminated.

For reliable process ownership, I recommend running each agent adapter inside a separately managed worker process. This gives Voi a clear process lifecycle and prevents an SDK failure from crashing the primary conversational process.

## **13. Dynamic agent redirection**

We will support two strategies.

| Strategy                   | Behaviour                                                        | Priority |
| -------------------------- | ---------------------------------------------------------------- | -------- |
| Controlled redirection     | Stop the current attempt and continue under revised instructions | P0       |
| Live instruction injection | Deliver additional instructions to a running agent               | P1       |

### **Example**

**You:** Have Claude implement the authentication endpoint.

**You:** Actually, use JWT instead of server-side sessions.

Voi must:

1. Resolve the correct Claude assignment.
2. Stop or safely interrupt its current execution.
3. Inspect existing changes.
4. Increment the task revision.
5. Continue or restart the agent with the revised objective.
6. Confirm when the revised execution is active.

Where feasible, Voi should preserve the existing session context and worktree rather than unnecessarily begin from nothing.

We will only enable live redirection after validating the SDK's behaviour under concurrent tool execution.

## **14. Agent permission enforcement**

External agents represent a substantial security boundary because they can potentially execute code, access files and invoke additional tools.

| Control               | Implementation                               |
| --------------------- | -------------------------------------------- |
| Tool availability     | Explicit tool configuration                  |
| File access           | Workspace-scoped policy                      |
| Tool authorisation    | Pre-execution hooks and permission callbacks |
| Shell operations      | Restricted sandboxed execution               |
| Network access        | Explicit network policy                      |
| Credentials           | Minimal environment inheritance              |
| External integrations | Disabled unless configured                   |
| Execution limits      | Time, turn and financial budgets             |
| Cancellation          | Managed worker and process-group supervision |

An important limitation: Claude Code's Bash sandbox does not automatically contain its file tools, MCP servers or hooks. Permission callbacks also do not necessarily run for every automatically approved operation.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://code.claude.com&sz=32)

Claude Code Docs+1

For the MVP, we should restrict agent capabilities to those we can actually enforce. If full containment cannot be established, use a disposable demonstration repository with no sensitive information and disable unsupported operations.

## **15. Resource and cost management**

Voi should monitor agent resource consumption independently of the conversational model.

| Parameter                    | Proposed default     |
| ---------------------------- | -------------------- |
| Concurrent Claude agents     | 2                    |
| Total concurrent assignments | 3                    |
| Maximum agent turns          | 25                   |
| Default agent timeout        | 15 minutes           |
| Maximum automatic retries    | 1                    |
| Per-assignment API budget    | Configurable         |
| Agent output retention       | Bounded and redacted |

We must validate how the selected SDK reports spending and whether its budget controls provide the limits we require.

Development credits, subscription usage and runtime API expenditure are separate concerns.

## **16. S-tier enhancement — AI Council**

Once the common agent interface is stable, Voi can introduce one of our highest-ranked expansion features.

**You:** Voi, have three independent agents review this architecture and tell me where they disagree.

\#chatgpt-mermaid-\_r_3ck\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3ck\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3ck\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3ck\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3ck\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ck\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3ck\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3ck\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3ck\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3ck\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3ck\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3ck\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ck\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ck\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3ck\_ p{margin:0;}#chatgpt-mermaid-\_r_3ck\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ck\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ck\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ck\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3ck\_ .label text,#chatgpt-mermaid-\_r_3ck\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ck\_ .node rect,#chatgpt-mermaid-\_r_3ck\_ .node circle,#chatgpt-mermaid-\_r_3ck\_ .node ellipse,#chatgpt-mermaid-\_r_3ck\_ .node polygon,#chatgpt-mermaid-\_r_3ck\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3ck\_ .rough-node .label text,#chatgpt-mermaid-\_r_3ck\_ .node .label text,#chatgpt-mermaid-\_r_3ck\_ .image-shape .label,#chatgpt-mermaid-\_r_3ck\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3ck\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3ck\_ .rough-node .label,#chatgpt-mermaid-\_r_3ck\_ .node .label,#chatgpt-mermaid-\_r_3ck\_ .image-shape .label,#chatgpt-mermaid-\_r_3ck\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3ck\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3ck\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ck\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ck\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3ck\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3ck\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3ck\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3ck\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3ck\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3ck\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3ck\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ck\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ck\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3ck\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3ck\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3ck\_ .icon-shape,#chatgpt-mermaid-\_r_3ck\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3ck\_ .icon-shape p,#chatgpt-mermaid-\_r_3ck\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3ck\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3ck\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3ck\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3ck\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3ck\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3ck\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3ck\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3ck\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3ck\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ck\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3ck\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3ck\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3ck\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ck\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3ck\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3ck\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ck\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3ck\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3ck\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ck\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3ck\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3ck\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3ck\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3ck\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3ck\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3ck\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3ck\_ .node rect,#chatgpt-mermaid-\_r_3ck\_ .node circle,#chatgpt-mermaid-\_r_3ck\_ .node ellipse,#chatgpt-mermaid-\_r_3ck\_ .node polygon,#chatgpt-mermaid-\_r_3ck\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3ck\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3ck\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3ck\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3ck\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3ck\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}User objectiveVoiAgent 1: ArchitectureAgent 2: SecurityAgent 3: PerformanceIndependent findingsSynthesis AgentConsensus anddisagreements

Voi could return:

> All three agents support the modular monolith. They disagree on whether the audio subsystem should run in a separate process. The security review also identified two permission concerns.

### **AI Council requirements**

| Requirement                    | Purpose                             |
| ------------------------------ | ----------------------------------- |
| Independent reasoning contexts | Prevent premature consensus         |
| Shared objective               | Ensure comparable evaluations       |
| Specialised perspectives       | Broaden the assessment              |
| Structured findings            | Enable meaningful comparison        |
| Evidence preservation          | Support verification                |
| Synthesis                      | Identify agreement and disagreement |

Initially, three independent Claude sessions would be sufficient. Multi-provider diversity could follow.

This feature offers considerable demonstration value without requiring three entirely different agent integrations.

## **17. Repository structure**

```
src/voi/agents/
├── __init__.py
├── manager.py
├── registry.py
├── adapter.py
├── models.py
├── sessions.py
├── events.py
├── workspace.py
├── worker.py
├── budgets.py
│
└── providers/
    ├── claude.py
    ├── claude_cli.py
    ├── research.py
    └── mock.py

tests/
├── unit/
│   ├── test_agent_registry.py
│   ├── test_agent_events.py
│   └── test_workspace.py
├── integration/
│   ├── test_claude_adapter.py
│   ├── test_agent_cancellation.py
│   └── test_parallel_agents.py
└── security/
    └── test_agent_permissions.py
```

## **18. Testing and acceptance criteria**

| Test                             | Expected result                                    |
| -------------------------------- | -------------------------------------------------- |
| Invoke Claude through Voi        | Genuine agent execution begins                     |
| Execute two Claude assignments   | Both maintain independent sessions                 |
| Speak while Claude works         | Conversation remains responsive                    |
| Request agent progress           | Actual execution activity is reported              |
| Cancel an agent                  | Managed execution stops or uncertainty is reported |
| Modify an assignment             | Revised instructions govern further execution      |
| Generate code changes            | Changes are preserved in an isolated workspace     |
| Continue editing manually        | Human workspace remains unaffected                 |
| Attempt unauthorised file access | Operation is blocked                               |
| Simulate agent crash             | Unrelated assignments continue                     |
| Exceed execution budget          | Further execution is restricted                    |
| Request completed results        | Correct artifacts and changes are retrieved        |

## **19. Implementation priority**

| Priority | Capability                                  |
| -------- | ------------------------------------------- |
| P0       | Agent Manager                               |
| P0       | Common adapter interface                    |
| P0       | Claude Agent SDK integration                |
| P0       | Independent agent sessions                  |
| P0       | Structured event streaming                  |
| P0       | Voice-controlled agent status               |
| P0       | Cancellation                                |
| P0       | Controlled redirection                      |
| P0       | Workspace isolation                         |
| P0       | Permission enforcement                      |
| P0       | Result collection                           |
| P1       | AI Council                                  |
| P1       | Live instruction injection                  |
| P1       | Voice-controlled code integration           |
| P1       | Voice-controlled rollback                   |
| P1       | Multi-provider agent support                |
| P2       | Collaborative agent teams                   |
| P2       | Autonomous agent selection and optimisation |

## **Low-Level Design Progress**

| Component                                        | Status   |
| ------------------------------------------------ | -------- |
| 1. Core Domain Models, Commands and Events       | Defined  |
| 2. Task Orchestrator and Scheduler               | Defined  |
| 3. Audio Manager and Wake-Word Detection         | Defined  |
| 4. Realtime Voice Session                        | Defined  |
| 5. Conversation Controller                       | Defined  |
| 6. Execution Gateway and Tool Registry           | Defined  |
| 7. Agent Manager and Claude Code Adapter         | Defined  |
| **8. macOS Context Manager**                     | **Next** |
| 9. State Store and Memory                        | Pending  |
| 10. Permission Engine                            | Pending  |
| 11. Notification Manager                         | Pending  |
| 12. Process Supervisor and Application Lifecycle | Pending  |

**Decisions introduced:** Claude Agent SDK as the primary integration, dedicated agent worker processes, independent sessions, Git worktree isolation, reviewable code changes and controlled redirection.

**Outstanding risks:** Runtime authentication, SDK interruption behaviour, agent containment, uncommitted workspace changes and actual spending enforcement remain untested.

**Next: Component 8 — macOS Context Manager.** We will establish how Voi understands what you are looking at, identifies your active applications and projects, interprets screen content and preserves the context of assignments without interrupting your work.

### **Vocabulary of Note**

| Term          | Meaning                                                           | Example                                                     |
| ------------- | ----------------------------------------------------------------- | ----------------------------------------------------------- |
| Worktree      | An independent working directory associated with a Git repository | "Each coding agent receives a dedicated worktree."          |
| Encapsulation | Hiding implementation details behind a defined interface          | "Agent encapsulation makes provider replacement easier."    |
| Consensus     | General agreement among independent participants                  | "The AI Council distinguishes consensus from disagreement." |
| Synthesis     | Combining separate findings into a coherent conclusion            | "Voi performs synthesis across independent agent results."  |
