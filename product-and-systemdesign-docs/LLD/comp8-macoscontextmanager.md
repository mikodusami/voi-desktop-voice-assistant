# **Voi — Low-Level System Design (LLD)**

**Component 8 of 12: macOS Context Manager**

Component 7 — Agent Manager and Claude Code Adapter — is accepted for our working design.

The Context Manager gives Voi environmental awareness. It allows the assistant to understand what the user is working on without requiring them to manually transfer information between applications.

This component directly addresses our governing problem of context switching. Instead of copying an error message into ChatGPT, explaining the project and identifying the relevant file, the user should simply be able to say:

> Voi, investigate this error while I continue working.

## **1. Design objectives**

| Objective               | Engineering requirement                                              |
| ----------------------- | -------------------------------------------------------------------- |
| Environmental awareness | Identify the user's active working environment.                      |
| Contextual grounding    | Resolve references such as "this", "that" and "here".                |
| Context preservation    | Retain the environment in which an assignment originated.            |
| Non-interference        | Observe without taking control of the desktop.                       |
| Privacy                 | Acquire only necessary, authorised information.                      |
| Efficiency              | Prefer structured information over expensive visual processing.      |
| Accuracy                | Distinguish verified environmental information from model inference. |
| Extensibility           | Support additional application-specific integrations.                |

## **2. Internal architecture**

\#chatgpt-mermaid-\_r_3dm\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3dm\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3dm\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3dm\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3dm\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3dm\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3dm\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3dm\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3dm\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3dm\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3dm\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3dm\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3dm\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3dm\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3dm\_ p{margin:0;}#chatgpt-mermaid-\_r_3dm\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3dm\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3dm\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3dm\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3dm\_ .label text,#chatgpt-mermaid-\_r_3dm\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3dm\_ .node rect,#chatgpt-mermaid-\_r_3dm\_ .node circle,#chatgpt-mermaid-\_r_3dm\_ .node ellipse,#chatgpt-mermaid-\_r_3dm\_ .node polygon,#chatgpt-mermaid-\_r_3dm\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3dm\_ .rough-node .label text,#chatgpt-mermaid-\_r_3dm\_ .node .label text,#chatgpt-mermaid-\_r_3dm\_ .image-shape .label,#chatgpt-mermaid-\_r_3dm\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3dm\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3dm\_ .rough-node .label,#chatgpt-mermaid-\_r_3dm\_ .node .label,#chatgpt-mermaid-\_r_3dm\_ .image-shape .label,#chatgpt-mermaid-\_r_3dm\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3dm\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3dm\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3dm\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3dm\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3dm\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3dm\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3dm\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3dm\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3dm\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3dm\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3dm\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3dm\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3dm\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3dm\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3dm\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3dm\_ .icon-shape,#chatgpt-mermaid-\_r_3dm\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3dm\_ .icon-shape p,#chatgpt-mermaid-\_r_3dm\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3dm\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3dm\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3dm\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3dm\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3dm\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3dm\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3dm\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3dm\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3dm\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3dm\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3dm\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3dm\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3dm\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3dm\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3dm\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3dm\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3dm\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3dm\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3dm\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3dm\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3dm\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3dm\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3dm\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3dm\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3dm\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3dm\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3dm\_ .node rect,#chatgpt-mermaid-\_r_3dm\_ .node circle,#chatgpt-mermaid-\_r_3dm\_ .node ellipse,#chatgpt-mermaid-\_r_3dm\_ .node polygon,#chatgpt-mermaid-\_r_3dm\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3dm\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3dm\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3dm\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3dm\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3dm\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Conversation ControllerContext ManagerApplication ObserverWindow InspectorAccessibility ReaderScreen Capture ServiceWorkspace ResolverContext BuilderMultimodal InterpretationContext SnapshotTask OrchestratorConversation ControllerPermission Engine

| Component                    | Responsibility                                               |
| ---------------------------- | ------------------------------------------------------------ |
| Application Observer         | Identify the foreground application and application changes. |
| Window Inspector             | Retrieve active window metadata.                             |
| Accessibility Reader         | Retrieve selected text and structured interface information. |
| Screen Capture Service       | Capture authorised visual content.                           |
| Workspace Resolver           | Identify relevant projects, files and directories.           |
| Context Builder              | Consolidate information into a structured snapshot.          |
| Application Adapter Registry | Support application-specific context retrieval.              |
| Context Anchor Manager       | Associate assignments with their originating environments.   |

