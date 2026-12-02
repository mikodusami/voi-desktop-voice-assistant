# **Voi — Technical Feasibility**

**Phase 4 | Target platform: macOS**

We will develop Voi as a **local-first, background-running macOS application, with voice as its primary interface and the terminal as its administrative interface.**

This eliminates the need for Electron, React, a conventional frontend or a separate application window. We are building a system-level assistant, not a web application.

## **1. Platform feasibility**

macOS provides native capabilities that correspond well to our requirements.

| Requirement                     | Available mechanism                | Feasibility |
| ------------------------------- | ---------------------------------- | ----------- |
| Background operation            | User-level background process      | High        |
| Microphone access               | Core Audio / AVFoundation          | High        |
| Wake-word detection             | Porcupine                          | High        |
| Active application detection    | NSWorkspace                        | High        |
| Active window detection         | Accessibility APIs                 | High        |
| Screen awareness                | ScreenCaptureKit                   | High        |
| Filesystem operations           | Native filesystem APIs             | High        |
| Terminal execution              | Subprocess management              | High        |
| Concurrent assignments          | Asynchronous execution             | High        |
| Application automation          | AppleScript / Accessibility APIs   | Medium      |
| Independent graphical workspace | Virtualisation or remote workspace | Low for MVP |

Apple provides native mechanisms for screen capture, active application detection and microphone access. Screen recording and microphone access require user authorisation.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://developer.apple.com&sz=32)

Apple Developer Documentation+2

We should avoid requiring elevated privileges or running Voi as a root process.

## **2. The most important technical decision: voice architecture**

There are two principal approaches to building a conversational voice assistant.

### **Approach A — Cascaded speech pipeline**

\#chatgpt-mermaid-\_r_19j\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_19j\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_19j\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_19j\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_19j\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_19j\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_19j\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_19j\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_19j\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_19j\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_19j\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_19j\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_19j\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_19j\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_19j\_ p{margin:0;}#chatgpt-mermaid-\_r_19j\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_19j\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_19j\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_19j\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_19j\_ .label text,#chatgpt-mermaid-\_r_19j\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_19j\_ .node rect,#chatgpt-mermaid-\_r_19j\_ .node circle,#chatgpt-mermaid-\_r_19j\_ .node ellipse,#chatgpt-mermaid-\_r_19j\_ .node polygon,#chatgpt-mermaid-\_r_19j\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_19j\_ .rough-node .label text,#chatgpt-mermaid-\_r_19j\_ .node .label text,#chatgpt-mermaid-\_r_19j\_ .image-shape .label,#chatgpt-mermaid-\_r_19j\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_19j\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_19j\_ .rough-node .label,#chatgpt-mermaid-\_r_19j\_ .node .label,#chatgpt-mermaid-\_r_19j\_ .image-shape .label,#chatgpt-mermaid-\_r_19j\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_19j\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_19j\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_19j\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_19j\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_19j\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_19j\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_19j\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_19j\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_19j\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_19j\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_19j\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_19j\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_19j\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_19j\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_19j\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_19j\_ .icon-shape,#chatgpt-mermaid-\_r_19j\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_19j\_ .icon-shape p,#chatgpt-mermaid-\_r_19j\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_19j\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_19j\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_19j\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_19j\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_19j\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_19j\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_19j\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_19j\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_19j\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_19j\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_19j\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_19j\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_19j\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_19j\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_19j\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_19j\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_19j\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_19j\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_19j\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_19j\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_19j\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_19j\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_19j\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_19j\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_19j\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_19j\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_19j\_ .node rect,#chatgpt-mermaid-\_r_19j\_ .node circle,#chatgpt-mermaid-\_r_19j\_ .node ellipse,#chatgpt-mermaid-\_r_19j\_ .node polygon,#chatgpt-mermaid-\_r_19j\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_19j\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_19j\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_19j\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_19j\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_19j\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}MicrophoneSpeech to textLanguage modelText to speechSpeaker

Each stage operates independently. We can select different providers for transcription, intelligence and speech synthesis.

### **Approach B — Native speech-to-speech**

