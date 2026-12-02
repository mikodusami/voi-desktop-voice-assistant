# **Voi — Low-Level System Design (LLD)**

**Component 9 of 12: State Store and Memory**

Component 8 — macOS Context Manager — is accepted for our working design.

The State Store is Voi's persistent source of operational information. The Memory subsystem provides the continuity necessary for Voi to behave like an intelligent colleague rather than a series of disconnected interactions.

We must maintain a fundamental distinction between what Voi **remembers** and what Voi **knows to be operationally true**.

## **1. Design objectives**

| Objective      | Engineering requirement                                                   |
| -------------- | ------------------------------------------------------------------------- |
| Persistence    | Retain assignment records across application restarts.                    |
| Consistency    | Maintain accurate operational state.                                      |
| Continuity     | Preserve relevant conversational information.                             |
| Isolation      | Prevent information leakage between independent assignments.              |
| Recoverability | Recover gracefully following unexpected shutdowns.                        |
| Privacy        | Minimise unnecessary data retention.                                      |
| Performance    | Retrieve relevant information without introducing conversational latency. |
| Accountability | Preserve an inspectable history of significant operations.                |

**Primary technologies:** SQLite, `aiosqlite`, Pydantic and Python's standard library.

## **2. Internal architecture**

\#chatgpt-mermaid-\_r_3is\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3is\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3is\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3is\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3is\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3is\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3is\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3is\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3is\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3is\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3is\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3is\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3is\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3is\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3is\_ p{margin:0;}#chatgpt-mermaid-\_r_3is\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3is\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3is\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3is\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3is\_ .label text,#chatgpt-mermaid-\_r_3is\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3is\_ .node rect,#chatgpt-mermaid-\_r_3is\_ .node circle,#chatgpt-mermaid-\_r_3is\_ .node ellipse,#chatgpt-mermaid-\_r_3is\_ .node polygon,#chatgpt-mermaid-\_r_3is\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3is\_ .rough-node .label text,#chatgpt-mermaid-\_r_3is\_ .node .label text,#chatgpt-mermaid-\_r_3is\_ .image-shape .label,#chatgpt-mermaid-\_r_3is\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3is\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3is\_ .rough-node .label,#chatgpt-mermaid-\_r_3is\_ .node .label,#chatgpt-mermaid-\_r_3is\_ .image-shape .label,#chatgpt-mermaid-\_r_3is\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3is\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3is\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3is\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3is\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3is\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3is\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3is\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3is\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3is\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3is\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3is\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3is\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3is\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3is\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3is\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3is\_ .icon-shape,#chatgpt-mermaid-\_r_3is\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3is\_ .icon-shape p,#chatgpt-mermaid-\_r_3is\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3is\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3is\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3is\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3is\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3is\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3is\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3is\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3is\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3is\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3is\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3is\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3is\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3is\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3is\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3is\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3is\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3is\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3is\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3is\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3is\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3is\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3is\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3is\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3is\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3is\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3is\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3is\_ .node rect,#chatgpt-mermaid-\_r_3is\_ .node circle,#chatgpt-mermaid-\_r_3is\_ .node ellipse,#chatgpt-mermaid-\_r_3is\_ .node polygon,#chatgpt-mermaid-\_r_3is\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3is\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3is\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3is\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3is\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3is\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Conversation ControllerSession MemoryTask OrchestratorState StoreContext ManagerPermission EngineAgent ManagerAudit LoggerRepository LayerSQLite DatabaseTask RecordsExecution AttemptsContext AnchorsPermissionsEvent HistoryArtifact MetadataMemory Retrieval

| Component          | Responsibility                                           |
| ------------------ | -------------------------------------------------------- |
| State Store        | Persist and retrieve operational records.                |
| Repository Layer   | Provide structured database access.                      |
| Session Memory     | Retain temporary conversational context.                 |
| Task Memory        | Retrieve active and historical assignments.              |
| Context Repository | Preserve originating workspace information.              |
| Memory Retriever   | Assemble relevant information for reasoning.             |
| Recovery Manager   | Reconcile persisted records with actual execution state. |
| Retention Manager  | Enforce information retention and deletion policies.     |

## **3. Memory architecture**

Voi will initially implement three primary forms of memory.

| Memory type       | Storage                         | Lifetime                 | Priority |
| ----------------- | ------------------------------- | ------------------------ | -------- |
| Working memory    | Process memory                  | Active conversation      | P0       |
| Task memory       | SQLite                          | Persistent               | P0       |
| Contextual memory | SQLite and temporary references | Assignment lifecycle     | P0       |
| Semantic memory   | Structured persistent records   | Until changed or deleted | P1       |
| Episodic memory   | Conversation summaries          | Configurable             | P1       |
| Procedural memory | Reusable workflow definitions   | Persistent               | P2       |

We do not require embeddings, vector databases or knowledge graphs for the initial MVP.