The Context Manager is primarily observational. It must not independently modify files, click buttons or change application focus.

## **3. Technology selection**

| Capability                       | Technology                     |
| -------------------------------- | ------------------------------ |
| Active application detection     | AppKit `NSWorkspace`           |
| Application change detection     | `NSWorkspace` notifications    |
| Active window inspection         | macOS Accessibility APIs       |
| Selected text retrieval          | Accessibility APIs             |
| Screen capture                   | ScreenCaptureKit               |
| Python-native integration        | PyObjC                         |
| Visual interpretation            | Gemini multimodal capabilities |
| Repository identification        | Git                            |
| File revision verification       | SHA-256                        |
| Application-specific integration | Dedicated adapters             |
| Native fallback                  | Swift                          |

Apple exposes the necessary application observation, accessibility and screen capture mechanisms. PyObjC provides Python bindings for the relevant macOS frameworks.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://developer.apple.com&sz=32)

Apple Developer Documentation+3

I propose macOS 14 or later as our initial deployment target to simplify screenshot capture using `SCScreenshotManager`. This remains subject to your actual macOS version.

## **4. Context acquisition hierarchy**

Voi should retrieve information through the least intrusive mechanism capable of resolving the instruction.

\#chatgpt-mermaid-\_r_3e9\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3e9\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3e9\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3e9\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3e9\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3e9\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3e9\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3e9\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3e9\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3e9\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3e9\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3e9\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3e9\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3e9\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3e9\_ p{margin:0;}#chatgpt-mermaid-\_r_3e9\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3e9\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3e9\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3e9\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3e9\_ .label text,#chatgpt-mermaid-\_r_3e9\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3e9\_ .node rect,#chatgpt-mermaid-\_r_3e9\_ .node circle,#chatgpt-mermaid-\_r_3e9\_ .node ellipse,#chatgpt-mermaid-\_r_3e9\_ .node polygon,#chatgpt-mermaid-\_r_3e9\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3e9\_ .rough-node .label text,#chatgpt-mermaid-\_r_3e9\_ .node .label text,#chatgpt-mermaid-\_r_3e9\_ .image-shape .label,#chatgpt-mermaid-\_r_3e9\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3e9\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3e9\_ .rough-node .label,#chatgpt-mermaid-\_r_3e9\_ .node .label,#chatgpt-mermaid-\_r_3e9\_ .image-shape .label,#chatgpt-mermaid-\_r_3e9\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3e9\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3e9\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3e9\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3e9\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3e9\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3e9\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3e9\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3e9\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3e9\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3e9\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3e9\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3e9\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3e9\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3e9\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3e9\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3e9\_ .icon-shape,#chatgpt-mermaid-\_r_3e9\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3e9\_ .icon-shape p,#chatgpt-mermaid-\_r_3e9\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3e9\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3e9\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3e9\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3e9\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3e9\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3e9\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3e9\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3e9\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3e9\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3e9\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3e9\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3e9\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3e9\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3e9\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3e9\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3e9\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3e9\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3e9\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3e9\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3e9\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3e9\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3e9\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3e9\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3e9\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3e9\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3e9\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3e9\_ .node rect,#chatgpt-mermaid-\_r_3e9\_ .node circle,#chatgpt-mermaid-\_r_3e9\_ .node ellipse,#chatgpt-mermaid-\_r_3e9\_ .node polygon,#chatgpt-mermaid-\_r_3e9\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3e9\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3e9\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3e9\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3e9\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3e9\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Contextual instructionApplication metadataSufficient?Context snapshotApplication adapter oraccessibility APISufficient?Authorised screenshotMultimodal interpretationYesNoYesNo

| Level | Information                          | Acquisition cost |
| ----- | ------------------------------------ | ---------------- |
| L1    | Active application and process       | Very low         |
| L2    | Window title and document metadata   | Low              |
| L3    | Selected text and structured content | Low              |
| L4    | Workspace and repository information | Low–Medium       |
| L5    | Screenshot interpretation            | Medium–High      |
| L6    | Historical environmental context     | Medium           |

We should avoid capturing screenshots when structured information already answers the question.

## **5. Application awareness**

Voi maintains lightweight awareness of the foreground application.

An illustrative PyObjC implementation:

```
from AppKit import NSWorkspacedef get_active_application():    app = NSWorkspace.sharedWorkspace().frontmostApplication()    if app is None:        return None    return {        "name": app.localizedName(),        "bundle_id": app.bundleIdentifier(),        "pid": app.processIdentifier(),    }
```

### **Example output**

```
{
  "name": "Visual Studio Code",
  "bundle_id": "com.microsoft.VSCode",
  "pid": 4821
}
```

Voi can subscribe to application activation notifications instead of continuously polling the operating system.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://developer.apple.com&sz=32)

Apple Developer Documentation

However, foreground application awareness does not automatically establish which file or repository the user is working on.

## **6. Window and accessibility inspection**

The Accessibility subsystem provides access to structured information exposed by supported applications.

| Attribute                      | Purpose                                       |
| ------------------------------ | --------------------------------------------- |
| `kAXFocusedWindowAttribute`    | Identify the focused window                   |
| `kAXTitleAttribute`            | Retrieve its title                            |
| `kAXFocusedUIElementAttribute` | Identify the focused interface element        |
| `kAXSelectedTextAttribute`     | Retrieve selected text where available        |
| `kAXDocumentAttribute`         | Retrieve document information where available |
| `kAXRoleAttribute`             | Identify the interface element's role         |

Apple exposes these mechanisms through its Accessibility API. The process must have appropriate accessibility authorisation, and individual applications may not expose every attribute.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://developer.apple.com&sz=32)

Apple Developer Documentation+2

### **Expected interaction**

**You:** Voi, explain this paragraph.

Voi attempts to retrieve the selected text through the Accessibility API. If successful, it can answer without capturing your screen.

If the application does not expose the selection, Voi may request an authorised screenshot or ask a brief clarifying question.

It should never simulate `Cmd+C` as its default mechanism, because doing so interferes with the user's clipboard and potentially their workflow.

## **7. Screen capture architecture**

Screen capture is an on-demand capability, not a continuously operating surveillance mechanism.

GeminiScreenCaptureKitPermission EngineContext ManagerConversation ControllerUserGeminiScreenCaptureKitPermission EngineContext ManagerConversation ControllerUser#chatgpt-mermaid-\_r_3f7\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3f7\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3f7\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3f7\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3f7\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3f7\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3f7\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3f7\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3f7\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3f7\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3f7\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3f7\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3f7\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3f7\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3f7\_ p{margin:0;}#chatgpt-mermaid-\_r_3f7\_ .actor{stroke:rgb(83, 154, 248);fill:rgb(222, 234, 251);stroke-width:1;}#chatgpt-mermaid-\_r_3f7\_ rect.actor.outer-path[data-look="neo"]{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3f7\_ rect.note[data-look="neo"]{stroke:rgb(107, 198, 127);fill:rgb(243, 243, 243);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3f7\_ text.actor>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_3f7\_ .actor-line{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3f7\_ .innerArc{stroke-width:1.5;stroke-dasharray:none;}#chatgpt-mermaid-\_r_3f7\_ .messageLine0{stroke-width:1.5;stroke-dasharray:none;stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_3f7\_ .messageLine1{stroke-width:1.5;stroke-dasharray:2,2;stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_3f7\_ [id$="-arrowhead"] path{fill:rgb(97, 97, 97);stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_3f7\_ .sequenceNumber{fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3f7\_ [id$="-sequencenumber"]{fill:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_3f7\_ [id$="-crosshead"] path{fill:rgb(97, 97, 97);stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_3f7\_ .messageText{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_3f7\_ .labelBox{stroke:rgba(0, 0, 0, 0.1);fill:rgb(252, 252, 252);filter:none;}#chatgpt-mermaid-\_r_3f7\_ .labelText,#chatgpt-mermaid-\_r_3f7\_ .labelText>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_3f7\_ .loopText,#chatgpt-mermaid-\_r_3f7\_ .loopText>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_3f7\_ .sectionTitle,#chatgpt-mermaid-\_r_3f7\_ .sectionTitle>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_3f7\_ .loopLine{stroke-width:2px;stroke-dasharray:2,2;stroke:rgba(0, 0, 0, 0.1);fill:rgba(0, 0, 0, 0.1);}#chatgpt-mermaid-\_r_3f7\_ .note{stroke:rgb(107, 198, 127);fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3f7\_ .noteText,#chatgpt-mermaid-\_r_3f7\_ .noteText>tspan{fill:rgb(13, 13, 13);stroke:none;font-weight:normal;}#chatgpt-mermaid-\_r_3f7\_ .activation0{fill:rgb(243, 243, 243);stroke:hsl(0, 0%, 85.2941176471%);}#chatgpt-mermaid-\_r_3f7\_ .activation1{fill:rgb(243, 243, 243);stroke:hsl(0, 0%, 85.2941176471%);}#chatgpt-mermaid-\_r_3f7\_ .activation2{fill:rgb(243, 243, 243);stroke:hsl(0, 0%, 85.2941176471%);}#chatgpt-mermaid-\_r_3f7\_ .actorPopupMenu{position:absolute;}#chatgpt-mermaid-\_r_3f7\_ .actorPopupMenuPanel{position:absolute;fill:rgb(222, 234, 251);box-shadow:0px 8px 16px 0px rgba(0,0,0,0.2);filter:drop-shadow(3px 5px 2px rgb(0 0 0 / 0.4));}#chatgpt-mermaid-\_r_3f7\_ .actor-man circle,#chatgpt-mermaid-\_r_3f7\_ line{fill:rgb(222, 234, 251);stroke-width:2px;}#chatgpt-mermaid-\_r_3f7\_ g rect.rect{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3f7\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3f7\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3f7\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3f7\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3f7\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3f7\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3f7\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3f7\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3f7\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3f7\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3f7\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3f7\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3f7\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3f7\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3f7\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3f7\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3f7\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3f7\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Explain this errorAcquire visual contextValidate screen permissionAuthorisedCapture relevant windowScreenshotTransmit authorised imageInterpretationSpoken explanation