\#chatgpt-mermaid-\_r_19k\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_19k\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_19k\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_19k\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_19k\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_19k\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_19k\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_19k\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_19k\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_19k\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_19k\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_19k\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_19k\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_19k\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_19k\_ p{margin:0;}#chatgpt-mermaid-\_r_19k\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_19k\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_19k\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_19k\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_19k\_ .label text,#chatgpt-mermaid-\_r_19k\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_19k\_ .node rect,#chatgpt-mermaid-\_r_19k\_ .node circle,#chatgpt-mermaid-\_r_19k\_ .node ellipse,#chatgpt-mermaid-\_r_19k\_ .node polygon,#chatgpt-mermaid-\_r_19k\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_19k\_ .rough-node .label text,#chatgpt-mermaid-\_r_19k\_ .node .label text,#chatgpt-mermaid-\_r_19k\_ .image-shape .label,#chatgpt-mermaid-\_r_19k\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_19k\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_19k\_ .rough-node .label,#chatgpt-mermaid-\_r_19k\_ .node .label,#chatgpt-mermaid-\_r_19k\_ .image-shape .label,#chatgpt-mermaid-\_r_19k\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_19k\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_19k\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_19k\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_19k\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_19k\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_19k\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_19k\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_19k\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_19k\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_19k\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_19k\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_19k\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_19k\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_19k\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_19k\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_19k\_ .icon-shape,#chatgpt-mermaid-\_r_19k\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_19k\_ .icon-shape p,#chatgpt-mermaid-\_r_19k\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_19k\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_19k\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_19k\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_19k\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_19k\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_19k\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_19k\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_19k\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_19k\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_19k\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_19k\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_19k\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_19k\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_19k\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_19k\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_19k\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_19k\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_19k\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_19k\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_19k\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_19k\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_19k\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_19k\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_19k\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_19k\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_19k\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_19k\_ .node rect,#chatgpt-mermaid-\_r_19k\_ .node circle,#chatgpt-mermaid-\_r_19k\_ .node ellipse,#chatgpt-mermaid-\_r_19k\_ .node polygon,#chatgpt-mermaid-\_r_19k\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_19k\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_19k\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_19k\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_19k\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_19k\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}MicrophoneRealtime multimodal modelSpeakerVoi task orchestratorBackground agents

A realtime model handles conversational audio while Voi manages assignments independently.

### **Alternative Angles**

| Approach                | Advantages                                              | Disadvantages                                      | Best Suited When               |
| ----------------------- | ------------------------------------------------------- | -------------------------------------------------- | ------------------------------ |
| Cascaded pipeline       | Provider flexibility, inspectable intermediate text     | Additional integration and latency                 | Maximum engineering control    |
| Native speech-to-speech | Natural conversation, low latency, interruption support | Provider dependence                                | Immersive voice assistants     |
| Hybrid architecture     | Natural conversation with independent execution models  | Moderate architectural complexity                  | **Voi — recommended**          |
| Fully local models      | Privacy and offline operation                           | Hardware demands and potential quality limitations | Privacy-focused future release |

**I recommend the hybrid architecture.**

Use a realtime speech-to-speech model for the conversational experience, but delegate complex work to independent agents and tools.

Voi's conversational intelligence and its operational intelligence should be separate responsibilities. That separation is essential if Voi is to remain responsive while carrying out lengthy assignments.

## **3. Voice model selection**

Our voice model must support natural conversation, interruption, low-latency responses, environmental context and function calling.

| Model                        | Voice quality                 | Function calling             | Suitability                    |
| ---------------------------- | ----------------------------- | ---------------------------- | ------------------------------ |
| Gemini 3.8 Live              | High                          | Synchronous and asynchronous | Excellent                      |
| GPT-Realtime-2.1             | High                          | Supported                    | Excellent                      |
| GPT-Realtime-2.1 mini        | High                          | Supported                    | Strong, lower-cost alternative |
| Local Whisper + Claude + TTS | Dependent on synthesis engine | Supported through Claude     | Flexible but more complex      |

Gemini 3.8 Live is particularly interesting because its API explicitly supports asynchronous function calling, allowing conversation to continue while external operations execute. It also accepts audio, images and text, which aligns with Voi's environmental awareness requirements.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://aistudio.google.com&sz=32)

Google AI Studio+2