Structured retrieval is sufficient for the majority of Voi's immediate requirements.

## **4. Database architecture**

SQLite will serve as Voi's primary local database.

### **Database configuration**

| Parameter               | Selection                                           |
| ----------------------- | --------------------------------------------------- |
| Database engine         | SQLite                                              |
| Asynchronous interface  | `aiosqlite`                                         |
| Journal mode            | WAL                                                 |
| Foreign key enforcement | Enabled                                             |
| Write coordination      | Single coordinated writer                           |
| Transactions            | Explicit for related state changes                  |
| Schema management       | Versioned SQL migrations                            |
| Database location       | macOS Application Support directory                 |
| Backup strategy         | SQLite backup API                                   |
| Encryption              | FileVault and operating-system protection initially |

SQLite's WAL mode permits readers and a writer to operate concurrently, although writes themselves remain serialised.

FileVault protects data at rest when the disk is locked; it does not provide application-level database encryption while the system is unlocked.

### **Initial configuration**

```
import aiosqliteasync def initialise_database(path: str):    db = await aiosqlite.connect(path)    await db.execute("PRAGMA journal_mode=WAL")    await db.execute("PRAGMA foreign_keys=ON")    await db.execute("PRAGMA busy_timeout=5000")    await db.execute("PRAGMA synchronous=FULL")    await db.commit()    return db
```

The final configuration should be applied appropriately to each database connection.

## **5. Database schema**

We will establish ten principal tables.

| Table                | Responsibility                                   |
| -------------------- | ------------------------------------------------ |
| `tasks`              | Current authoritative persisted assignment state |
| `execution_attempts` | Individual execution instances                   |
| `context_snapshots`  | Originating environmental metadata               |
| `context_anchors`    | Intended result destinations                     |
| `permission_grants`  | Authorised operational scopes                    |
| `artifacts`          | Generated files, reports and code changes        |
| `events`             | Historical system events                         |
| `processed_commands` | Duplicate command protection                     |
| `agent_sessions`     | External agent session references                |
| `preferences`        | Explicitly retained user preferences             |

### **Entity relationship diagram**

\#chatgpt-mermaid-\_r_3jl\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3jl\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3jl\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3jl\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3jl\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3jl\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3jl\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3jl\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3jl\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3jl\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3jl\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3jl\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3jl\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3jl\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3jl\_ p{margin:0;}#chatgpt-mermaid-\_r_3jl\_ .entityBox{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3jl\_ .relationshipLabelBox{fill:rgb(243, 243, 243);opacity:0.7;background-color:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3jl\_ .relationshipLabelBox rect{opacity:0.5;}#chatgpt-mermaid-\_r_3jl\_ .labelBkg{background-color:rgba(243, 243, 243, 0.5);}#chatgpt-mermaid-\_r_3jl\_ .edgeLabel{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3jl\_ .edgeLabel .label rect{fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3jl\_ .edgeLabel .label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3jl\_ .edgeLabel .label{fill:rgb(83, 154, 248);font-size:14px;}#chatgpt-mermaid-\_r_3jl\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3jl\_ .edge-pattern-dashed{stroke-dasharray:8,8;}#chatgpt-mermaid-\_r_3jl\_ .node rect,#chatgpt-mermaid-\_r_3jl\_ .node circle,#chatgpt-mermaid-\_r_3jl\_ .node ellipse,#chatgpt-mermaid-\_r_3jl\_ .node polygon{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3jl\_ .relationshipLine{stroke:rgb(143, 143, 143);stroke-width:1px;fill:none;}#chatgpt-mermaid-\_r_3jl\_ .marker{fill:none!important;stroke:rgb(143, 143, 143)!important;stroke-width:1;}#chatgpt-mermaid-\_r_3jl\_ [data-look=neo].labelBkg{background-color:rgba(243, 243, 243, 0.5);}#chatgpt-mermaid-\_r_3jl\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3jl\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3jl\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3jl\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3jl\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3jl\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3jl\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3jl\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3jl\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3jl\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3jl\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3jl\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3jl\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3jl\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3jl\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3jl\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3jl\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3jl\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}TASKSEXECUTION_ATTEMPTSARTIFACTSEVENTSCONTEXT_SNAPSHOTSPERMISSION_GRANTSAGENT_SESSIONSCONTEXT_ANCHORScontainsproducesgeneratesreferencesgoverned_byoperatesestablishes

## **6. Core table definitions**

### **6.1. Tasks**

```
CREATE TABLE tasks (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    objective TEXT NOT NULL,

    status TEXT NOT NULL,
    priority TEXT NOT NULL,

    executor_id TEXT,
    context_id TEXT,
    permission_grant_id TEXT NOT NULL,

    revision INTEGER NOT NULL DEFAULT 1,
    active_attempt_id TEXT,

    budget_json TEXT NOT NULL,
    constraints_json TEXT NOT NULL DEFAULT '[]',

    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    completed_at TEXT,

    FOREIGN KEY (context_id)
        REFERENCES context_snapshots(id),

    FOREIGN KEY (permission_grant_id)
        REFERENCES permission_grants(id)
);
```

