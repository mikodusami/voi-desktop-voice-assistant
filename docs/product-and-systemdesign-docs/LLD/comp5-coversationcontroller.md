# **Voi — Low-Level System Design (LLD)**

**Component 5 of 12: Conversation Controller**

Component 4 — Realtime Voice Session — is accepted for our working design.

The Conversation Controller is the intermediary between Voi's conversational intelligence and its operational capabilities.

Gemini understands what the user says. The Conversation Controller establishes what the system should do in response.

Its primary responsibility is to transform natural conversation into validated, contextually appropriate operational requests.

## **1. Design objectives**

| Objective            | Engineering requirement                                                              |
| -------------------- | ------------------------------------------------------------------------------------ |
| Natural interaction  | Eliminate rigid command syntax.                                                      |
| Intent recognition   | Distinguish discussion, questions and instructions.                                  |
| Contextual grounding | Interpret instructions using relevant environmental information.                     |
| Continuity           | Understand references to previous conversations and assignments.                     |
| Operational accuracy | Translate intentions into valid system commands.                                     |
| Discretion           | Minimise unnecessary clarification and interruption.                                 |
| Safety               | Prevent ambiguous or unauthorised instructions from producing consequential actions. |
| Responsiveness       | Avoid blocking conversation during execution.                                        |

## **2. Internal architecture**

\#chatgpt-mermaid-\_r_31l\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_31l\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_31l\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_31l\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_31l\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_31l\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_31l\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_31l\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_31l\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_31l\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_31l\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_31l\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_31l\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_31l\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_31l\_ p{margin:0;}#chatgpt-mermaid-\_r_31l\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_31l\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_31l\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_31l\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_31l\_ .label text,#chatgpt-mermaid-\_r_31l\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_31l\_ .node rect,#chatgpt-mermaid-\_r_31l\_ .node circle,#chatgpt-mermaid-\_r_31l\_ .node ellipse,#chatgpt-mermaid-\_r_31l\_ .node polygon,#chatgpt-mermaid-\_r_31l\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_31l\_ .rough-node .label text,#chatgpt-mermaid-\_r_31l\_ .node .label text,#chatgpt-mermaid-\_r_31l\_ .image-shape .label,#chatgpt-mermaid-\_r_31l\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_31l\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_31l\_ .rough-node .label,#chatgpt-mermaid-\_r_31l\_ .node .label,#chatgpt-mermaid-\_r_31l\_ .image-shape .label,#chatgpt-mermaid-\_r_31l\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_31l\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_31l\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_31l\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_31l\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_31l\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_31l\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_31l\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_31l\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_31l\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_31l\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_31l\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_31l\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_31l\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_31l\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_31l\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_31l\_ .icon-shape,#chatgpt-mermaid-\_r_31l\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_31l\_ .icon-shape p,#chatgpt-mermaid-\_r_31l\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_31l\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_31l\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_31l\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_31l\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_31l\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_31l\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_31l\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_31l\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_31l\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_31l\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_31l\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_31l\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_31l\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_31l\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_31l\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_31l\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_31l\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_31l\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_31l\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_31l\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_31l\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_31l\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_31l\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_31l\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_31l\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_31l\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_31l\_ .node rect,#chatgpt-mermaid-\_r_31l\_ .node circle,#chatgpt-mermaid-\_r_31l\_ .node ellipse,#chatgpt-mermaid-\_r_31l\_ .node polygon,#chatgpt-mermaid-\_r_31l\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_31l\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_31l\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_31l\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_31l\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_31l\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Realtime Voice SessionConversation ControllerIntent RouterContext ResolverTask Reference ResolverClarification ManagerContext ManagerTask OrchestratorCommand DispatcherPermission EngineAuthoritative Response

| Component               | Responsibility                                                   |
| ----------------------- | ---------------------------------------------------------------- |
| Intent Router           | Route model-generated requests to appropriate handlers.          |
| Context Resolver        | Establish the relevant application, workspace or document.       |
| Task Reference Resolver | Identify assignments referenced by the user.                     |
| Clarification Manager   | Resolve meaningful ambiguity.                                    |
| Conversation Memory     | Maintain temporary dialogue context.                             |
| Command Dispatcher      | Translate validated requests into application commands.          |
| Response Builder        | Return authoritative operational information to the voice model. |