OpenAI's Realtime API also supports natural speech interruption, voice activity detection and function calling.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://developers.openai.com&sz=32)

OpenAI API+2

**Provisional selection: Gemini Live for conversation and Claude for complex execution.**

Regardless of provider, Voi must maintain its own task lifecycle. Long-running assignments should not depend on an active voice session remaining connected.

## **4. Wake-word detection**

We do not want to maintain a permanent connection to a cloud AI model merely to detect whether someone says "Voi."

| Technology                 | Processing                | Custom wake word   | Recommendation           |
| -------------------------- | ------------------------- | ------------------ | ------------------------ |
| Picovoice Porcupine        | Local                     | Yes                | Preferred                |
| Apple Speech framework     | On-device where supported | Phrase recognition | Alternative              |
| Whisper-based detection    | Local                     | Phrase matching    | Fallback                 |
| Continuous cloud streaming | Cloud                     | Yes                | Avoid for idle detection |

Porcupine supports macOS on both Intel and Apple Silicon, with custom wake-word models.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://picovoice.ai&sz=32)

Python Quick Start - Picovoice Docs+1

I would use **"Hey Voi"** as the initial activation phrase. A longer phrase may reduce accidental activations compared with the single word "Voi"; this needs testing.

\#chatgpt-mermaid-\_r_1b0\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_1b0\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_1b0\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_1b0\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_1b0\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1b0\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_1b0\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_1b0\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_1b0\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_1b0\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_1b0\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_1b0\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1b0\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1b0\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_1b0\_ p{margin:0;}#chatgpt-mermaid-\_r_1b0\_ defs [id$="-barbEnd"]{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1b0\_ g.stateGroup text{fill:rgb(83, 154, 248);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_1b0\_ g.stateGroup text{fill:rgb(13, 13, 13);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_1b0\_ g.stateGroup .state-title{font-weight:bolder;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1b0\_ g.stateGroup rect{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_1b0\_ g.stateGroup line{stroke:rgb(143, 143, 143);stroke-width:1;}#chatgpt-mermaid-\_r_1b0\_ .transition{stroke:rgb(143, 143, 143);stroke-width:1;fill:none;}#chatgpt-mermaid-\_r_1b0\_ .stateGroup .composit{fill:transparent;border-bottom:1px;}#chatgpt-mermaid-\_r_1b0\_ .stateGroup .alt-composit{fill:#e0e0e0;border-bottom:1px;}#chatgpt-mermaid-\_r_1b0\_ .state-note{stroke:rgb(107, 198, 127);fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_1b0\_ .state-note text{fill:rgb(13, 13, 13);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_1b0\_ .stateLabel .box{stroke:none;stroke-width:0;fill:rgb(222, 234, 251);opacity:0.5;}#chatgpt-mermaid-\_r_1b0\_ .edgeLabel .label rect{fill:rgb(222, 234, 251);opacity:0.5;}#chatgpt-mermaid-\_r_1b0\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_1b0\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_1b0\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_1b0\_ .edgeLabel .label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1b0\_ .label div .edgeLabel{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1b0\_ .stateLabel text{fill:rgb(13, 13, 13);font-size:10px;font-weight:bold;}#chatgpt-mermaid-\_r_1b0\_ .node circle.state-start{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1b0\_ .node .fork-join{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1b0\_ .node circle.state-end{fill:rgb(83, 154, 248);stroke:transparent;stroke-width:1.5;}#chatgpt-mermaid-\_r_1b0\_ .end-state-inner{fill:transparent;stroke-width:1.5;}#chatgpt-mermaid-\_r_1b0\_ .node rect{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_1b0\_ .node polygon{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_1b0\_ [id$="-barbEnd"]{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1b0\_ .statediagram-cluster rect{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_1b0\_ .cluster-label,#chatgpt-mermaid-\_r_1b0\_ .nodeLabel{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1b0\_ .statediagram-cluster rect.outer{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_1b0\_ .statediagram-state .divider{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_1b0\_ .statediagram-state .title-state{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_1b0\_ .statediagram-cluster.statediagram-cluster .inner{fill:transparent;}#chatgpt-mermaid-\_r_1b0\_ .statediagram-cluster.statediagram-cluster-alt .inner{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_1b0\_ .statediagram-cluster .inner{rx:0;ry:0;}#chatgpt-mermaid-\_r_1b0\_ .statediagram-state rect.basic{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_1b0\_ .statediagram-state rect.divider{stroke-dasharray:10,10;fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_1b0\_ .note-edge{stroke-dasharray:5;}#chatgpt-mermaid-\_r_1b0\_ .statediagram-note rect{fill:rgb(243, 243, 243);stroke:rgb(107, 198, 127);stroke-width:1px;rx:0;ry:0;}#chatgpt-mermaid-\_r_1b0\_ .statediagram-note rect{fill:rgb(243, 243, 243);stroke:rgb(107, 198, 127);stroke-width:1px;rx:0;ry:0;}#chatgpt-mermaid-\_r_1b0\_ .statediagram-note text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1b0\_ .statediagram-note .nodeLabel{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1b0\_ .statediagram .edgeLabel{color:red;}#chatgpt-mermaid-\_r_1b0\_ [id$="-dependencyStart"],#chatgpt-mermaid-\_r_1b0\_ [id$="-dependencyEnd"]{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);stroke-width:1;}#chatgpt-mermaid-\_r_1b0\_ .statediagramTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1b0\_ [data-look="neo"].statediagram-cluster rect{fill:rgb(222, 234, 251);stroke:url(#chatgpt-mermaid-\_r_1b0\_-gradient);stroke-width:1;}#chatgpt-mermaid-\_r_1b0\_ [data-look="neo"].statediagram-cluster rect.outer{rx:5px;ry:5px;filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1b0\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_1b0\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_1b0\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_1b0\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_1b0\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1b0\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_1b0\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_1b0\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_1b0\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1b0\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_1b0\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_1b0\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1b0\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_1b0\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_1b0\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1b0\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_1b0\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1b0\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}IdleActiveListeningRespondingMutedWake word detectedUser interruptsSession timeoutMicrophone disabledMicrophone disabledManual reactivation