The task record represents the latest committed state of an assignment.

### **6.2. Execution attempts**

```
CREATE TABLE execution_attempts (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL,
    task_revision INTEGER NOT NULL,
    attempt_number INTEGER NOT NULL,

    executor_id TEXT NOT NULL,
    external_session_id TEXT,

    status TEXT NOT NULL,
    result_json TEXT,
    error_message TEXT,

    started_at TEXT NOT NULL,
    finished_at TEXT,

    FOREIGN KEY (task_id)
        REFERENCES tasks(id),

    UNIQUE (task_id, attempt_number)
);
```

Execution attempts are retained independently of task revisions, allowing Voi to explain previous failures, retries and modifications.

### **6.3. Context snapshots**

```
CREATE TABLE context_snapshots (
    id TEXT PRIMARY KEY,

    application_name TEXT,
    application_bundle_id TEXT,
    window_title TEXT,

    workspace_path TEXT,
    active_file TEXT,
    content_hash TEXT,
    git_revision TEXT,

    captured_at TEXT NOT NULL
);
```

Raw screenshots and selected sensitive content are deliberately excluded from permanent storage by default.

### **6.4. Artifacts**

```
CREATE TABLE artifacts (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL,
    attempt_id TEXT NOT NULL,

    name TEXT NOT NULL,
    path TEXT NOT NULL,
    media_type TEXT NOT NULL,
    content_hash TEXT,

    created_at TEXT NOT NULL,

    FOREIGN KEY (task_id)
        REFERENCES tasks(id),

    FOREIGN KEY (attempt_id)
        REFERENCES execution_attempts(id)
);
```

SQLite stores artifact metadata rather than large document or audio contents.

### **6.5. Events**

```
CREATE TABLE events (
    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
    id TEXT NOT NULL UNIQUE,

    event_type TEXT NOT NULL,
    correlation_id TEXT,

    task_id TEXT,
    task_revision INTEGER,
    attempt_id TEXT,

    source TEXT NOT NULL,
    payload_json TEXT NOT NULL,

    occurred_at TEXT NOT NULL
);
```

The sequence field provides a stable ordering of persisted events.

### **6.6. Processed commands**

```
CREATE TABLE processed_commands (
    command_id TEXT PRIMARY KEY,
    command_type TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    response_json TEXT,
    processed_at TEXT NOT NULL
);
```

This table allows Voi to recognise previously committed commands and avoid accidentally creating duplicate assignments.

The remaining tables will follow the domain contracts established in their respective components. These SQL definitions are preliminary rather than a complete executable migration.

## **7. Transactional consistency**

Consider an assignment completing.

Voi must perform several related operations:

- Update the assignment's status.
- Record the execution result.
- Register generated artifacts.
- Persist the completion event.

These operations must succeed or fail together.

\#chatgpt-mermaid-\_r_3kq\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3kq\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3kq\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3kq\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3kq\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3kq\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3kq\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3kq\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3kq\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3kq\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3kq\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3kq\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3kq\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3kq\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3kq\_ p{margin:0;}#chatgpt-mermaid-\_r_3kq\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3kq\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3kq\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3kq\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3kq\_ .label text,#chatgpt-mermaid-\_r_3kq\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3kq\_ .node rect,#chatgpt-mermaid-\_r_3kq\_ .node circle,#chatgpt-mermaid-\_r_3kq\_ .node ellipse,#chatgpt-mermaid-\_r_3kq\_ .node polygon,#chatgpt-mermaid-\_r_3kq\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3kq\_ .rough-node .label text,#chatgpt-mermaid-\_r_3kq\_ .node .label text,#chatgpt-mermaid-\_r_3kq\_ .image-shape .label,#chatgpt-mermaid-\_r_3kq\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3kq\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3kq\_ .rough-node .label,#chatgpt-mermaid-\_r_3kq\_ .node .label,#chatgpt-mermaid-\_r_3kq\_ .image-shape .label,#chatgpt-mermaid-\_r_3kq\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3kq\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3kq\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3kq\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3kq\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3kq\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3kq\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3kq\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3kq\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3kq\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3kq\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3kq\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3kq\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3kq\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3kq\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3kq\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3kq\_ .icon-shape,#chatgpt-mermaid-\_r_3kq\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3kq\_ .icon-shape p,#chatgpt-mermaid-\_r_3kq\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3kq\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3kq\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3kq\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3kq\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3kq\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3kq\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3kq\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3kq\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3kq\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3kq\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3kq\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3kq\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3kq\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3kq\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3kq\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3kq\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3kq\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3kq\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3kq\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3kq\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3kq\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3kq\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3kq\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3kq\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3kq\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3kq\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3kq\_ .node rect,#chatgpt-mermaid-\_r_3kq\_ .node circle,#chatgpt-mermaid-\_r_3kq\_ .node ellipse,#chatgpt-mermaid-\_r_3kq\_ .node polygon,#chatgpt-mermaid-\_r_3kq\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3kq\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3kq\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3kq\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3kq\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3kq\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Execution result receivedBegin transactionValidate task revision andattemptUpdate execution attemptUpdate task stateRegister artifactsInsert completion eventSuccessful?CommitRollbackPublish committed eventNotify userYesNo