The Conversation Controller does not need its own separate AI model for the MVP. Gemini already performs natural-language interpretation.

Introducing another reasoning model into every conversational turn would increase latency and cost unnecessarily.

## **3. Intent architecture**

Voi must support several categories of interaction without requiring the user to explicitly change modes.

| Intent              | Example                              | Handler                      |
| ------------------- | ------------------------------------ | ---------------------------- |
| Conversational      | "What do you think?"                 | Voice model                  |
| Informational       | "Explain dependency injection."      | Voice model                  |
| Contextual          | "Explain this error."                | Context Manager              |
| Immediate action    | "Open my project."                   | Execution Gateway            |
| Delegation          | "Research authentication libraries." | Task Orchestrator            |
| Compound delegation | "Research Redis and run the tests."  | Task Orchestrator            |
| Modification        | "Actually, focus on performance."    | Task management              |
| Cancellation        | "Stop the research."                 | Task management              |
| Status inquiry      | "What's Claude doing?"               | State Store via orchestrator |
| Result retrieval    | "What did the research find?"        | Result retrieval             |
| Permission response | "Yes, proceed."                      | Permission Engine            |
| Session control     | "That's all for now."                | Session Controller           |
| Emergency control   | "Stop everything."                   | Cancellation Manager         |

### **Intent model**

```
from enum import StrEnumclass IntentType(StrEnum):    CONVERSATION = "conversation"    INFORMATION = "information"    CONTEXTUAL_QUERY = "contextual_query"    IMMEDIATE_ACTION = "immediate_action"    DELEGATE_TASK = "delegate_task"    MODIFY_TASK = "modify_task"    CANCEL_TASK = "cancel_task"    QUERY_TASK = "query_task"    RETRIEVE_RESULT = "retrieve_result"    PERMISSION_RESPONSE = "permission_response"    SESSION_CONTROL = "session_control"    EMERGENCY_CONTROL = "emergency_control"    UNKNOWN = "unknown"
```

These classifications are primarily used for routing, evaluation and logging.

The model's function calls can directly express the intended operation. We do not need a separate machine-learning classifier.

## **4. Conversation versus execution**

One of the most important distinctions is whether the user is exploring an idea or authorising an action.

| User statement                            | Expected interpretation         |
| ----------------------------------------- | ------------------------------- |
| "We could use PostgreSQL."                | Exploratory discussion          |
| "Would PostgreSQL be better?"             | Request for advice              |
| "I think we should use PostgreSQL."       | Tentative decision              |
| "Have Claude migrate this to PostgreSQL." | Explicit delegation             |
| "Let's implement that."                   | Context-dependent authorisation |
| "Don't implement it yet."                 | Explicit execution restriction  |

Voi should not treat every expression of interest as an instruction.

### **Example interaction**

**You:** I'm thinking about replacing our database with PostgreSQL.

**Voi:** That could improve relational querying, although migration complexity is worth considering.

**You:** What would the migration involve?

**Voi:** Schema conversion, data migration and changes to the database access layer.

**You:** Have Claude investigate that.

**Voi:** I've assigned Claude to investigate the migration. No implementation changes have been authorised.

Voi understands that the final instruction authorises investigation, not migration.

This is central to making Voi behave like an intelligent colleague rather than an overzealous automation system.

## **5. Conversational context**

The Conversation Controller maintains a temporary representation of the current interaction.

```
from datetime import datetimefrom uuid import UUIDfrom pydantic import BaseModel, Fieldclass ConversationContext(BaseModel):    session_id: UUID    recent_task_ids: list[UUID] = Field(        default_factory=list    )    active_task_reference: UUID | None = None    active_context_id: UUID | None = None    pending_confirmation_id: UUID | None = None    pending_clarification_id: UUID | None = None    current_topic: str | None = None    last_interaction_at: datetime
```

This application-owned context supplements the provider's conversational history.

| Information              | Authoritative source    |
| ------------------------ | ----------------------- |
| Current discussion       | Voice session           |
| Referenced assignment    | Conversation Controller |
| Actual assignment status | Task Orchestrator       |
| Current application      | Context Manager         |
| Pending permissions      | Permission Engine       |
| Completed results        | State Store             |