### **Screenshot policy**

| Parameter                | Proposed default                    |
| ------------------------ | ----------------------------------- |
| Capture frequency        | On demand                           |
| Preferred capture target | Active application window           |
| Full desktop capture     | Only when necessary and authorised  |
| Maximum image dimension  | 1600 pixels, configurable           |
| Image format             | PNG or JPEG                         |
| Persistent image storage | Disabled                            |
| Continuous video         | Disabled                            |
| Transmission             | Authorised contextual requests only |

ScreenCaptureKit supports filtered screen capture and individual screenshot acquisition. Apple requires appropriate screen recording permission before capturing content.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://developer.apple.com&sz=32)

Apple Developer Documentation+1

## **8. Workspace resolution**

This is particularly important for our pair-programming experience.

When the user says:

> Have Claude investigate this project.

Voi must establish the correct repository rather than simply infer a directory from a screenshot.

### **Resolution order**

| Priority | Source                                              |
| -------- | --------------------------------------------------- |
| 1        | Explicit workspace specified by the user            |
| 2        | Application adapter reporting the current workspace |
| 3        | Verified active document path                       |
| 4        | Configured default project                          |
| 5        | Window-title inference followed by validation       |
| 6        | Spoken clarification                                |

Once a candidate directory is established, Voi can verify the repository root:

```
git -C /path/to/project rev-parse --show-toplevel
```

Additional metadata can include:

```
git rev-parse HEAD
git branch --show-current
git status --porcelain
```

These operations must be performed within authorised workspace boundaries.

The resulting context should establish whether the repository contains uncommitted changes that might be relevant to a delegated assignment.

## **9. Application-specific adapters**

Generic macOS APIs cannot reliably expose every application's internal state.

For this reason, Voi should support application-specific context adapters.