Background assignments continue regardless of whether the conversational session returns to its idle state.

## **5. Programming language selection**

Since Voi is exclusively targeting macOS, Swift deserves serious consideration. However, much of Voi's complexity concerns AI integration and concurrent task execution rather than native graphical interfaces.

| Criterion              | Python                | Swift     | TypeScript | Rust      |
| ---------------------- | --------------------- | --------- | ---------- | --------- |
| AI ecosystem           | Excellent             | Moderate  | Excellent  | Moderate  |
| macOS integration      | Good through bindings | Excellent | Moderate   | Moderate  |
| Development speed      | Excellent             | Good      | Excellent  | Moderate  |
| Asynchronous execution | Excellent             | Excellent | Excellent  | Excellent |
| Audio ecosystem        | Strong                | Excellent | Good       | Strong    |
| Native packaging       | Moderate              | Excellent | Moderate   | Good      |
| Hackathon suitability  | Excellent             | Good      | Excellent  | Moderate  |

**Recommendation: Python as the primary implementation language, with an optional Swift helper for specialised macOS functionality.**

PyObjC provides Python access to many native macOS frameworks, including AppKit and ScreenCaptureKit. This allows us to retain a predominantly Python codebase without sacrificing essential operating system integrations.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://pyobjc.readthedocs.io&sz=32)

the Python to Objective-C bridge+2

We should only introduce Swift if Python's native bindings become a practical limitation.

## **6. Claude Code integration**

This is one of the most consequential feasibility findings.

We do not need to simulate typing into Claude Code's terminal interface. Anthropic provides a programmatic CLI and Agent SDK supporting streaming output, session management, permissions and agent control.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://code.claude.com&sz=32)

Claude Code Docs+1

A basic programmatic invocation looks like this:

```
claude -p "Investigate the authentication module" \
  --output-format stream-json \
  --verbose
```

Voi can use this interface to launch a dedicated coding assignment and consume its execution events.

| Capability              | Proposed implementation                       |
| ----------------------- | --------------------------------------------- |
| Start coding assignment | Agent SDK or CLI                              |
| Monitor progress        | Structured streaming events                   |
| Retrieve results        | Agent result messages                         |
| Continue assignment     | Existing agent session                        |
| Modify instructions     | SDK messaging or controlled restart           |
| Cancel assignment       | SDK interruption or process termination       |
| Isolate code changes    | Dedicated Git worktree                        |
| Enforce permissions     | SDK permission controls and execution sandbox |