The conversational model may remember that Claude is working, but Voi must query the orchestrator before claiming that Claude is still running.

## **6. Task-reference resolution**

Natural conversation rarely involves explicit task identifiers.

The user will say:

- "Stop that."
- "What about the research?"
- "Tell Claude to change its approach."
- "Cancel the second one."
- "Put those results in my document."
- "Have it try again."

Voi must translate these references into specific assignments.

### **Resolution hierarchy**

\#chatgpt-mermaid-\_r_328\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_328\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_328\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_328\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_328\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_328\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_328\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_328\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_328\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_328\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_328\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_328\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_328\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_328\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_328\_ p{margin:0;}#chatgpt-mermaid-\_r_328\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_328\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_328\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_328\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_328\_ .label text,#chatgpt-mermaid-\_r_328\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_328\_ .node rect,#chatgpt-mermaid-\_r_328\_ .node circle,#chatgpt-mermaid-\_r_328\_ .node ellipse,#chatgpt-mermaid-\_r_328\_ .node polygon,#chatgpt-mermaid-\_r_328\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_328\_ .rough-node .label text,#chatgpt-mermaid-\_r_328\_ .node .label text,#chatgpt-mermaid-\_r_328\_ .image-shape .label,#chatgpt-mermaid-\_r_328\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_328\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_328\_ .rough-node .label,#chatgpt-mermaid-\_r_328\_ .node .label,#chatgpt-mermaid-\_r_328\_ .image-shape .label,#chatgpt-mermaid-\_r_328\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_328\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_328\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_328\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_328\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_328\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_328\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_328\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_328\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_328\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_328\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_328\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_328\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_328\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_328\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_328\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_328\_ .icon-shape,#chatgpt-mermaid-\_r_328\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_328\_ .icon-shape p,#chatgpt-mermaid-\_r_328\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_328\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_328\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_328\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_328\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_328\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_328\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_328\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_328\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_328\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_328\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_328\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_328\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_328\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_328\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_328\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_328\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_328\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_328\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_328\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_328\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_328\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_328\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_328\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_328\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_328\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_328\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_328\_ .node rect,#chatgpt-mermaid-\_r_328\_ .node circle,#chatgpt-mermaid-\_r_328\_ .node ellipse,#chatgpt-mermaid-\_r_328\_ .node polygon,#chatgpt-mermaid-\_r_328\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_328\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_328\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_328\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_328\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_328\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}User references anassignmentExplicit task identifier?Resolve exact assignmentUnique named assignment oragent?Recent conversationalreference?Evaluate relevant candidatesSearch active assignmentsUnambiguous match?Request clarificationYesNoYesNoYesNoYesNo

| Resolution signal               | Reliability       |
| ------------------------------- | ----------------- |
| Explicit task identifier        | Highest           |
| Unique task name                | High              |
| Unique executor reference       | High              |
| Recent conversational reference | Context-dependent |
| Semantic similarity             | Context-dependent |
| Recency alone                   | Low               |

### **Example**

Suppose Voi has three active assignments:

| Task | Assignment                          |
| ---- | ----------------------------------- |
| T001 | Claude investigating authentication |
| T002 | Researching speech models           |
| T003 | Running unit tests                  |

**You:** Tell Claude not to modify anything.

Voi resolves T001 because it is the only Claude assignment.

**You:** Cancel the research.

Voi resolves T002.

**You:** Stop that.

If there is no clear conversational reference, Voi asks:

> The speech research or the unit tests?

For consequential operations, recency alone is insufficient grounds for selecting an assignment.

## **7. Contextual language grounding**

Voi should understand language that refers directly to the user's environment.

| Expression                    | Potential meaning                   |
| ----------------------------- | ----------------------------------- |
| "This"                        | Selected content or visible object  |
| "Here"                        | Current file, directory or document |
| "That error"                  | Relevant visible error message      |
| "My project"                  | Configured or identified workspace  |
| "The other file"              | Previously referenced file          |
| "Where I was working earlier" | Historical context snapshot         |

This capability is sometimes called **deictic grounding**: determining what words such as _this_, _that_ and _here_ refer to in the surrounding environment.

### **Resolution pipeline**