\#chatgpt-mermaid-\_r_3fs\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3fs\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3fs\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3fs\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3fs\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3fs\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3fs\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3fs\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3fs\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3fs\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3fs\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3fs\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3fs\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3fs\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3fs\_ p{margin:0;}#chatgpt-mermaid-\_r_3fs\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3fs\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3fs\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3fs\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3fs\_ .label text,#chatgpt-mermaid-\_r_3fs\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3fs\_ .node rect,#chatgpt-mermaid-\_r_3fs\_ .node circle,#chatgpt-mermaid-\_r_3fs\_ .node ellipse,#chatgpt-mermaid-\_r_3fs\_ .node polygon,#chatgpt-mermaid-\_r_3fs\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3fs\_ .rough-node .label text,#chatgpt-mermaid-\_r_3fs\_ .node .label text,#chatgpt-mermaid-\_r_3fs\_ .image-shape .label,#chatgpt-mermaid-\_r_3fs\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3fs\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3fs\_ .rough-node .label,#chatgpt-mermaid-\_r_3fs\_ .node .label,#chatgpt-mermaid-\_r_3fs\_ .image-shape .label,#chatgpt-mermaid-\_r_3fs\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3fs\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3fs\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3fs\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3fs\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3fs\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3fs\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3fs\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3fs\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3fs\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3fs\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3fs\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3fs\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3fs\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3fs\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3fs\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3fs\_ .icon-shape,#chatgpt-mermaid-\_r_3fs\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3fs\_ .icon-shape p,#chatgpt-mermaid-\_r_3fs\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3fs\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3fs\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3fs\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3fs\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3fs\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3fs\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3fs\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3fs\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3fs\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3fs\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3fs\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3fs\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3fs\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3fs\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3fs\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3fs\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3fs\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3fs\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3fs\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3fs\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3fs\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3fs\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3fs\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3fs\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3fs\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3fs\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3fs\_ .node rect,#chatgpt-mermaid-\_r_3fs\_ .node circle,#chatgpt-mermaid-\_r_3fs\_ .node ellipse,#chatgpt-mermaid-\_r_3fs\_ .node polygon,#chatgpt-mermaid-\_r_3fs\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3fs\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3fs\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3fs\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3fs\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3fs\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Application Adapter RegistryGeneric macOS AdapterVS Code AdapterTerminal AdapterFinder AdapterFuture Browser AdapterFuture Document Adapter

| Application        | Context capabilities                            | Priority |
| ------------------ | ----------------------------------------------- | -------- |
| Generic macOS      | Application name, window, screenshot            | P0       |
| VS Code            | Workspace, active file, selected code           | P1       |
| Finder             | Directory and selected files                    | P1       |
| Terminal           | Configured workspace and session metadata       | P1       |
| Safari / Chrome    | Page title and supported contextual information | P1       |
| Word / Pages       | Document and selection information              | P2       |
| Other applications | Adapter-dependent                               | P2       |

### **Common adapter interface**

```
from typing import Protocolclass ContextAdapter(Protocol):    def supports(self, bundle_id: str) -> bool:        ...    async def get_context(self) -> ContextSnapshot:        ...    async def get_selection(self) -> str | None:        ...    async def get_workspace(self) -> str | None:        ...
```

## **10. VS Code integration — A high-value enhancement**

A lightweight VS Code extension could materially improve Voi's accuracy and reduce dependence on screenshots.

VS Code's extension API exposes active editors, workspace folders, document content and selections.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://code.visualstudio.com&sz=32)

Visual Studio Code Extension API+1

The extension could communicate with Voi through its existing local Unix socket.

\#chatgpt-mermaid-\_r_3gd\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3gd\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3gd\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3gd\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3gd\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3gd\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3gd\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3gd\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3gd\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3gd\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3gd\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3gd\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3gd\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3gd\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3gd\_ p{margin:0;}#chatgpt-mermaid-\_r_3gd\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3gd\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3gd\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3gd\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3gd\_ .label text,#chatgpt-mermaid-\_r_3gd\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3gd\_ .node rect,#chatgpt-mermaid-\_r_3gd\_ .node circle,#chatgpt-mermaid-\_r_3gd\_ .node ellipse,#chatgpt-mermaid-\_r_3gd\_ .node polygon,#chatgpt-mermaid-\_r_3gd\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3gd\_ .rough-node .label text,#chatgpt-mermaid-\_r_3gd\_ .node .label text,#chatgpt-mermaid-\_r_3gd\_ .image-shape .label,#chatgpt-mermaid-\_r_3gd\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3gd\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3gd\_ .rough-node .label,#chatgpt-mermaid-\_r_3gd\_ .node .label,#chatgpt-mermaid-\_r_3gd\_ .image-shape .label,#chatgpt-mermaid-\_r_3gd\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3gd\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3gd\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3gd\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3gd\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3gd\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3gd\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3gd\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3gd\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3gd\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3gd\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3gd\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3gd\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3gd\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3gd\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3gd\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3gd\_ .icon-shape,#chatgpt-mermaid-\_r_3gd\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3gd\_ .icon-shape p,#chatgpt-mermaid-\_r_3gd\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3gd\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3gd\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3gd\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3gd\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3gd\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3gd\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3gd\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3gd\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3gd\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3gd\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3gd\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3gd\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3gd\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3gd\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3gd\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3gd\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3gd\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3gd\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3gd\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3gd\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3gd\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3gd\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3gd\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3gd\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3gd\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3gd\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3gd\_ .node rect,#chatgpt-mermaid-\_r_3gd\_ .node circle,#chatgpt-mermaid-\_r_3gd\_ .node ellipse,#chatgpt-mermaid-\_r_3gd\_ .node polygon,#chatgpt-mermaid-\_r_3gd\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3gd\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3gd\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3gd\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3gd\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3gd\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}VS Code ExtensionActive fileSelected codeWorkspaceDocument versionLocal IPCVoi Context Manager