Voi must never announce an assignment as completed before its authoritative completion record has been committed.

Database transactions cannot make external actions, such as file changes or terminal commands, automatically atomic. Those actions require separate reconciliation mechanisms.

## **8. Duplicate command handling**

Suppose Gemini requests a background assignment, but the voice connection disconnects before the acknowledgement arrives.

On reconnection, the same request may be delivered again.

\#chatgpt-mermaid-\_r_3l1\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3l1\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3l1\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3l1\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3l1\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3l1\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3l1\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3l1\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3l1\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3l1\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3l1\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3l1\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3l1\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3l1\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3l1\_ p{margin:0;}#chatgpt-mermaid-\_r_3l1\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3l1\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3l1\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3l1\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3l1\_ .label text,#chatgpt-mermaid-\_r_3l1\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3l1\_ .node rect,#chatgpt-mermaid-\_r_3l1\_ .node circle,#chatgpt-mermaid-\_r_3l1\_ .node ellipse,#chatgpt-mermaid-\_r_3l1\_ .node polygon,#chatgpt-mermaid-\_r_3l1\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3l1\_ .rough-node .label text,#chatgpt-mermaid-\_r_3l1\_ .node .label text,#chatgpt-mermaid-\_r_3l1\_ .image-shape .label,#chatgpt-mermaid-\_r_3l1\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3l1\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3l1\_ .rough-node .label,#chatgpt-mermaid-\_r_3l1\_ .node .label,#chatgpt-mermaid-\_r_3l1\_ .image-shape .label,#chatgpt-mermaid-\_r_3l1\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3l1\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3l1\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3l1\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3l1\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3l1\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3l1\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3l1\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3l1\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3l1\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3l1\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3l1\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3l1\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3l1\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3l1\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3l1\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3l1\_ .icon-shape,#chatgpt-mermaid-\_r_3l1\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3l1\_ .icon-shape p,#chatgpt-mermaid-\_r_3l1\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3l1\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3l1\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3l1\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3l1\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3l1\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3l1\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3l1\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3l1\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3l1\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3l1\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3l1\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3l1\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3l1\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3l1\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3l1\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3l1\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3l1\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3l1\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3l1\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3l1\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3l1\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3l1\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3l1\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3l1\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3l1\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3l1\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3l1\_ .node rect,#chatgpt-mermaid-\_r_3l1\_ .node circle,#chatgpt-mermaid-\_r_3l1\_ .node ellipse,#chatgpt-mermaid-\_r_3l1\_ .node polygon,#chatgpt-mermaid-\_r_3l1\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3l1\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3l1\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3l1\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3l1\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3l1\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Receive commandCheck command IDPreviously processed?Validate request hashReturn recorded resultProcess commandPersist state and commandrecordReturn acknowledgementYesNo

### **Mandatory rules**

| Situation                          | Behaviour                             |
| ---------------------------------- | ------------------------------------- |
| New command ID                     | Process normally                      |
| Known ID with identical request    | Return the existing recorded response |
| Known ID with different request    | Reject as inconsistent                |
| External operation outcome unknown | Reconcile before retrying             |
| Duplicate task completion event    | Do not complete the task again        |

This provides idempotency for local command processing. It does not guarantee exactly-once execution across arbitrary external services.

## **9. Repository interfaces**

The application should not contain SQLite queries scattered across unrelated components.

```
from typing import Protocolfrom uuid import UUIDclass TaskRepository(Protocol):    async def create(self, task: Task) -> Task:        ...    async def get(self, task_id: UUID) -> Task:        ...    async def list_active(self) -> list[Task]:        ...    async def list_recent(        self,        limit: int = 20,    ) -> list[Task]:        ...    async def update(        self,        task: Task,        expected_revision: int,    ) -> Task:        ...
```

Additional repositories:

| Repository             | Responsibility                      |
| ---------------------- | ----------------------------------- |
| `TaskRepository`       | Assignment records                  |
| `AttemptRepository`    | Execution attempts                  |
| `ContextRepository`    | Environmental snapshots and anchors |
| `ArtifactRepository`   | Result metadata                     |
| `PermissionRepository` | Permission grants                   |
| `EventRepository`      | Persistent event history            |
| `CommandRepository`    | Duplicate command detection         |
| `PreferenceRepository` | Explicit user preferences           |