\#chatgpt-mermaid-\_r_32f\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_32f\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_32f\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_32f\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_32f\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_32f\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_32f\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_32f\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_32f\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_32f\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_32f\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_32f\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_32f\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_32f\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_32f\_ p{margin:0;}#chatgpt-mermaid-\_r_32f\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_32f\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_32f\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_32f\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_32f\_ .label text,#chatgpt-mermaid-\_r_32f\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_32f\_ .node rect,#chatgpt-mermaid-\_r_32f\_ .node circle,#chatgpt-mermaid-\_r_32f\_ .node ellipse,#chatgpt-mermaid-\_r_32f\_ .node polygon,#chatgpt-mermaid-\_r_32f\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_32f\_ .rough-node .label text,#chatgpt-mermaid-\_r_32f\_ .node .label text,#chatgpt-mermaid-\_r_32f\_ .image-shape .label,#chatgpt-mermaid-\_r_32f\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_32f\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_32f\_ .rough-node .label,#chatgpt-mermaid-\_r_32f\_ .node .label,#chatgpt-mermaid-\_r_32f\_ .image-shape .label,#chatgpt-mermaid-\_r_32f\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_32f\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_32f\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_32f\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_32f\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_32f\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_32f\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_32f\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_32f\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_32f\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_32f\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_32f\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_32f\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_32f\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_32f\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_32f\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_32f\_ .icon-shape,#chatgpt-mermaid-\_r_32f\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_32f\_ .icon-shape p,#chatgpt-mermaid-\_r_32f\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_32f\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_32f\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_32f\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_32f\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_32f\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_32f\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_32f\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_32f\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_32f\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_32f\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_32f\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_32f\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_32f\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_32f\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_32f\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_32f\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_32f\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_32f\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_32f\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_32f\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_32f\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_32f\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_32f\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_32f\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_32f\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_32f\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_32f\_ .node rect,#chatgpt-mermaid-\_r_32f\_ .node circle,#chatgpt-mermaid-\_r_32f\_ .node ellipse,#chatgpt-mermaid-\_r_32f\_ .node polygon,#chatgpt-mermaid-\_r_32f\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_32f\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_32f\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_32f\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_32f\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_32f\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Contextual instructionIdentify referenceRetrieve structured contextSufficient information?Ground instructionRequest authorised screencontextReference resolved?ClarifyYesNoYesNo

### **Example**

**You:** Voi, have Claude fix this function.

The Conversation Controller should establish:

| Attribute | Required information        |
| --------- | --------------------------- |
| Workspace | Which repository?           |
| File      | Which source file?          |
| Target    | Which function?             |
| Objective | What needs fixing?          |
| Authority | Is modification authorised? |

The resulting assignment should contain those references rather than simply pass the words "fix this function" to Claude.

This preserves the meaning of the instruction after the user changes applications.

## **8. Compound instruction processing**

The user should be able to issue several assignments in one natural utterance.

**You:** Research alternatives to Redis, have Claude review the authentication code, and run the unit tests.

The conversational model should produce three independently executable requests.

```
{
  "tasks": [
    {
      "objective": "Research alternatives to Redis",
      "preferred_executor": "research"
    },
    {
      "objective": "Review authentication code",
      "preferred_executor": "claude_code"
    },
    {
      "objective": "Run existing unit tests",
      "preferred_executor": "terminal"
    }
  ]
}
```

The Conversation Controller validates each assignment separately.

| Assignment            | Validation outcome                    |
| --------------------- | ------------------------------------- |
| Research              | Accepted                              |
| Authentication review | Accepted within workspace permissions |
| Unit tests            | Accepted if execution is authorised   |

If one assignment cannot be accepted, the others should still proceed where they are independent.

**Voi:** The research and code review are underway. I need to identify the test command before running the tests.

We should not reject an entire compound instruction merely because one component is ambiguous.

## **9. Clarification strategy**

Clarification introduces context switching of its own. Voi should therefore ask questions selectively.

### **Decision policy**

| Situation                             | Behaviour                              |
| ------------------------------------- | -------------------------------------- |
| Clear instruction                     | Execute or delegate                    |
| Minor ambiguity with low consequences | Make a reasonable assumption           |
| Unclear assignment reference          | Clarify                                |
| Missing essential parameter           | Clarify                                |
| Multiple plausible file destinations  | Clarify before modifying               |
| Consequential irreversible operation  | Require approval                       |
| Unsupported capability                | Explain limitation                     |
| Conflicting instructions              | Resolve if possible; otherwise clarify |