### **Example context payload**

```
{
  "application": "Visual Studio Code",
  "workspace": "/Users/user/projects/voi",
  "active_file": "src/auth.py",
  "language": "python",
  "selection": {
    "start_line": 42,
    "end_line": 58,
    "text": "def validate_token(token): ..."
  },
  "document_version": 17,
  "is_dirty": true
}
```

This gives Voi precise knowledge of what the user is referring to, including unsaved editor content.

**You:** Voi, have Claude improve this function.

Voi retrieves the exact function, its file, the repository and relevant revision information, then delegates the assignment.

No screenshots, copying, pasting or manual prompt construction are required.

Although this integration is classified as P1, I would prioritise it immediately after the core MVP because it directly strengthens our signature demonstration.

## **11. Context Anchoring**

Context Anchoring allows Voi to remember where an assignment belongs even after the user changes applications.

\#chatgpt-mermaid-\_r_3h0\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_3h0\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3h0\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_3h0\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_3h0\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3h0\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_3h0\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_3h0\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_3h0\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_3h0\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_3h0\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_3h0\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3h0\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3h0\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_3h0\_ p{margin:0;}#chatgpt-mermaid-\_r_3h0\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3h0\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3h0\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3h0\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_3h0\_ .label text,#chatgpt-mermaid-\_r_3h0\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3h0\_ .node rect,#chatgpt-mermaid-\_r_3h0\_ .node circle,#chatgpt-mermaid-\_r_3h0\_ .node ellipse,#chatgpt-mermaid-\_r_3h0\_ .node polygon,#chatgpt-mermaid-\_r_3h0\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_3h0\_ .rough-node .label text,#chatgpt-mermaid-\_r_3h0\_ .node .label text,#chatgpt-mermaid-\_r_3h0\_ .image-shape .label,#chatgpt-mermaid-\_r_3h0\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_3h0\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_3h0\_ .rough-node .label,#chatgpt-mermaid-\_r_3h0\_ .node .label,#chatgpt-mermaid-\_r_3h0\_ .image-shape .label,#chatgpt-mermaid-\_r_3h0\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_3h0\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_3h0\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3h0\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3h0\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_3h0\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_3h0\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3h0\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3h0\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3h0\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_3h0\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3h0\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3h0\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3h0\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_3h0\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_3h0\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_3h0\_ .icon-shape,#chatgpt-mermaid-\_r_3h0\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_3h0\_ .icon-shape p,#chatgpt-mermaid-\_r_3h0\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_3h0\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_3h0\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_3h0\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_3h0\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_3h0\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_3h0\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_3h0\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_3h0\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_3h0\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3h0\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_3h0\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_3h0\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_3h0\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3h0\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_3h0\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_3h0\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3h0\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_3h0\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_3h0\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3h0\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_3h0\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_3h0\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3h0\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_3h0\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_3h0\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_3h0\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_3h0\_ .node rect,#chatgpt-mermaid-\_r_3h0\_ .node circle,#chatgpt-mermaid-\_r_3h0\_ .node ellipse,#chatgpt-mermaid-\_r_3h0\_ .node polygon,#chatgpt-mermaid-\_r_3h0\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_3h0\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_3h0\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_3h0\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_3h0\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_3h0\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}User selects code in VS CodeDelegates assignmentCreate immutable contextsnapshotClaude executesindependentlyUser switches to SafariAssignment completesRetrieve original contextDeliver result to originalworkspace

### **Context anchor model**

```
from datetime import datetimefrom uuid import UUIDfrom pydantic import BaseModelclass ContextAnchor(BaseModel):    id: UUID    snapshot_id: UUID    workspace_path: str | None = None    target_file: str | None = None    target_start_line: int | None = None    target_end_line: int | None = None    content_hash: str | None = None    git_revision: str | None = None    document_version: int | None = None    result_destination: str | None = None    created_at: datetime
```

The snapshot captures the originating environment. The anchor establishes where the task and its eventual results belong.