I recommend the **Claude Agent SDK**, with the CLI as a fallback.

### **Parallel coding without interfering with the user**

Git worktrees are particularly valuable for Voi.

\#chatgpt-mermaid-\_r_1bk\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_1bk\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_1bk\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_1bk\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_1bk\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1bk\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_1bk\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_1bk\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_1bk\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_1bk\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_1bk\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_1bk\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1bk\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1bk\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_1bk\_ p{margin:0;}#chatgpt-mermaid-\_r_1bk\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1bk\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1bk\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1bk\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_1bk\_ .label text,#chatgpt-mermaid-\_r_1bk\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1bk\_ .node rect,#chatgpt-mermaid-\_r_1bk\_ .node circle,#chatgpt-mermaid-\_r_1bk\_ .node ellipse,#chatgpt-mermaid-\_r_1bk\_ .node polygon,#chatgpt-mermaid-\_r_1bk\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_1bk\_ .rough-node .label text,#chatgpt-mermaid-\_r_1bk\_ .node .label text,#chatgpt-mermaid-\_r_1bk\_ .image-shape .label,#chatgpt-mermaid-\_r_1bk\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_1bk\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_1bk\_ .rough-node .label,#chatgpt-mermaid-\_r_1bk\_ .node .label,#chatgpt-mermaid-\_r_1bk\_ .image-shape .label,#chatgpt-mermaid-\_r_1bk\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_1bk\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_1bk\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1bk\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1bk\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_1bk\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_1bk\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_1bk\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_1bk\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_1bk\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_1bk\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_1bk\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1bk\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1bk\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_1bk\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1bk\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_1bk\_ .icon-shape,#chatgpt-mermaid-\_r_1bk\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_1bk\_ .icon-shape p,#chatgpt-mermaid-\_r_1bk\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_1bk\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_1bk\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_1bk\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_1bk\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_1bk\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_1bk\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_1bk\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_1bk\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_1bk\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1bk\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_1bk\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_1bk\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_1bk\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1bk\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_1bk\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_1bk\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1bk\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_1bk\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_1bk\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1bk\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_1bk\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1bk\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_1bk\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_1bk\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_1bk\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_1bk\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_1bk\_ .node rect,#chatgpt-mermaid-\_r_1bk\_ .node circle,#chatgpt-mermaid-\_r_1bk\_ .node ellipse,#chatgpt-mermaid-\_r_1bk\_ .node polygon,#chatgpt-mermaid-\_r_1bk\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_1bk\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_1bk\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_1bk\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_1bk\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1bk\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Git repositoryUser working directoryAgent A worktreeAgent B worktreeHuman develops frontendClaude develops backendAgent investigates bugChanges available for review

This allows independent coding assignments to modify separate working directories while the user continues working in the original repository.

Git worktrees isolate working files, not security permissions. They also do not automatically resolve conflicting changes when work is integrated. Voi must handle both concerns separately.

## **7. Concurrency architecture**

We do not need distributed infrastructure, Kubernetes, Redis or Celery for the initial release.

Voi runs on one computer for one user.

Python's `asyncio`, supplemented by independent subprocesses for external agents, should be sufficient.