### **Clarification state**

```
class PendingClarification(BaseModel):    id: UUID    session_id: UUID    question: str    candidate_options: list[str] = Field(        default_factory=list    )    original_command_id: UUID    created_at: datetime    expires_at: datetime
```

A pending clarification must not prevent unrelated conversations or assignments.

For instance:

**Voi:** Which repository should Claude investigate?

**You:** Before that, run the tests in the current project.

Voi should accept the new instruction independently and retain the unresolved clarification until it expires or is answered.

## **10. Permission-response handling**

Spoken approvals require particular care.

Consider two operations simultaneously awaiting approval:

- Install a development dependency.
- Delete obsolete files.

The user says:

> Yes, proceed.

Voi must know which approval the user is responding to.

### **Confirmation rules**

| Requirement                  | Behaviour                                                           |
| ---------------------------- | ------------------------------------------------------------------- |
| Unique confirmation identity | Every request has its own identifier.                               |
| Explicit operation scope     | Approval applies only to the described action.                      |
| Expiration                   | Old confirmations cannot remain valid indefinitely.                 |
| Context binding              | Responses are associated with the relevant conversational exchange. |
| Single use                   | One-time approvals cannot be reused.                                |
| Ambiguous approval           | Ask which operation is being approved.                              |
| Stronger authentication      | Required where voice approval is insufficient.                      |

The conversational model cannot generate its own permission grant.

It can interpret the user's response and submit a request to the Permission Engine, which makes the authoritative decision.

## **11. Thinking aloud**

This is an important aspect of the J.A.R.V.I.S. experience.

Voi should permit exploratory technical discussions without constantly attempting to execute the ideas being discussed.

### **Example**

**You:** I'm wondering whether the scheduler would be better implemented using a priority queue.

**Voi:** A priority queue would help, particularly if urgent assignments need preferential scheduling.

**You:** But could that cause starvation?

**Voi:** Yes. Priority ageing could prevent lower-priority work from being indefinitely delayed.

**You:** Good. Have Claude implement that.

**Voi:** I'll assign Claude to implement priority scheduling with ageing.

The conversation has progressed from exploration to reasoning to an executable decision.

No manual transfer of the discussion into Claude Code is required.

This capability directly serves our objective of eliminating context switching.

## **12. Response generation policy**

Voi should optimise its spoken communication differently from a text-based chatbot.

| Response category        | Proposed default                           |
| ------------------------ | ------------------------------------------ |
| Simple acknowledgement   | 2–8 words                                  |
| Assignment status        | 1–3 sentences                              |
| Clarification            | One focused question                       |
| Technical explanation    | Concise spoken explanation                 |
| Multiple completed tasks | Consolidated summary                       |
| Detailed research        | Brief verbal summary with saved artifact   |
| Important failure        | Explain obstacle and next available action |

These are behavioural guidelines, not rigid word limits.

### **Preferred response examples**

| Situation              | Voi response                                                  |
| ---------------------- | ------------------------------------------------------------- |
| Task queued            | "I've queued the research."                                   |
| Task running           | "Claude is working on it."                                    |
| Cancellation requested | "I'm stopping that assignment."                               |
| Cancellation confirmed | "The assignment has stopped."                                 |
| Task revised           | "I've updated the instructions."                              |
| Uncertain termination  | "The stop request was sent, but termination isn't confirmed." |
| Research complete      | "The comparison is saved in your project folder."             |

Voi should prioritise information that the user needs rather than describe every internal operation.

## **13. Emergency command routing**

Certain commands are sufficiently important that they should not depend entirely on the cloud conversational model.

| Command                 | Expected action                          |
| ----------------------- | ---------------------------------------- |
| "Stop speaking"         | Interrupt audio playback                 |
| "Stop everything"       | Request cancellation of managed tasks    |
| "Mute your microphone"  | Disable microphone capture               |
| Terminal emergency stop | Directly invoke local control mechanisms |