## **12. Context drift and conflict detection**

A task may take several minutes. During that time, the original file may change.

Consider:

1. You delegate an assignment concerning lines 40–60.
2. You continue editing the file.
3. Claude returns a proposed modification.
4. The original function now appears on lines 75–95.

Blindly applying the modification to lines 40–60 would be incorrect.

Voi must detect **context drift**.

| Validation mechanism      | Purpose                                        |
| ------------------------- | ---------------------------------------------- |
| File content hash         | Detect changed file contents                   |
| Git revision              | Identify repository version                    |
| Document version          | Detect unsaved editor changes                  |
| Selected content matching | Locate the original code or passage            |
| Git diff                  | Identify potentially conflicting modifications |

### **Integration policy**

| Original context         | Behaviour                                             |
| ------------------------ | ----------------------------------------------------- |
| Unchanged                | Apply authorised result                               |
| Changed without conflict | Prepare or apply a validated patch within permissions |
| Changed with conflict    | Preserve both versions and report                     |
| Original file moved      | Resolve only if identity can be verified              |
| Original file deleted    | Preserve result separately                            |
| Context uncertain        | Request clarification                                 |

For the MVP, preserving a reviewable artifact is preferable to attempting sophisticated automatic conflict resolution.

## **13. Environmental observation strategy**

Voi will use a hybrid observation model.

| Information            | Acquisition strategy          |
| ---------------------- | ----------------------------- |
| Foreground application | Event-driven                  |
| Window title           | On demand                     |
| Selected text          | On demand                     |
| Screen contents        | On demand                     |
| Workspace metadata     | On demand or adapter-supplied |
| File contents          | Task-specific                 |
| Historical activity    | Not continuously collected    |

This creates the perception of ambient intelligence without continuously recording the user's activities.

When the user begins a contextual instruction, Voi should capture relevant application identity promptly. Otherwise, a change of application while the model is interpreting the instruction could cause it to target the wrong environment.

## **14. Privacy and permission controls**

| Permission               | Required for                              |
| ------------------------ | ----------------------------------------- |
| Microphone               | Voice interaction                         |
| Accessibility            | Structured application inspection         |
| Screen recording         | Screenshot acquisition                    |
| Filesystem authorisation | Access to designated directories          |
| Automation permission    | Certain application-specific integrations |

Voi should expose a diagnostic command:

```
voi doctor
```

Illustrative output:

```
Microphone access       GRANTED
Accessibility access    GRANTED
Screen recording        NOT GRANTED
Workspace access        GRANTED
Claude integration      READY
Voice provider           READY
```

Missing permissions must degrade individual capabilities rather than prevent the entire application from functioning.

Accessibility permission grants substantial operating-system access. Voi should use it for observation only unless a separately authorised action explicitly requires more.

## **15. Context Manager interface**

```
class ContextManager:    async def get_active_application(self):        ...    async def get_active_window(self):        ...    async def capture_snapshot(        self,        request: ContextRequest,    ) -> ContextSnapshot:        ...    async def resolve_workspace(self):        ...    async def get_selected_content(self):        ...    async def capture_screen(self):        ...    async def create_anchor(        self,        snapshot: ContextSnapshot,    ) -> ContextAnchor:        ...    async def validate_anchor(        self,        anchor: ContextAnchor,    ) -> AnchorValidationResult:        ...
```

The Context Manager returns environmental information. It does not independently authorise modifications or initiate assignments.

## **16. Contextual intelligence enhancements**

| Tier | Feature                                   | Impressiveness | Difficulty  |
| ---- | ----------------------------------------- | -------------- | ----------- |
| S    | Voice-controlled selected-code delegation | 10/10          | Medium      |
| S    | Context Anchoring and result placement    | 10/10          | Medium–High |
| S    | Shared human–AI workspace awareness       | 10/10          | High        |
| S    | Cross-application workflow intelligence   | 10/10          | Very High   |
| A    | On-demand screenshot interpretation       | 9/10           | Medium      |
| A    | Automatic workspace detection             | 9/10           | Medium      |
| A    | Intelligent context-drift detection       | 9/10           | Medium–High |
| A    | Working-session restoration               | 9/10           | Medium–High |
| B    | Active application awareness              | 8/10           | Low         |

These are subjective demonstration-impact and implementation-difficulty estimates.

## **17. Repository structure**