Multi-repository changes must use a shared transaction rather than independently committing each modification.

## **10. Conversational working memory**

Temporary conversation memory should remain lightweight.

```
class ConversationMemory(BaseModel):    session_id: UUID    recent_turns: list[ConversationTurn]    referenced_task_ids: list[UUID]    referenced_context_ids: list[UUID]    conversation_summary: str | None = None    created_at: datetime    updated_at: datetime
```

### **Example retained context**

**You:** Voi, what would be the best database for our project?

**Voi:** SQLite should be sufficient for the initial release.

**You:** Have Claude implement that.

Voi remembers the preceding discussion and creates an assignment concerning SQLite.

The user does not need to repeat the technical decision.

### **Initial memory limits**

| Parameter                   | Proposed default                         |
| --------------------------- | ---------------------------------------- |
| Recent conversational turns | 20                                       |
| Recent task references      | 10                                       |
| Raw microphone recordings   | Not retained                             |
| Persistent transcripts      | Disabled                                 |
| Conversation summary        | Generated when necessary                 |
| Session expiration          | Follows conversational inactivity policy |

These limits should be configurable and supplemented by a model-token budget.

## **11. Memory retrieval**

Voi should retrieve information selectively rather than inject its entire history into every model request.

\#chatgpt-mermaid-\_r_3lk\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3lk\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3lk\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3lk\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3lk\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3lk\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3lk\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3lk\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3lk\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3lk\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3lk\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3lk\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3lk\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3lk\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3lk\_ p{margin:0;}#chatgpt-mermaid-\_r_3lk\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3lk\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3lk\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3lk\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3lk\_ .label text,#chatgpt-mermaid-\_r_3lk\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3lk\_ .node rect,#chatgpt-mermaid-\_r_3lk\_ .node circle,#chatgpt-mermaid-\_r_3lk\_ .node ellipse,#chatgpt-mermaid-\_r_3lk\_ .node polygon,#chatgpt-mermaid-\_r_3lk\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3lk\_ .rough-node .label text,#chatgpt-mermaid-\_r_3lk\_ .node .label text,#chatgpt-mermaid-\_r_3lk\_ .image-shape .label,#chatgpt-mermaid-\_r_3lk\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3lk\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3lk\_ .rough-node .label,#chatgpt-mermaid-\_r_3lk\_ .node .label,#chatgpt-mermaid-\_r_3lk\_ .image-shape .label,#chatgpt-mermaid-\_r_3lk\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3lk\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3lk\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3lk\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3lk\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3lk\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3lk\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3lk\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3lk\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3lk\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3lk\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3lk\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3lk\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3lk\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3lk\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3lk\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3lk\_ .icon-shape,#chatgpt-mermaid-\_r_3lk\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3lk\_ .icon-shape p,#chatgpt-mermaid-\_r_3lk\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3lk\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3lk\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3lk\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3lk\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3lk\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3lk\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3lk\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3lk\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3lk\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3lk\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3lk\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3lk\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3lk\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3lk\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3lk\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3lk\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3lk\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3lk\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3lk\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3lk\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3lk\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3lk\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3lk\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3lk\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3lk\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3lk\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3lk\_ .node rect,#chatgpt-mermaid-\_r_3lk\_ .node circle,#chatgpt-mermaid-\_r_3lk\_ .node ellipse,#chatgpt-mermaid-\_r_3lk\_ .node polygon,#chatgpt-mermaid-\_r_3lk\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3lk\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3lk\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3lk\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3lk\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3lk\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}User instructionDetermine relevantinformationRecent conversationReferenced assignmentsCurrent environmentCompleted resultsExplicit preferencesRelevant context bundleConversational reasoning

### **Retrieval examples**

| User instruction                 | Information retrieved                            |
| -------------------------------- | ------------------------------------------------ |
| "What's Claude doing?"           | Active Claude assignment records                 |
| "What did the research find?"    | Relevant completed task and artifacts            |
| "Tell it to try again."          | Referenced task and previous execution attempt   |
| "Where did you save the report?" | Artifact metadata                                |
| "Why did that fail?"             | Execution result and relevant error history      |
| "Continue what we were doing."   | Recent assignments and available session context |

Structured database queries are preferable to semantic retrieval when the target information is identifiable.

## **12. Crash recovery**

This is one of the more important reliability requirements.

Suppose Voi unexpectedly terminates while Claude is implementing authentication.

On restarting, SQLite may indicate that the assignment was running. That does not establish whether Claude is still executing.