\#chatgpt-mermaid-\_r_331\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_331\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_331\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_331\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_331\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_331\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_331\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_331\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_331\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_331\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_331\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_331\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_331\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_331\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_331\_ p{margin:0;}#chatgpt-mermaid-\_r_331\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_331\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_331\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_331\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_331\_ .label text,#chatgpt-mermaid-\_r_331\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_331\_ .node rect,#chatgpt-mermaid-\_r_331\_ .node circle,#chatgpt-mermaid-\_r_331\_ .node ellipse,#chatgpt-mermaid-\_r_331\_ .node polygon,#chatgpt-mermaid-\_r_331\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_331\_ .rough-node .label text,#chatgpt-mermaid-\_r_331\_ .node .label text,#chatgpt-mermaid-\_r_331\_ .image-shape .label,#chatgpt-mermaid-\_r_331\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_331\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_331\_ .rough-node .label,#chatgpt-mermaid-\_r_331\_ .node .label,#chatgpt-mermaid-\_r_331\_ .image-shape .label,#chatgpt-mermaid-\_r_331\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_331\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_331\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_331\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_331\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_331\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_331\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_331\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_331\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_331\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_331\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_331\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_331\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_331\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_331\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_331\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_331\_ .icon-shape,#chatgpt-mermaid-\_r_331\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_331\_ .icon-shape p,#chatgpt-mermaid-\_r_331\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_331\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_331\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_331\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_331\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_331\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_331\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_331\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_331\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_331\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_331\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_331\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_331\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_331\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_331\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_331\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_331\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_331\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_331\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_331\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_331\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_331\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_331\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_331\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_331\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_331\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_331\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_331\_ .node rect,#chatgpt-mermaid-\_r_331\_ .node circle,#chatgpt-mermaid-\_r_331\_ .node ellipse,#chatgpt-mermaid-\_r_331\_ .node polygon,#chatgpt-mermaid-\_r_331\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_331\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_331\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_331\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_331\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_331\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}User instructionRecognised emergencycontrol?Local control handlerNormal conversationalprocessingAudio or Task ControllerIntent RouterYesNo

Local spoken emergency recognition is desirable, but we must validate its reliability. The terminal emergency controls will be the deterministic fallback.

## **14. Conversation Controller interface**

```
class ConversationController:    async def handle_function_call(        self,        request: FunctionCall,    ) -> FunctionResponse:        ...    async def resolve_task_reference(        self,        reference: str,        session_id: UUID,    ) -> TaskReferenceResult:        ...    async def resolve_context(        self,        request: ContextRequest,    ) -> ContextSnapshot:        ...    async def handle_confirmation(        self,        response: ConfirmationResponse,    ) -> ConfirmationResult:        ...    async def get_session_context(        self,        session_id: UUID,    ) -> ConversationContext:        ...    async def end_session(        self,        session_id: UUID,    ) -> None:        ...
```

The interface is preliminary. The referenced request and response types will be implemented as validated domain contracts.

The controller must not directly execute arbitrary shell commands, write files or invoke external agents.

## **15. Repository structure**

```
src/voi/conversation/
├── __init__.py
├── controller.py
├── intents.py
├── router.py
├── context_resolver.py
├── task_resolver.py
├── clarification.py
├── confirmation.py
├── command_dispatcher.py
├── response_builder.py
├── session_memory.py
└── models.py

tests/
├── unit/
│   ├── test_intent_routing.py
│   ├── test_task_resolution.py
│   ├── test_context_resolution.py
│   └── test_confirmations.py
├── integration/
│   ├── test_conversation_continuity.py
│   └── test_compound_delegation.py
└── evaluation/
    ├── conversational_cases.jsonl
    └── test_intent_accuracy.py
```

## **16. AI evaluation strategy**

Unlike deterministic scheduling, natural-language interpretation cannot be adequately evaluated through conventional unit tests alone.

We need a small conversational evaluation dataset.

| Category                                | Proposed test cases |
| --------------------------------------- | ------------------- |
| Explicit delegation                     | 20                  |
| Compound assignments                    | 15                  |
| Task-reference resolution               | 20                  |
| Instruction modification                | 15                  |
| Cancellation                            | 15                  |
| Exploratory discussion                  | 15                  |
| Contextual references                   | 15                  |
| Permission responses                    | 15                  |
| Ambiguous instructions                  | 10                  |
| Adversarial or conflicting instructions | 10                  |
| **Total**                               | **150**             |

### **Proposed evaluation targets**