```
src/voi/context/
├── __init__.py
├── manager.py
├── models.py
├── snapshot.py
├── anchor.py
├── resolver.py
├── validation.py
├── registry.py
│
└── adapters/
    ├── base.py
    ├── generic.py
    ├── vscode.py
    └── terminal.py

src/voi/platform/macos/
├── applications.py
├── accessibility.py
├── screen_capture.py
└── permissions.py

extensions/
└── vscode/
    ├── package.json
    └── src/

tests/
├── unit/
│   ├── test_context_resolution.py
│   ├── test_context_anchors.py
│   └── test_context_drift.py
└── integration/
    ├── test_macos_context.py
    └── test_screen_capture.py
```

The VS Code extension is optional. We should not introduce it until the generic context pipeline works.

## **18. Alternative Angles — Environmental awareness**

| Approach                        | Advantages                              | Disadvantages                          | Best Suited When          |
| ------------------------------- | --------------------------------------- | -------------------------------------- | ------------------------- |
| Screenshot-only                 | Broad application compatibility         | Expensive, imprecise, privacy concerns | Rapid visual prototypes   |
| Accessibility-first             | Structured information and low overhead | Uneven application support             | General macOS integration |
| Application-specific extensions | Precise workspace and document context  | Requires individual integrations       | Pair programming          |
| Hybrid context acquisition      | Balances accuracy and compatibility     | Multiple acquisition mechanisms        | **Voi — recommended**     |

The hybrid approach gives us broad compatibility without sacrificing precision in the applications that matter most.

## **19. Testing and acceptance criteria**

| Test                                  | Expected result                                    |
| ------------------------------------- | -------------------------------------------------- |
| Switch from VS Code to Safari         | Active application updates correctly               |
| Request screen explanation            | Authorised window content is interpreted           |
| Delegate work and switch applications | Original task context remains unchanged            |
| Select code in a supported editor     | Relevant content is retrieved                      |
| Request ambiguous workspace           | Voi clarifies rather than inventing a path         |
| Modify a file during agent execution  | Context drift is detected                          |
| Revoke screen access                  | Further screenshots are prevented                  |
| Deny Accessibility permission         | Other Voi capabilities remain operational          |
| Execute three contextual assignments  | Independent snapshots are preserved                |
| Capture application context           | Mouse, keyboard and window focus remain unaffected |

## **20. Implementation priority**

| Priority | Capability                         |
| -------- | ---------------------------------- |
| P0       | Active application detection       |
| P0       | Active window awareness            |
| P0       | On-demand screenshot capture       |
| P0       | Multimodal screen interpretation   |
| P0       | Explicit workspace configuration   |
| P0       | Immutable context snapshots        |
| P0       | Task Context Anchoring             |
| P0       | Permission enforcement             |
| P0       | Basic context-drift detection      |
| P1       | Selected-text retrieval            |
| P1       | VS Code extension                  |
| P1       | Automatic workspace resolution     |
| P1       | Precise result placement           |
| P2       | Historical environmental awareness |
| P2       | Continuous workflow understanding  |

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
| **9. State Store and Memory**                    | **Next** |
| 10. Permission Engine                            | Pending  |
| 11. Notification Manager                         | Pending  |
| 12. Process Supervisor and Application Lifecycle | Pending  |

**Decisions introduced:** Accessibility-first context acquisition, on-demand screenshots, immutable context snapshots, application-specific adapters, context-drift detection and optional VS Code integration.

**Outstanding risks:** Accessibility compatibility, macOS permissions, PyObjC integration and accurate workspace resolution remain untested. The proposed macOS 14 minimum version and optional VS Code extension are engineering decisions I introduced to simplify implementation.

**Next: Component 9 — State Store and Memory.** We will define Voi's SQLite database schema, persistence layer, task history, transactional guarantees, conversational memory, crash recovery and information retention policies.

### **Vocabulary of Note**

| Term          | Meaning                                                   | Example                                                          |
| ------------- | --------------------------------------------------------- | ---------------------------------------------------------------- |
| Context drift | Changes in the environment after an assignment originates | "Voi must detect context drift before applying changes."         |
| Intrusive     | Unnecessarily interfering with privacy or activity        | "Context acquisition should not become intrusive."               |
| Immutable     | Unchangeable after creation                               | "Each assignment retains an immutable context snapshot."         |
| IPC           | Interprocess communication                                | "The VS Code extension communicates with Voi through local IPC." |