\#chatgpt-mermaid-\_r_3lr\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3lr\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3lr\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3lr\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3lr\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3lr\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3lr\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3lr\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3lr\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3lr\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3lr\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3lr\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3lr\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3lr\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3lr\_ p{margin:0;}#chatgpt-mermaid-\_r_3lr\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3lr\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3lr\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3lr\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3lr\_ .label text,#chatgpt-mermaid-\_r_3lr\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3lr\_ .node rect,#chatgpt-mermaid-\_r_3lr\_ .node circle,#chatgpt-mermaid-\_r_3lr\_ .node ellipse,#chatgpt-mermaid-\_r_3lr\_ .node polygon,#chatgpt-mermaid-\_r_3lr\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3lr\_ .rough-node .label text,#chatgpt-mermaid-\_r_3lr\_ .node .label text,#chatgpt-mermaid-\_r_3lr\_ .image-shape .label,#chatgpt-mermaid-\_r_3lr\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3lr\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3lr\_ .rough-node .label,#chatgpt-mermaid-\_r_3lr\_ .node .label,#chatgpt-mermaid-\_r_3lr\_ .image-shape .label,#chatgpt-mermaid-\_r_3lr\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3lr\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3lr\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3lr\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3lr\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3lr\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3lr\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3lr\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3lr\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3lr\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3lr\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3lr\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3lr\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3lr\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3lr\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3lr\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3lr\_ .icon-shape,#chatgpt-mermaid-\_r_3lr\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3lr\_ .icon-shape p,#chatgpt-mermaid-\_r_3lr\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3lr\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3lr\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3lr\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3lr\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3lr\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3lr\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3lr\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3lr\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3lr\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3lr\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3lr\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3lr\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3lr\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3lr\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3lr\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3lr\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3lr\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3lr\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3lr\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3lr\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3lr\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3lr\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3lr\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3lr\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3lr\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3lr\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3lr\_ .node rect,#chatgpt-mermaid-\_r_3lr\_ .node circle,#chatgpt-mermaid-\_r_3lr\_ .node ellipse,#chatgpt-mermaid-\_r_3lr\_ .node polygon,#chatgpt-mermaid-\_r_3lr\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3lr\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3lr\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3lr\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3lr\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3lr\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Voi restartsLoad unfinished assignmentsInspect managed executionrecordsExecution status verified?Recover supervision wheresupportedMark interrupted or failedMark interruptedReconcile current stateResume normal operationRunningStoppedUnknown

### **Recovery policy**

| Previous state | Recovery behaviour                               |
| -------------- | ------------------------------------------------ |
| Completed      | Preserve result                                  |
| Cancelled      | Preserve terminal state                          |
| Queued         | Revalidate before scheduling                     |
| Running        | Verify actual execution                          |
| Cancelling     | Verify termination                               |
| Blocked        | Restore pending state and revalidate permissions |
| Interrupted    | Await safe recovery or user instruction          |

Process identifiers alone are insufficient to establish process identity because operating systems can reuse them.

Voi should associate managed processes with additional identity information and execution records.

**Consequential operations must never be automatically repeated merely because Voi restarted.**

## **13. Local storage structure**

Voi should follow conventional macOS application storage practices.

```
~/Library/Application Support/Voi/
├── voi.sqlite3
├── voi.sqlite3-wal
├── voi.sqlite3-shm
├── config.toml
│
├── artifacts/
│   ├── task-001/
│   └── task-002/
│
├── workspaces/
│   ├── task-003/
│   └── task-004/
│
├── backups/
└── migrations/

~/Library/Caches/Voi/
├── temporary/
└── research/

~/Library/Logs/Voi/
└── voi.log
```

API credentials should be stored in macOS Keychain rather than in the database or configuration file.

Temporary audio and screenshots should preferably remain in memory.

## **14. Information retention policy**

| Information                | Proposed retention                                      |
| -------------------------- | ------------------------------------------------------- |
| Raw microphone audio       | Not retained                                            |
| Raw screenshots            | Not retained by default                                 |
| Conversation transcripts   | Active session only                                     |
| Temporary research cache   | 24 hours                                                |
| Assignment history         | Until deleted                                           |
| Execution logs             | 30 days                                                 |
| Generated artifacts        | Until deleted                                           |
| Explicit preferences       | Until changed or deleted                                |
| Revoked permission records | Retained for accountability, subject to deletion policy |
| Database backups           | Most recent 3 backups                                   |

These are proposed product defaults. The user should be able to inspect and modify them.

Deleting a database record does not necessarily remove copies from existing backups, exported files or external providers. Voi must communicate the actual scope of deletion.

## **15. J.A.R.V.I.S. enhancements — Persistent intelligence**

Once the foundational State Store is reliable, we can introduce several higher-level capabilities.

### **A. Decision memory**

**You:** Voi, why did we decide against PostgreSQL?

**Voi:** We established that the application serves one local user and does not require distributed database infrastructure. SQLite was therefore sufficient.

Voi retains both decisions and their rationale.

### **B. Working-session restoration**

**You:** Voi, where did we leave off yesterday?

**Voi:** The voice integration was completed, Claude's authentication changes are awaiting review, and three integration tests remain unresolved.