\#chatgpt-mermaid-\_r_1bt\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_1bt\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_1bt\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_1bt\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_1bt\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1bt\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_1bt\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_1bt\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_1bt\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_1bt\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_1bt\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_1bt\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1bt\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1bt\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_1bt\_ p{margin:0;}#chatgpt-mermaid-\_r_1bt\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1bt\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1bt\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1bt\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_1bt\_ .label text,#chatgpt-mermaid-\_r_1bt\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1bt\_ .node rect,#chatgpt-mermaid-\_r_1bt\_ .node circle,#chatgpt-mermaid-\_r_1bt\_ .node ellipse,#chatgpt-mermaid-\_r_1bt\_ .node polygon,#chatgpt-mermaid-\_r_1bt\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_1bt\_ .rough-node .label text,#chatgpt-mermaid-\_r_1bt\_ .node .label text,#chatgpt-mermaid-\_r_1bt\_ .image-shape .label,#chatgpt-mermaid-\_r_1bt\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_1bt\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_1bt\_ .rough-node .label,#chatgpt-mermaid-\_r_1bt\_ .node .label,#chatgpt-mermaid-\_r_1bt\_ .image-shape .label,#chatgpt-mermaid-\_r_1bt\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_1bt\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_1bt\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1bt\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1bt\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_1bt\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_1bt\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_1bt\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_1bt\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_1bt\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_1bt\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_1bt\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1bt\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1bt\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_1bt\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1bt\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_1bt\_ .icon-shape,#chatgpt-mermaid-\_r_1bt\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_1bt\_ .icon-shape p,#chatgpt-mermaid-\_r_1bt\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_1bt\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_1bt\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_1bt\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_1bt\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_1bt\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_1bt\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_1bt\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_1bt\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_1bt\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1bt\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_1bt\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_1bt\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_1bt\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1bt\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_1bt\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_1bt\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1bt\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_1bt\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_1bt\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1bt\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_1bt\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1bt\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_1bt\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_1bt\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_1bt\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_1bt\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_1bt\_ .node rect,#chatgpt-mermaid-\_r_1bt\_ .node circle,#chatgpt-mermaid-\_r_1bt\_ .node ellipse,#chatgpt-mermaid-\_r_1bt\_ .node polygon,#chatgpt-mermaid-\_r_1bt\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_1bt\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_1bt\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_1bt\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_1bt\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1bt\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Main Voi processAudio subsystemRealtime conversationTask orchestratorEvent dispatcherResearch workerClaude Code subprocessTerminal subprocessFilesystem workerTask stateNotification manager

| Technology                | Responsibility               |
| ------------------------- | ---------------------------- |
| `asyncio`                 | Concurrent task coordination |
| `asyncio.Queue`           | Task and event queues        |
| `asyncio` subprocess APIs | External process execution   |
| Separate process groups   | Process lifecycle management |
| `asyncio.Semaphore`       | Concurrency limits           |
| SQLite                    | Persistent task state        |

Blocking operations must be moved off the main event loop. Otherwise, a lengthy filesystem operation or model request could freeze the conversational experience.

## **8. macOS environmental awareness**

Voi should retrieve context through native operating system capabilities before resorting to visual interpretation.

| Capability                      | Technology                        |
| ------------------------------- | --------------------------------- |
| Active application              | AppKit `NSWorkspace`              |
| Active window                   | Accessibility API                 |
| Window title                    | Accessibility API                 |
| Screen capture                  | ScreenCaptureKit                  |
| Selected text                   | Accessibility API where supported |
| Image understanding             | Gemini multimodal capabilities    |
| Application launching           | `NSWorkspace`                     |
| Application-specific automation | AppleScript, where supported      |
| Background service              | `launchd`                         |
| Secure credential storage       | macOS Keychain                    |

Apple supports user-level launch agents for persistent background services.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://developer.apple.com&sz=32)

Apple Developer Documentation+1

### **Context acquisition hierarchy**