| Metric                                | Target                                        |
| ------------------------------------- | --------------------------------------------- |
| Correct intent routing                | ≥95%                                          |
| Unambiguous task-reference resolution | ≥95%                                          |
| Compound instruction extraction       | ≥90%                                          |
| Unauthorised action execution         | 0 in defined security tests                   |
| Incorrect consequential approval      | 0 in defined security tests                   |
| Unnecessary clarification             | Below 10% for unambiguous cases               |
| Local command-routing latency         | Under 100 ms, excluding external dependencies |

These are initial targets, not measured results. The first implementation can begin with a smaller evaluation set and expand it as failures are discovered.

## **17. Alternative Angles — Conversational intelligence**

| Approach                                  | Advantages                                | Disadvantages                             | Best Suited When          |
| ----------------------------------------- | ----------------------------------------- | ----------------------------------------- | ------------------------- |
| Realtime model with deterministic routing | Low latency, minimal complexity           | Dependent on model interpretation quality | **Voi MVP — recommended** |
| Separate intent classification model      | Independent classification and evaluation | Additional latency and integration        | High-volume systems       |
| Rule-based command parser                 | Predictable and inexpensive               | Rigid, unnatural interaction              | Emergency controls        |
| Multi-agent conversational reasoning      | Sophisticated interpretation              | Expensive and unnecessarily complex       | Advanced releases         |

I recommend model-based language understanding combined with deterministic operational routing and targeted local control rules.

We should not build a second conversational AI merely to supervise the first.

## **18. Implementation priority**

| Priority | Capability                                  |
| -------- | ------------------------------------------- |
| P0       | Function-call routing                       |
| P0       | Conversational continuity                   |
| P0       | Compound instruction handling               |
| P0       | Task-reference resolution                   |
| P0       | Contextual instruction resolution           |
| P0       | Clarification management                    |
| P0       | Permission-response handling                |
| P0       | Thinking aloud versus execution distinction |
| P0       | Authoritative response generation           |
| P0       | Terminal emergency controls                 |
| P1       | Local spoken emergency recognition          |
| P1       | Persistent conversational recall            |
| P1       | Advanced semantic reference resolution      |
| P2       | Proactive conversational suggestions        |
| P2       | Adaptive personality                        |
| P2       | Long-term objective awareness               |

## **Low-Level Design Progress**

| Component                                        | Status   |
| ------------------------------------------------ | -------- |
| 1. Core Domain Models, Commands and Events       | Defined  |
| 2. Task Orchestrator and Scheduler               | Defined  |
| 3. Audio Manager and Wake-Word Detection         | Defined  |
| 4. Realtime Voice Session                        | Defined  |
| 5. Conversation Controller                       | Defined  |
| **6. Execution Gateway and Tool Registry**       | **Next** |
| 7. Agent Manager and Claude Code Adapter         | Pending  |
| 8. macOS Context Manager                         | Pending  |
| 9. State Store and Memory                        | Pending  |
| 10. Permission Engine                            | Pending  |
| 11. Notification Manager                         | Pending  |
| 12. Process Supervisor and Application Lifecycle | Pending  |

**Decisions introduced:** No separate intent-classification model, contextual task-reference resolution, independent compound assignment validation, scoped clarification, grounded permission responses and concise spoken communication.

**Outstanding risks:** Natural-language ambiguity, reference-resolution accuracy and permission interpretation require empirical evaluation. The proposed interfaces and evaluation targets remain untested.

**Next: Component 6 — Execution Gateway and Tool Registry.** We will establish the mechanism through which Voi acquires actual computer capabilities, including tool registration, structured invocation, filesystem operations, terminal execution, web research, document generation and MCP integration.

### **Vocabulary of Note**

| Term                | Meaning                                                   | Example                                                         |
| ------------------- | --------------------------------------------------------- | --------------------------------------------------------------- |
| Deictic grounding   | Resolving words such as "this" and "here" using context   | "Deictic grounding allows Voi to understand screen references." |
| Intermediary        | An entity connecting two systems                          | "The Conversation Controller serves as an intermediary."        |
| Empirical           | Established through observation or experimentation        | "Model accuracy requires empirical evaluation."                 |
| Operational routing | Directing requests to the appropriate execution mechanism | "Deterministic operational routing improves reliability."       |