Voi reconstructs a useful working context without requiring you to review historical conversations manually.

### **C. Cross-agent knowledge transfer**

**You:** Give Claude everything we established during the architecture discussion and have it implement the scheduler.

Voi retrieves the relevant decisions and constraints and converts them into a grounded agent assignment.

This directly eliminates the need to manually transfer context between AI applications.

### **D. Project intelligence**

Voi maintains an evolving structured understanding of each authorised project.

\#chatgpt-mermaid-\_r_3m6\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3m6\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3m6\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3m6\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3m6\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3m6\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3m6\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3m6\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3m6\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3m6\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3m6\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3m6\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3m6\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3m6\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3m6\_ p{margin:0;}#chatgpt-mermaid-\_r_3m6\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3m6\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3m6\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3m6\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3m6\_ .label text,#chatgpt-mermaid-\_r_3m6\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3m6\_ .node rect,#chatgpt-mermaid-\_r_3m6\_ .node circle,#chatgpt-mermaid-\_r_3m6\_ .node ellipse,#chatgpt-mermaid-\_r_3m6\_ .node polygon,#chatgpt-mermaid-\_r_3m6\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3m6\_ .rough-node .label text,#chatgpt-mermaid-\_r_3m6\_ .node .label text,#chatgpt-mermaid-\_r_3m6\_ .image-shape .label,#chatgpt-mermaid-\_r_3m6\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3m6\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3m6\_ .rough-node .label,#chatgpt-mermaid-\_r_3m6\_ .node .label,#chatgpt-mermaid-\_r_3m6\_ .image-shape .label,#chatgpt-mermaid-\_r_3m6\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3m6\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3m6\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3m6\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3m6\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3m6\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3m6\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3m6\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3m6\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3m6\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3m6\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3m6\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3m6\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3m6\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3m6\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3m6\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3m6\_ .icon-shape,#chatgpt-mermaid-\_r_3m6\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3m6\_ .icon-shape p,#chatgpt-mermaid-\_r_3m6\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3m6\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3m6\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3m6\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3m6\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3m6\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3m6\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3m6\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3m6\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3m6\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3m6\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3m6\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3m6\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3m6\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3m6\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3m6\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3m6\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3m6\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3m6\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3m6\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3m6\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3m6\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3m6\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3m6\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3m6\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3m6\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3m6\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3m6\_ .node rect,#chatgpt-mermaid-\_r_3m6\_ .node circle,#chatgpt-mermaid-\_r_3m6\_ .node ellipse,#chatgpt-mermaid-\_r_3m6\_ .node polygon,#chatgpt-mermaid-\_r_3m6\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3m6\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3m6\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3m6\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3m6\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3m6\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Project KnowledgeArchitectureTechnical decisionsCoding conventionsOutstanding issuesCompleted assignmentsProject objectives

Instead of repeatedly explaining your codebase, Voi establishes continuity across working sessions.

### **Enhancement ranking**

| Tier | Feature                          | Impressiveness | Difficulty |
| ---- | -------------------------------- | -------------- | ---------- |
| S    | Cross-agent knowledge transfer   | 10/10          | Medium     |
| S    | Working-session restoration      | 10/10          | Medium     |
| S    | Persistent project intelligence  | 10/10          | High       |
| S    | Learned procedural memory        | 10/10          | Very High  |
| A    | Decision memory                  | 9/10           | Low–Medium |
| A    | Historical conversational recall | 9/10           | Medium     |
| A    | Semantic memory retrieval        | 9/10           | Medium     |

I would prioritise cross-agent knowledge transfer. It directly serves our context-switching objective and builds naturally upon the existing task and conversation records.

## **16. Administrative interface**

Voi's terminal interface should support inspection and management of retained information.

```
voi tasks
voi tasks --history
voi task show <task_id>
voi task artifacts <task_id>

voi memory inspect
voi memory clear-session
voi memory forget <record_id>

voi storage status
voi storage backup
voi storage cleanup
```

Destructive storage operations must require appropriate confirmation.

The user should also be able to retrieve relevant information through voice.

**You:** Voi, what did you accomplish today?

**Voi:** I completed seven assignments: three code investigations, two research reports and two test runs. One coding assignment remains active.

That response must be derived from actual persisted records.

## **17. Repository structure**

```
src/voi/memory/
├── __init__.py
├── database.py
├── state_store.py
├── transactions.py
├── session_memory.py
├── retrieval.py
├── recovery.py
├── retention.py
│
├── repositories/
│   ├── tasks.py
│   ├── attempts.py
│   ├── contexts.py
│   ├── artifacts.py
│   ├── permissions.py
│   ├── events.py
│   └── commands.py
│
└── migrations/
    └── 001_initial.sql

tests/
├── unit/
│   ├── test_repositories.py
│   ├── test_memory_retrieval.py
│   └── test_retention.py
├── integration/
│   ├── test_transactions.py
│   ├── test_crash_recovery.py
│   └── test_database_migrations.py
└── property/
    ├── test_state_consistency.py
    └── test_command_idempotency.py
```