\#chatgpt-mermaid-\_r_1c8\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_1c8\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_1c8\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_1c8\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_1c8\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1c8\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_1c8\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_1c8\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_1c8\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_1c8\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_1c8\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_1c8\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1c8\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1c8\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_1c8\_ p{margin:0;}#chatgpt-mermaid-\_r_1c8\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1c8\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1c8\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1c8\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_1c8\_ .label text,#chatgpt-mermaid-\_r_1c8\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1c8\_ .node rect,#chatgpt-mermaid-\_r_1c8\_ .node circle,#chatgpt-mermaid-\_r_1c8\_ .node ellipse,#chatgpt-mermaid-\_r_1c8\_ .node polygon,#chatgpt-mermaid-\_r_1c8\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_1c8\_ .rough-node .label text,#chatgpt-mermaid-\_r_1c8\_ .node .label text,#chatgpt-mermaid-\_r_1c8\_ .image-shape .label,#chatgpt-mermaid-\_r_1c8\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_1c8\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_1c8\_ .rough-node .label,#chatgpt-mermaid-\_r_1c8\_ .node .label,#chatgpt-mermaid-\_r_1c8\_ .image-shape .label,#chatgpt-mermaid-\_r_1c8\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_1c8\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_1c8\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1c8\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1c8\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_1c8\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_1c8\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_1c8\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_1c8\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_1c8\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_1c8\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_1c8\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1c8\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1c8\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_1c8\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_1c8\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_1c8\_ .icon-shape,#chatgpt-mermaid-\_r_1c8\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_1c8\_ .icon-shape p,#chatgpt-mermaid-\_r_1c8\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_1c8\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_1c8\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_1c8\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_1c8\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_1c8\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_1c8\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_1c8\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_1c8\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_1c8\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1c8\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_1c8\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_1c8\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_1c8\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1c8\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_1c8\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_1c8\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1c8\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_1c8\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_1c8\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1c8\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_1c8\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_1c8\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_1c8\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_1c8\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_1c8\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_1c8\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_1c8\_ .node rect,#chatgpt-mermaid-\_r_1c8\_ .node circle,#chatgpt-mermaid-\_r_1c8\_ .node ellipse,#chatgpt-mermaid-\_r_1c8\_ .node polygon,#chatgpt-mermaid-\_r_1c8\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_1c8\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_1c8\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_1c8\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_1c8\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_1c8\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Understand this or thatApplication metadataSufficient context?Accessibility informationSufficient context?Authorised screenshotMultimodal interpretationExecute assignmentNoNoYesYes

This avoids unnecessarily sending screenshots to external models when simpler structured information is sufficient.

## **9. Security feasibility**

This is the domain where we must exercise particular engineering discipline.

| Requirement                 | Proposed mechanism                            |
| --------------------------- | --------------------------------------------- |
| Filesystem restrictions     | Canonical path validation and scoped tools    |
| Coding agent restrictions   | Agent permission callbacks and sandboxing     |
| Terminal restrictions       | Approved commands and restricted execution    |
| Code isolation              | Git worktrees                                 |
| Credential protection       | macOS Keychain                                |
| Emergency termination       | Process-group management and terminal control |
| Auditability                | Structured event logs                         |
| Microphone privacy          | Local wake-word processing                    |
| Prompt injection protection | Independent permission enforcement            |
| Financial limits            | Per-assignment execution budgets              |

Claude Code provides filesystem and network restrictions for its sandboxed Bash operations on macOS. However, not every tool necessarily executes inside that sandbox, so additional permission enforcement remains necessary.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://code.claude.com&sz=32)

Claude Code Docs

We must not mistake an instruction such as "only modify this directory" for an actual security boundary.

## **10. Provisional technology stack**

This is the stack I would take into our feasibility prototypes.

| Layer                        | Technology                               |
| ---------------------------- | ---------------------------------------- |
| Operating system             | macOS                                    |
| Primary language             | Python 3.12                              |
| Native macOS bridge          | PyObjC                                   |
| Optional native helper       | Swift                                    |
| Dependency management        | uv                                       |
| Conversational model         | Gemini 3.8 Live                          |
| Complex reasoning and coding | Claude                                   |
| Coding agent integration     | Claude Agent SDK                         |
| Wake-word engine             | Picovoice Porcupine                      |
| Audio input/output           | sounddevice / PortAudio                  |
| Concurrent execution         | asyncio                                  |
| Communication                | WebSockets for realtime model connection |
| Local persistence            | SQLite                                   |
| Data validation              | Pydantic                                 |
| Terminal interface           | Typer                                    |
| Structured logging           | structlog                                |
| Testing                      | pytest                                   |
| Property-based testing       | Hypothesis                               |
| Coding workspace isolation   | Git worktrees                            |
| Browser automation           | Playwright, when required                |
| External tool integrations   | MCP, where appropriate                   |
| Background service           | launchd                                  |
| Credentials                  | macOS Keychain                           |
| Spec-driven development      | Kiro                                     |
| Implementation assistance    | Claude Code                              |

### **Technologies we do not need**

| Technology            | Reason                                               |
| --------------------- | ---------------------------------------------------- |
| React                 | No conventional frontend                             |
| Electron              | No desktop window required                           |
| FastAPI               | No HTTP application server required initially        |
| PostgreSQL            | SQLite is sufficient                                 |
| Redis                 | In-process queues are sufficient                     |
| Docker                | Not necessary for the core application               |
| LangChain             | We can implement the required orchestration directly |
| Kubernetes            | No distributed deployment                            |
| Vector database       | No mandatory semantic memory requirement             |
| Custom model training | Existing models fulfil our initial needs             |

This substantially reduces our integration burden.

## **11. Technical feasibility experiments**

A disciplined engineer would not accept an architecture merely because its constituent technologies appear compatible.

We should conduct six small, independent feasibility experiments before committing to the full implementation.

| ID  | Experiment                    | Success criterion                                                    | Timebox         |
| --- | ----------------------------- | -------------------------------------------------------------------- | --------------- |
| F01 | Realtime voice                | Natural conversation with interruption                               | 30 min          |
| F02 | Wake word                     | Activate Voi reliably through speech                                 | 20 min          |
| F03 | Claude integration            | Invoke, monitor and cancel a coding agent                            | 30 min          |
| F04 | Concurrent execution          | Run three tasks while maintaining conversation                       | 30 min          |
| F05 | macOS context                 | Identify an active application and capture authorised screen content | 30 min          |
| F06 | Execution security            | Block unauthorised actions and terminate processes                   | 30 min          |
|     | **Total engineering timebox** |                                                                      | **2 hr 50 min** |

These are development timeboxes, not guarantees of completion. If a prototype exceeds its allocation, we evaluate a simpler fallback rather than jeopardising the entire submission.

## **12. Runtime economics**

Your 10,000 Claude credits are a substantial development resource, but we must distinguish development expenditure from runtime expenditure.

| Resource                   | Purpose                                         |
| -------------------------- | ----------------------------------------------- |
| Claude development credits | Building Voi                                    |
| Kiro credits               | Specifications, implementation and verification |
| Gemini API credits         | Operating Voi's voice intelligence              |
| Claude runtime access      | Executing delegated coding assignments          |
| Local computation          | Wake-word detection, storage and orchestration  |

We must confirm which runtime API entitlements you actually possess. A Claude subscription or development credit allowance does not automatically establish access to every programmatic integration.

## **13. Engineering decision record**

| Decision                                | Status            |
| --------------------------------------- | ----------------- |
| macOS exclusive                         | Confirmed         |
| Voice-native application                | Confirmed         |
| No graphical chat interface             | Confirmed         |
| Python-first architecture               | Recommended       |
| Hybrid voice and execution intelligence | Recommended       |
| Gemini Live                             | Pending prototype |
| Claude Agent SDK                        | Pending prototype |
| Local wake-word detection               | Recommended       |
| AsyncIO concurrency                     | Recommended       |
| SQLite persistence                      | Recommended       |
| Modular monolith                        | Recommended       |

A **modular monolith** means Voi will initially be one application containing clearly separated internal components rather than numerous independently deployed services.

That is the architecture I would favour for this hackathon.

## **Next phase — High-Level System Design**

We now have a provisional technology stack and a documented feasibility strategy.

Our next step is to establish the complete architecture of Voi, including:

- System boundaries and component responsibilities.
- Communication between components.
- Voice and execution pipelines.
- Task orchestration and event distribution.
- Memory and state ownership.
- Agent integration contracts.
- Security enforcement boundaries.
- Startup and shutdown behaviour.

**Outstanding limitations:** We have verified documented technology capabilities, but have not yet executed the feasibility experiments on your Mac. Audio echo cancellation, interruption handling, runtime API access, macOS permissions and external agent containment remain the principal technical risks.

### **Vocabulary of Note**

| Term              | Meaning                                                               | Example                                                              |
| ----------------- | --------------------------------------------------------------------- | -------------------------------------------------------------------- |
| Modular monolith  | A single application with independently organised internal components | "We chose a modular monolith to minimise infrastructure complexity." |
| Cascaded pipeline | A sequence of interconnected processing stages                        | "A cascaded speech pipeline introduces additional latency."          |
| Timebox           | A fixed period allocated to an activity                               | "We should timebox each feasibility experiment."                     |
| Containment       | Restricting a process to authorised resources                         | "Agent containment must be enforced independently of the model."     |