## **18. Testing and acceptance criteria**

| Test                                 | Expected result                                        |
| ------------------------------------ | ------------------------------------------------------ |
| Create an assignment                 | Record persists successfully                           |
| Restart Voi                          | Previous assignments remain accessible                 |
| Retrieve completed research          | Correct artifact is identified                         |
| Process duplicate command            | No duplicate assignment is created                     |
| Simulate transaction failure         | Related database changes roll back                     |
| Receive outdated execution result    | Current revision remains unaffected                    |
| Execute three concurrent assignments | No state corruption                                    |
| Simulate unexpected shutdown         | Unfinished execution is reconciled                     |
| Delete retained information          | Information is no longer retrieved from active storage |
| End a conversation                   | Temporary session memory is released                   |
| Revoke permission                    | Subsequent protected operations are blocked            |
| Inspect event history                | Significant committed transitions are traceable        |

### **Property-based testing invariants**

| ID         | Invariant                                                             |
| ---------- | --------------------------------------------------------------------- |
| MEM-INV-01 | Every execution attempt references an existing task.                  |
| MEM-INV-02 | Every artifact belongs to an identifiable execution attempt.          |
| MEM-INV-03 | Obsolete revisions cannot overwrite current state.                    |
| MEM-INV-04 | Duplicate commands cannot create duplicate local assignments.         |
| MEM-INV-05 | Failed transactions cannot leave partially committed state.           |
| MEM-INV-06 | Conversation expiration cannot terminate independent assignments.     |
| MEM-INV-07 | Persisted execution state is reconciled after unexpected termination. |

## **19. Alternative Angles — Storage architecture**

| Approach                          | Advantages                                        | Disadvantages                         | Best Suited When                 |
| --------------------------------- | ------------------------------------------------- | ------------------------------------- | -------------------------------- |
| SQLite + temporary session memory | Lightweight, transactional, easily deployed       | Limited semantic retrieval            | **Voi MVP — recommended**        |
| PostgreSQL                        | Greater scalability and concurrent write capacity | Unnecessary infrastructure            | Multi-user deployments           |
| SQLite + vector database          | Advanced semantic recall                          | Additional integration complexity     | Advanced contextual intelligence |
| Full event sourcing               | Comprehensive historical reconstruction           | Complex recovery and state management | Large transactional systems      |

SQLite with an event history is sufficient. We should introduce sophisticated memory retrieval only when a demonstrated product requirement justifies it.

## **20. Implementation priority**

| Priority | Capability                      |
| -------- | ------------------------------- |
| P0       | SQLite initialisation           |
| P0       | Database migrations             |
| P0       | Persistent task records         |
| P0       | Execution attempt records       |
| P0       | Context snapshot persistence    |
| P0       | Artifact metadata               |
| P0       | Transactional state updates     |
| P0       | Command deduplication           |
| P0       | Temporary conversational memory |
| P0       | Basic crash reconciliation      |
| P0       | Data inspection and deletion    |
| P1       | Decision memory                 |
| P1       | Cross-agent knowledge transfer  |
| P1       | Working-session restoration     |
| P1       | Automated backups               |
| P2       | Semantic retrieval              |
| P2       | Project knowledge graph         |
| P2       | Procedural memory               |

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
| 8. macOS Context Manager                         | Defined  |
| 9. State Store and Memory                        | Defined  |
| **10. Permission Engine**                        | **Next** |
| 11. Notification Manager                         | Pending  |
| 12. Process Supervisor and Application Lifecycle | Pending  |

**Decisions introduced:** SQLite WAL mode, asynchronous database access, coordinated writes, transactional state transitions, structured memory retrieval, command deduplication and conservative crash recovery.

**Outstanding risks:** Database performance, external process reconciliation, retention enforcement and integration with the orchestrator remain untested. The database schemas are preliminary, and the retention periods are defaults I have proposed rather than requirements you explicitly selected.

**Next: Component 10 — Permission Engine.** We will define the security policy, authorisation contracts, risk classification, agent containment, voice-based approvals, prompt injection protection and emergency safeguards.

### **Vocabulary of Note**

| Term           | Meaning                                                         | Example                                                 |
| -------------- | --------------------------------------------------------------- | ------------------------------------------------------- |
| Persistence    | Retaining information beyond the current execution session      | "Task persistence enables recovery after a restart."    |
| Transactional  | Performing related changes as a single consistent operation     | "State updates require transactional guarantees."       |
| Deduplication  | Identifying and preventing duplicate records or operations      | "Command deduplication prevents duplicate assignments." |
| Reconciliation | Establishing consistency between recorded and actual conditions | "Crash recovery begins with process reconciliation."    |
