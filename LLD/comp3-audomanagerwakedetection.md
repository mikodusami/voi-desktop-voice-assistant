# **Voi — Low-Level System Design (LLD)**

**Component 3 of 12: Audio Manager and Wake-Word Detection**

The audio subsystem is Voi's primary user interface. Its quality will largely determine whether Voi feels like J.A.R.V.I.S. or merely a collection of AI tools connected to a microphone.

The primary engineering objective is to create a natural, low-latency voice experience that remains operational regardless of background task execution.

## **1. Design objectives**

| Objective           | Engineering requirement                                       |
| ------------------- | ------------------------------------------------------------- |
| Availability        | Voi remains accessible while running in the background.       |
| Responsiveness      | Wake-word activation and speech processing minimise latency.  |
| Natural interaction | The user speaks without artificial pauses or command syntax.  |
| Interruptibility    | The user can interrupt Voi while it is speaking.              |
| Privacy             | Idle microphone audio is processed locally.                   |
| Resource efficiency | Standby operation consumes minimal computational resources.   |
| Independence        | Audio operation does not depend on background task execution. |
| Non-interference    | Voi avoids disrupting other applications using audio.         |

## **2. Internal architecture**

\#chatgpt-mermaid-\_r_2ke\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_2ke\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2ke\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2ke\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_2ke\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ke\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_2ke\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_2ke\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_2ke\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_2ke\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_2ke\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_2ke\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ke\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ke\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_2ke\_ p{margin:0;}#chatgpt-mermaid-\_r_2ke\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ke\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ke\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ke\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_2ke\_ .label text,#chatgpt-mermaid-\_r_2ke\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ke\_ .node rect,#chatgpt-mermaid-\_r_2ke\_ .node circle,#chatgpt-mermaid-\_r_2ke\_ .node ellipse,#chatgpt-mermaid-\_r_2ke\_ .node polygon,#chatgpt-mermaid-\_r_2ke\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_2ke\_ .rough-node .label text,#chatgpt-mermaid-\_r_2ke\_ .node .label text,#chatgpt-mermaid-\_r_2ke\_ .image-shape .label,#chatgpt-mermaid-\_r_2ke\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_2ke\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_2ke\_ .rough-node .label,#chatgpt-mermaid-\_r_2ke\_ .node .label,#chatgpt-mermaid-\_r_2ke\_ .image-shape .label,#chatgpt-mermaid-\_r_2ke\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_2ke\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_2ke\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ke\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ke\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_2ke\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_2ke\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_2ke\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2ke\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2ke\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_2ke\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_2ke\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ke\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ke\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_2ke\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ke\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_2ke\_ .icon-shape,#chatgpt-mermaid-\_r_2ke\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_2ke\_ .icon-shape p,#chatgpt-mermaid-\_r_2ke\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_2ke\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_2ke\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2ke\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_2ke\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_2ke\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_2ke\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_2ke\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_2ke\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_2ke\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ke\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_2ke\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_2ke\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_2ke\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ke\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_2ke\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_2ke\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ke\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_2ke\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_2ke\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ke\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_2ke\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ke\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_2ke\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_2ke\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_2ke\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_2ke\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_2ke\_ .node rect,#chatgpt-mermaid-\_r_2ke\_ .node circle,#chatgpt-mermaid-\_r_2ke\_ .node ellipse,#chatgpt-mermaid-\_r_2ke\_ .node polygon,#chatgpt-mermaid-\_r_2ke\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_2ke\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_2ke\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_2ke\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_2ke\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ke\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}MicrophoneAudio Input ManagerAudio BufferSession stateWake Word DetectorSession ControllerRealtime Voice SessionAudio Output BufferNotification ManagerSpeech Output CoordinatorAudio Output ManagerSpeakersEcho CancellationStandbyActivatedActivePlayback reference

| Component                 | Responsibility                                      |
| ------------------------- | --------------------------------------------------- |
| Audio Input Manager       | Capture microphone audio.                           |
| Audio Output Manager      | Play generated speech.                              |
| Audio Buffer              | Handle audio frames and temporary buffering.        |
| Wake Word Detector        | Detect "Hey Voi" locally.                           |
| Voice Activity Detector   | Identify speech and silence.                        |
| Session Controller        | Coordinate activation, inactivity and deactivation. |
| Speech Output Coordinator | Prevent overlapping spoken responses.               |
| Interruption Controller   | Stop playback when the user interrupts.             |
| Audio Device Manager      | Handle microphone and speaker selection.            |

Only one subsystem should own the microphone and audio playback streams. Individual agents must never independently access either.

## **3. Technology selection**

| Responsibility               | Technology                    |
| ---------------------------- | ----------------------------- |
| Initial audio input/output   | `sounddevice` / PortAudio     |
| Wake-word detection          | Picovoice Porcupine           |
| Audio processing             | NumPy                         |
| Audio resampling             | `soxr`                        |
| Voice activity detection     | Gemini Live VAD               |
| Local interruption detection | Local VAD, subject to testing |
| Acoustic echo cancellation   | Native macOS voice processing |
| Native audio fallback        | Swift + AVAudioEngine         |
| Asynchronous coordination    | Python `asyncio`              |
| Offline notifications        | macOS speech synthesis        |

Apple exposes native voice-processing capabilities through AVAudioEngine. If Python's audio integration proves insufficient for reliable echo cancellation, we can introduce a small Swift audio helper without redesigning Voi.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://developer.apple.com&sz=32)

Apple Developer Documentation+1

## **4. Audio specifications**

Gemini Live uses raw PCM audio, with 16 kHz being the recommended input format and 24 kHz being the output rate.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.cloud.google.com&sz=32)

Google Cloud Documentation+1

| Parameter             | Input         | Output        |
| --------------------- | ------------- | ------------- |
| Encoding              | PCM           | PCM           |
| Sample rate           | 16,000 Hz     | 24,000 Hz     |
| Bit depth             | 16-bit        | 16-bit        |
| Channels              | Mono          | Mono          |
| Byte order            | Little-endian | Little-endian |
| Target frame duration | 20 ms         | 20 ms         |
| Samples per frame     | 320           | 480           |
| Bytes per frame       | 640           | 960           |

The physical audio device may operate at another sample rate. The audio subsystem will perform the necessary conversion.

Porcupine also exposes its required sample rate and frame length at runtime. We must respect those values rather than assume that its frame size matches Gemini's.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com&sz=32)

GitHub+1

### **Audio processing pipeline**

\#chatgpt-mermaid-\_r_2ll\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_2ll\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2ll\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2ll\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_2ll\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ll\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_2ll\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_2ll\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_2ll\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_2ll\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_2ll\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_2ll\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ll\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ll\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_2ll\_ p{margin:0;}#chatgpt-mermaid-\_r_2ll\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ll\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ll\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ll\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_2ll\_ .label text,#chatgpt-mermaid-\_r_2ll\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ll\_ .node rect,#chatgpt-mermaid-\_r_2ll\_ .node circle,#chatgpt-mermaid-\_r_2ll\_ .node ellipse,#chatgpt-mermaid-\_r_2ll\_ .node polygon,#chatgpt-mermaid-\_r_2ll\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_2ll\_ .rough-node .label text,#chatgpt-mermaid-\_r_2ll\_ .node .label text,#chatgpt-mermaid-\_r_2ll\_ .image-shape .label,#chatgpt-mermaid-\_r_2ll\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_2ll\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_2ll\_ .rough-node .label,#chatgpt-mermaid-\_r_2ll\_ .node .label,#chatgpt-mermaid-\_r_2ll\_ .image-shape .label,#chatgpt-mermaid-\_r_2ll\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_2ll\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_2ll\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ll\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ll\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_2ll\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_2ll\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_2ll\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2ll\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2ll\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_2ll\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_2ll\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ll\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ll\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_2ll\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ll\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_2ll\_ .icon-shape,#chatgpt-mermaid-\_r_2ll\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_2ll\_ .icon-shape p,#chatgpt-mermaid-\_r_2ll\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_2ll\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_2ll\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2ll\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_2ll\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_2ll\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_2ll\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_2ll\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_2ll\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_2ll\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ll\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_2ll\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_2ll\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_2ll\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ll\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_2ll\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_2ll\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ll\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_2ll\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_2ll\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ll\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_2ll\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ll\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_2ll\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_2ll\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_2ll\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_2ll\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_2ll\_ .node rect,#chatgpt-mermaid-\_r_2ll\_ .node circle,#chatgpt-mermaid-\_r_2ll\_ .node ellipse,#chatgpt-mermaid-\_r_2ll\_ .node polygon,#chatgpt-mermaid-\_r_2ll\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_2ll\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_2ll\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_2ll\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_2ll\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ll\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}MicrophoneNative audio captureEcho cancellationResamplingPCM conversionFrame bufferWake Word EngineRealtime Voice Session

Echo cancellation must operate on the microphone signal before speech detection and cloud transmission, using the playback audio as a reference where supported.

## **5. Audio state machine**

We should distinguish the microphone's state from the conversational session and speaker states.

| Microphone state | Meaning                                          |
| ---------------- | ------------------------------------------------ |
| `STANDBY`        | Processing audio locally for wake-word detection |
| `ACTIVE`         | Capturing speech for an authorised conversation  |
| `MUTED`          | Microphone capture disabled                      |
| `UNAVAILABLE`    | Audio device unavailable or permission denied    |

| Playback state | Meaning                     |
| -------------- | --------------------------- |
| `IDLE`         | No speech playing           |
| `PLAYING`      | Voi is speaking             |
| `INTERRUPTED`  | Playback has been cancelled |
| `UNAVAILABLE`  | Output device unavailable   |

These states must remain independent.

Voi may simultaneously be listening and speaking. Treating listening and speaking as mutually exclusive would prevent natural conversational interruption.

\#chatgpt-mermaid-\_r_2ls\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_2ls\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2ls\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2ls\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_2ls\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ls\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_2ls\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_2ls\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_2ls\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_2ls\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_2ls\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_2ls\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ls\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ls\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_2ls\_ p{margin:0;}#chatgpt-mermaid-\_r_2ls\_ defs [id$="-barbEnd"]{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ls\_ g.stateGroup text{fill:rgb(83, 154, 248);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_2ls\_ g.stateGroup text{fill:rgb(13, 13, 13);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_2ls\_ g.stateGroup .state-title{font-weight:bolder;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ls\_ g.stateGroup rect{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_2ls\_ g.stateGroup line{stroke:rgb(143, 143, 143);stroke-width:1;}#chatgpt-mermaid-\_r_2ls\_ .transition{stroke:rgb(143, 143, 143);stroke-width:1;fill:none;}#chatgpt-mermaid-\_r_2ls\_ .stateGroup .composit{fill:transparent;border-bottom:1px;}#chatgpt-mermaid-\_r_2ls\_ .stateGroup .alt-composit{fill:#e0e0e0;border-bottom:1px;}#chatgpt-mermaid-\_r_2ls\_ .state-note{stroke:rgb(107, 198, 127);fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_2ls\_ .state-note text{fill:rgb(13, 13, 13);stroke:none;font-size:10px;}#chatgpt-mermaid-\_r_2ls\_ .stateLabel .box{stroke:none;stroke-width:0;fill:rgb(222, 234, 251);opacity:0.5;}#chatgpt-mermaid-\_r_2ls\_ .edgeLabel .label rect{fill:rgb(222, 234, 251);opacity:0.5;}#chatgpt-mermaid-\_r_2ls\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_2ls\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2ls\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2ls\_ .edgeLabel .label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ls\_ .label div .edgeLabel{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ls\_ .stateLabel text{fill:rgb(13, 13, 13);font-size:10px;font-weight:bold;}#chatgpt-mermaid-\_r_2ls\_ .node circle.state-start{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ls\_ .node .fork-join{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ls\_ .node circle.state-end{fill:rgb(83, 154, 248);stroke:transparent;stroke-width:1.5;}#chatgpt-mermaid-\_r_2ls\_ .end-state-inner{fill:transparent;stroke-width:1.5;}#chatgpt-mermaid-\_r_2ls\_ .node rect{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_2ls\_ .node polygon{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_2ls\_ [id$="-barbEnd"]{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2ls\_ .statediagram-cluster rect{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_2ls\_ .cluster-label,#chatgpt-mermaid-\_r_2ls\_ .nodeLabel{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ls\_ .statediagram-cluster rect.outer{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_2ls\_ .statediagram-state .divider{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_2ls\_ .statediagram-state .title-state{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_2ls\_ .statediagram-cluster.statediagram-cluster .inner{fill:transparent;}#chatgpt-mermaid-\_r_2ls\_ .statediagram-cluster.statediagram-cluster-alt .inner{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_2ls\_ .statediagram-cluster .inner{rx:0;ry:0;}#chatgpt-mermaid-\_r_2ls\_ .statediagram-state rect.basic{rx:5px;ry:5px;}#chatgpt-mermaid-\_r_2ls\_ .statediagram-state rect.divider{stroke-dasharray:10,10;fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_2ls\_ .note-edge{stroke-dasharray:5;}#chatgpt-mermaid-\_r_2ls\_ .statediagram-note rect{fill:rgb(243, 243, 243);stroke:rgb(107, 198, 127);stroke-width:1px;rx:0;ry:0;}#chatgpt-mermaid-\_r_2ls\_ .statediagram-note rect{fill:rgb(243, 243, 243);stroke:rgb(107, 198, 127);stroke-width:1px;rx:0;ry:0;}#chatgpt-mermaid-\_r_2ls\_ .statediagram-note text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ls\_ .statediagram-note .nodeLabel{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ls\_ .statediagram .edgeLabel{color:red;}#chatgpt-mermaid-\_r_2ls\_ [id$="-dependencyStart"],#chatgpt-mermaid-\_r_2ls\_ [id$="-dependencyEnd"]{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);stroke-width:1;}#chatgpt-mermaid-\_r_2ls\_ .statediagramTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2ls\_ [data-look="neo"].statediagram-cluster rect{fill:rgb(222, 234, 251);stroke:url(#chatgpt-mermaid-\_r_2ls\_-gradient);stroke-width:1;}#chatgpt-mermaid-\_r_2ls\_ [data-look="neo"].statediagram-cluster rect.outer{rx:5px;ry:5px;filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ls\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_2ls\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_2ls\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_2ls\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_2ls\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ls\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_2ls\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_2ls\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_2ls\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ls\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_2ls\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_2ls\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ls\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_2ls\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_2ls\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ls\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_2ls\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2ls\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}StandbyActiveMutedUnavailableWake word detectedSession endedMute requestedMute requestedManual unmuteDevice lostDevice lostDevice recovered

## **6. Wake-word architecture**

**Activation phrase:** Hey Voi.

The wake-word engine runs locally while Voi is in standby. No standby audio is transmitted to the conversational model.

### **Activation sequence**

Gemini LiveSession ControllerWake Word EngineMicrophoneUserGemini LiveSession ControllerWake Word EngineMicrophoneUser#chatgpt-mermaid-\_r_2m3\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_2m3\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2m3\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2m3\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_2m3\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2m3\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_2m3\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_2m3\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_2m3\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_2m3\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_2m3\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_2m3\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2m3\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2m3\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_2m3\_ p{margin:0;}#chatgpt-mermaid-\_r_2m3\_ .actor{stroke:rgb(83, 154, 248);fill:rgb(222, 234, 251);stroke-width:1;}#chatgpt-mermaid-\_r_2m3\_ rect.actor.outer-path[data-look="neo"]{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2m3\_ rect.note[data-look="neo"]{stroke:rgb(107, 198, 127);fill:rgb(243, 243, 243);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2m3\_ text.actor>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_2m3\_ .actor-line{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2m3\_ .innerArc{stroke-width:1.5;stroke-dasharray:none;}#chatgpt-mermaid-\_r_2m3\_ .messageLine0{stroke-width:1.5;stroke-dasharray:none;stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_2m3\_ .messageLine1{stroke-width:1.5;stroke-dasharray:2,2;stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_2m3\_ [id$="-arrowhead"] path{fill:rgb(97, 97, 97);stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_2m3\_ .sequenceNumber{fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2m3\_ [id$="-sequencenumber"]{fill:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_2m3\_ [id$="-crosshead"] path{fill:rgb(97, 97, 97);stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_2m3\_ .messageText{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_2m3\_ .labelBox{stroke:rgba(0, 0, 0, 0.1);fill:rgb(252, 252, 252);filter:none;}#chatgpt-mermaid-\_r_2m3\_ .labelText,#chatgpt-mermaid-\_r_2m3\_ .labelText>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_2m3\_ .loopText,#chatgpt-mermaid-\_r_2m3\_ .loopText>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_2m3\_ .sectionTitle,#chatgpt-mermaid-\_r_2m3\_ .sectionTitle>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_2m3\_ .loopLine{stroke-width:2px;stroke-dasharray:2,2;stroke:rgba(0, 0, 0, 0.1);fill:rgba(0, 0, 0, 0.1);}#chatgpt-mermaid-\_r_2m3\_ .note{stroke:rgb(107, 198, 127);fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_2m3\_ .noteText,#chatgpt-mermaid-\_r_2m3\_ .noteText>tspan{fill:rgb(13, 13, 13);stroke:none;font-weight:normal;}#chatgpt-mermaid-\_r_2m3\_ .activation0{fill:rgb(243, 243, 243);stroke:hsl(0, 0%, 85.2941176471%);}#chatgpt-mermaid-\_r_2m3\_ .activation1{fill:rgb(243, 243, 243);stroke:hsl(0, 0%, 85.2941176471%);}#chatgpt-mermaid-\_r_2m3\_ .activation2{fill:rgb(243, 243, 243);stroke:hsl(0, 0%, 85.2941176471%);}#chatgpt-mermaid-\_r_2m3\_ .actorPopupMenu{position:absolute;}#chatgpt-mermaid-\_r_2m3\_ .actorPopupMenuPanel{position:absolute;fill:rgb(222, 234, 251);box-shadow:0px 8px 16px 0px rgba(0,0,0,0.2);filter:drop-shadow(3px 5px 2px rgb(0 0 0 / 0.4));}#chatgpt-mermaid-\_r_2m3\_ .actor-man circle,#chatgpt-mermaid-\_r_2m3\_ line{fill:rgb(222, 234, 251);stroke-width:2px;}#chatgpt-mermaid-\_r_2m3\_ g rect.rect{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_2m3\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_2m3\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_2m3\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_2m3\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_2m3\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2m3\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_2m3\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_2m3\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_2m3\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2m3\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_2m3\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_2m3\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2m3\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_2m3\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_2m3\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2m3\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_2m3\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2m3\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Hey Voi, research this topicAudio framesWake word detectedActivate conversationEstablish realtime sessionBuffered command audioStream commandSpoken acknowledgement

### **Initial configuration**

| Parameter                       | Proposed default                |
| ------------------------------- | ------------------------------- |
| Wake phrase                     | Hey Voi                         |
| Detection sensitivity           | 0.5                             |
| Temporary audio buffer          | 2 seconds                       |
| Duplicate activation cooldown   | 1 second                        |
| Activation acknowledgement      | Subtle audio tone               |
| Conversation inactivity timeout | 30 seconds                      |
| Custom wake-word model          | Platform-compatible `.ppn` file |

Porcupine supports custom wake-word models generated through its developer console and requires an appropriate access key.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com&sz=32)

GitHub+1

The sensitivity setting must be calibrated against your voice, accent, microphone and working environment.

## **7. Immediate speech after activation**

One detail that distinguishes a polished assistant from a basic implementation is whether the user must pause after saying the wake word.

A poor implementation requires:

**User:** Hey Voi.

_Waits for activation._

**User:** Have Claude review the backend.

Our intended behaviour is:

**User:** Hey Voi, have Claude review the backend.

Voi must preserve the command even if the cloud connection has not finished establishing.

### **Temporary audio buffering**

\#chatgpt-mermaid-\_r_2mk\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_2mk\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2mk\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2mk\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_2mk\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2mk\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_2mk\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_2mk\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_2mk\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_2mk\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_2mk\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_2mk\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2mk\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2mk\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_2mk\_ p{margin:0;}#chatgpt-mermaid-\_r_2mk\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2mk\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2mk\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2mk\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_2mk\_ .label text,#chatgpt-mermaid-\_r_2mk\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2mk\_ .node rect,#chatgpt-mermaid-\_r_2mk\_ .node circle,#chatgpt-mermaid-\_r_2mk\_ .node ellipse,#chatgpt-mermaid-\_r_2mk\_ .node polygon,#chatgpt-mermaid-\_r_2mk\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_2mk\_ .rough-node .label text,#chatgpt-mermaid-\_r_2mk\_ .node .label text,#chatgpt-mermaid-\_r_2mk\_ .image-shape .label,#chatgpt-mermaid-\_r_2mk\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_2mk\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_2mk\_ .rough-node .label,#chatgpt-mermaid-\_r_2mk\_ .node .label,#chatgpt-mermaid-\_r_2mk\_ .image-shape .label,#chatgpt-mermaid-\_r_2mk\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_2mk\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_2mk\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2mk\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2mk\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_2mk\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_2mk\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_2mk\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2mk\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2mk\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_2mk\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_2mk\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2mk\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2mk\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_2mk\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2mk\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_2mk\_ .icon-shape,#chatgpt-mermaid-\_r_2mk\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_2mk\_ .icon-shape p,#chatgpt-mermaid-\_r_2mk\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_2mk\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_2mk\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2mk\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_2mk\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_2mk\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_2mk\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_2mk\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_2mk\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_2mk\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2mk\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_2mk\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_2mk\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_2mk\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2mk\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_2mk\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_2mk\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2mk\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_2mk\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_2mk\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2mk\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_2mk\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2mk\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_2mk\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_2mk\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_2mk\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_2mk\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_2mk\_ .node rect,#chatgpt-mermaid-\_r_2mk\_ .node circle,#chatgpt-mermaid-\_r_2mk\_ .node ellipse,#chatgpt-mermaid-\_r_2mk\_ .node polygon,#chatgpt-mermaid-\_r_2mk\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_2mk\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_2mk\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_2mk\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_2mk\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2mk\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Continuous audio framesTemporary ring bufferWake word detectedPreserve command audioRealtime session connectsTransmit buffered and liveaudio

A bounded rolling buffer retains recent audio in memory. After detection, a separate bounded connection buffer preserves incoming command audio while the session connects.

Only authorised post-activation speech should be transmitted, using the detection boundary to exclude earlier standby audio.

Neither buffer is written to disk by default.

If connection establishment takes too long or the buffer becomes full, Voi should report the problem rather than silently lose part of the instruction.

## **8. Conversational interruption — Barge-in**

This is a mandatory MVP feature.

**Barge-in** allows the user to interrupt Voi while it is speaking, just as they would interrupt another person.

Consider:

**Voi:** There are three primary reasons why I would recommend—

**User:** Actually, just tell me which one is best.

Voi immediately stops speaking and processes the new instruction.

Playback BufferVoice SessionAudio ManagerUserPlayback BufferVoice SessionAudio ManagerUser#chatgpt-mermaid-\_r_2mr\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_2mr\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2mr\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2mr\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_2mr\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2mr\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_2mr\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_2mr\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_2mr\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_2mr\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_2mr\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_2mr\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2mr\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2mr\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_2mr\_ p{margin:0;}#chatgpt-mermaid-\_r_2mr\_ .actor{stroke:rgb(83, 154, 248);fill:rgb(222, 234, 251);stroke-width:1;}#chatgpt-mermaid-\_r_2mr\_ rect.actor.outer-path[data-look="neo"]{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2mr\_ rect.note[data-look="neo"]{stroke:rgb(107, 198, 127);fill:rgb(243, 243, 243);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2mr\_ text.actor>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_2mr\_ .actor-line{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2mr\_ .innerArc{stroke-width:1.5;stroke-dasharray:none;}#chatgpt-mermaid-\_r_2mr\_ .messageLine0{stroke-width:1.5;stroke-dasharray:none;stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_2mr\_ .messageLine1{stroke-width:1.5;stroke-dasharray:2,2;stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_2mr\_ [id$="-arrowhead"] path{fill:rgb(97, 97, 97);stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_2mr\_ .sequenceNumber{fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2mr\_ [id$="-sequencenumber"]{fill:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_2mr\_ [id$="-crosshead"] path{fill:rgb(97, 97, 97);stroke:rgb(97, 97, 97);}#chatgpt-mermaid-\_r_2mr\_ .messageText{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_2mr\_ .labelBox{stroke:rgba(0, 0, 0, 0.1);fill:rgb(252, 252, 252);filter:none;}#chatgpt-mermaid-\_r_2mr\_ .labelText,#chatgpt-mermaid-\_r_2mr\_ .labelText>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_2mr\_ .loopText,#chatgpt-mermaid-\_r_2mr\_ .loopText>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_2mr\_ .sectionTitle,#chatgpt-mermaid-\_r_2mr\_ .sectionTitle>tspan{fill:rgb(13, 13, 13);stroke:none;}#chatgpt-mermaid-\_r_2mr\_ .loopLine{stroke-width:2px;stroke-dasharray:2,2;stroke:rgba(0, 0, 0, 0.1);fill:rgba(0, 0, 0, 0.1);}#chatgpt-mermaid-\_r_2mr\_ .note{stroke:rgb(107, 198, 127);fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_2mr\_ .noteText,#chatgpt-mermaid-\_r_2mr\_ .noteText>tspan{fill:rgb(13, 13, 13);stroke:none;font-weight:normal;}#chatgpt-mermaid-\_r_2mr\_ .activation0{fill:rgb(243, 243, 243);stroke:hsl(0, 0%, 85.2941176471%);}#chatgpt-mermaid-\_r_2mr\_ .activation1{fill:rgb(243, 243, 243);stroke:hsl(0, 0%, 85.2941176471%);}#chatgpt-mermaid-\_r_2mr\_ .activation2{fill:rgb(243, 243, 243);stroke:hsl(0, 0%, 85.2941176471%);}#chatgpt-mermaid-\_r_2mr\_ .actorPopupMenu{position:absolute;}#chatgpt-mermaid-\_r_2mr\_ .actorPopupMenuPanel{position:absolute;fill:rgb(222, 234, 251);box-shadow:0px 8px 16px 0px rgba(0,0,0,0.2);filter:drop-shadow(3px 5px 2px rgb(0 0 0 / 0.4));}#chatgpt-mermaid-\_r_2mr\_ .actor-man circle,#chatgpt-mermaid-\_r_2mr\_ line{fill:rgb(222, 234, 251);stroke-width:2px;}#chatgpt-mermaid-\_r_2mr\_ g rect.rect{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_2mr\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_2mr\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_2mr\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_2mr\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_2mr\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2mr\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_2mr\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_2mr\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_2mr\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2mr\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_2mr\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_2mr\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2mr\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_2mr\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_2mr\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2mr\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_2mr\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2mr\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Generated speechPlay speechInterruptsStop and clear playbackForward user speechInterruption confirmationNew responsePlay new response

### **Interruption requirements**

| Requirement           | Behaviour                               |
| --------------------- | --------------------------------------- |
| Playback interruption | Stop queued audio promptly              |
| Buffer invalidation   | Discard obsolete response audio         |
| Input continuity      | Continue capturing the user's speech    |
| Model interruption    | Notify or synchronise with the provider |
| Background execution  | Continue unaffected                     |
| New response          | Respond to the latest instruction       |

Each generated response should carry a playback generation identifier. Late-arriving audio from an interrupted response must not enter the current playback queue.

**Interrupting speech is not equivalent to cancelling an assignment.** That distinction must be enforced throughout the application.

## **9. Acoustic echo cancellation**

This is potentially the most difficult part of the entire audio subsystem.

When Voi speaks through the Mac's speakers, the microphone can capture Voi's own voice. Without appropriate echo cancellation, Voi may interpret its own speech as the user interrupting.

This creates feedback loops, false activations and unstable conversations.

\#chatgpt-mermaid-\_r_2n2\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_2n2\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2n2\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2n2\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_2n2\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2n2\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_2n2\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_2n2\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_2n2\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_2n2\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_2n2\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_2n2\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2n2\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2n2\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_2n2\_ p{margin:0;}#chatgpt-mermaid-\_r_2n2\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2n2\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2n2\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2n2\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_2n2\_ .label text,#chatgpt-mermaid-\_r_2n2\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2n2\_ .node rect,#chatgpt-mermaid-\_r_2n2\_ .node circle,#chatgpt-mermaid-\_r_2n2\_ .node ellipse,#chatgpt-mermaid-\_r_2n2\_ .node polygon,#chatgpt-mermaid-\_r_2n2\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_2n2\_ .rough-node .label text,#chatgpt-mermaid-\_r_2n2\_ .node .label text,#chatgpt-mermaid-\_r_2n2\_ .image-shape .label,#chatgpt-mermaid-\_r_2n2\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_2n2\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_2n2\_ .rough-node .label,#chatgpt-mermaid-\_r_2n2\_ .node .label,#chatgpt-mermaid-\_r_2n2\_ .image-shape .label,#chatgpt-mermaid-\_r_2n2\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_2n2\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_2n2\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2n2\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2n2\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_2n2\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_2n2\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_2n2\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2n2\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2n2\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_2n2\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_2n2\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2n2\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2n2\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_2n2\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2n2\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_2n2\_ .icon-shape,#chatgpt-mermaid-\_r_2n2\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_2n2\_ .icon-shape p,#chatgpt-mermaid-\_r_2n2\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_2n2\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_2n2\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2n2\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_2n2\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_2n2\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_2n2\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_2n2\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_2n2\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_2n2\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2n2\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_2n2\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_2n2\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_2n2\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2n2\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_2n2\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_2n2\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2n2\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_2n2\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_2n2\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2n2\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_2n2\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2n2\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_2n2\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_2n2\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_2n2\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_2n2\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_2n2\_ .node rect,#chatgpt-mermaid-\_r_2n2\_ .node circle,#chatgpt-mermaid-\_r_2n2\_ .node ellipse,#chatgpt-mermaid-\_r_2n2\_ .node polygon,#chatgpt-mermaid-\_r_2n2\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_2n2\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_2n2\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_2n2\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_2n2\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2n2\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Voi generated speechSpeakersAcoustic echoUser speakingMicrophoneEcho cancellationCleaned microphone signalSpeech detectionRealtime modelReference signal

### **Alternative Angles**

| Approach                              | Advantages                        | Disadvantages                 | Best Suited When            |
| ------------------------------------- | --------------------------------- | ----------------------------- | --------------------------- |
| Headphones + Python audio             | Fastest reliable prototype        | Requires headphones           | Initial feasibility testing |
| Native AVAudioEngine voice processing | Natural speaker-based interaction | Native integration complexity | **Final MVP — recommended** |
| Software echo cancellation            | Greater implementation control    | Difficult acoustic tuning     | Advanced audio architecture |
| Half-duplex audio                     | Very simple                       | Prevents natural interruption | Emergency fallback          |

My recommendation is to prototype with headphones first, then validate native macOS voice processing.

We should not spend an entire development day attempting to implement acoustic echo cancellation from scratch.

## **10. Conversation session management**

Once activated, Voi remains available for follow-up instructions without requiring the wake word repeatedly.

| Event                  | Behaviour                         |
| ---------------------- | --------------------------------- |
| Wake word detected     | Establish conversational session  |
| User speaks            | Reset inactivity timer            |
| Voi responds           | Maintain session                  |
| User interrupts        | Process revised instruction       |
| Background task starts | Maintain normal conversation      |
| Inactivity timeout     | Return to standby                 |
| "That's all"           | End conversational session        |
| "Stop listening"       | Return to standby                 |
| "Mute your microphone" | Disable microphone input entirely |

The inactivity timer should not expire while the user is speaking, Voi is responding or a conversational response is pending.

Background assignments must not keep the voice session alive indefinitely.

## **11. Audio buffering and backpressure**

Audio is time-sensitive. Processing old audio indefinitely is worse than detecting and reporting a buffering failure.

| Buffer                    | Proposed limit |
| ------------------------- | -------------- |
| Wake-word rolling buffer  | 2 seconds      |
| Session connection buffer | 5 seconds      |
| Live microphone queue     | 1 second       |
| Speech playback queue     | 2 seconds      |

These are initial tuning values.

**Backpressure** occurs when audio is produced faster than the receiving component can process it.

The audio subsystem must:

- Use bounded buffers.
- Avoid blocking the audio callback.
- Detect input overflow and playback underflow.
- Prevent interrupted speech from remaining queued.
- Record dropped frames and audio errors.
- Report significant audio loss rather than silently misinterpret commands.

Audio callbacks execute under timing constraints. Network requests, database operations and AI inference must occur elsewhere.

## **12. Audio Manager interface**

The remaining application should interact with audio hardware through a provider-independent interface.

```
from typing import Protocol, AsyncIteratorclass AudioBackend(Protocol):    async def start(self) -> None:        ...    async def stop(self) -> None:        ...    def microphone_frames(self) -> AsyncIterator[bytes]:        ...    async def play(self, audio: bytes) -> None:        ...    async def interrupt_playback(self) -> None:        ...    async def mute(self) -> None:        ...    async def unmute(self) -> None:        ...
```

Two implementations may eventually exist:

\#chatgpt-mermaid-\_r_2nf\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(13, 13, 13);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_2nf\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2nf\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2nf\_ .error-icon{fill:rgb(243, 243, 243);}#chatgpt-mermaid-\_r_2nf\_ .error-text{fill:rgb(13, 13, 13);stroke:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2nf\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_2nf\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_2nf\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_2nf\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_2nf\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_2nf\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_2nf\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2nf\_ .marker.cross{stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2nf\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_2nf\_ p{margin:0;}#chatgpt-mermaid-\_r_2nf\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2nf\_ .cluster-label text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2nf\_ .cluster-label span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2nf\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_2nf\_ .label text,#chatgpt-mermaid-\_r_2nf\_ span{fill:rgb(13, 13, 13);color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2nf\_ .node rect,#chatgpt-mermaid-\_r_2nf\_ .node circle,#chatgpt-mermaid-\_r_2nf\_ .node ellipse,#chatgpt-mermaid-\_r_2nf\_ .node polygon,#chatgpt-mermaid-\_r_2nf\_ .node path{fill:rgb(222, 234, 251);stroke:rgb(83, 154, 248);stroke-width:1px;}#chatgpt-mermaid-\_r_2nf\_ .rough-node .label text,#chatgpt-mermaid-\_r_2nf\_ .node .label text,#chatgpt-mermaid-\_r_2nf\_ .image-shape .label,#chatgpt-mermaid-\_r_2nf\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_2nf\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_2nf\_ .rough-node .label,#chatgpt-mermaid-\_r_2nf\_ .node .label,#chatgpt-mermaid-\_r_2nf\_ .image-shape .label,#chatgpt-mermaid-\_r_2nf\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_2nf\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_2nf\_ .root .anchor path{fill:rgb(143, 143, 143)!important;stroke-width:0;stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2nf\_ .arrowheadPath{fill:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2nf\_ .edgePath .path{stroke:rgb(143, 143, 143);stroke-width:1px;}#chatgpt-mermaid-\_r_2nf\_ .flowchart-link{stroke:rgb(143, 143, 143);fill:none;}#chatgpt-mermaid-\_r_2nf\_ .edgeLabel{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_2nf\_ .edgeLabel p{background-color:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2nf\_ .edgeLabel rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2nf\_ .labelBkg{background-color:rgba(252, 252, 252, 0.5);}#chatgpt-mermaid-\_r_2nf\_ .cluster rect{fill:rgb(243, 243, 243);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_2nf\_ .cluster text{fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2nf\_ .cluster span{color:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2nf\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(243, 243, 243);border:1px solid rgba(0, 0, 0, 0.1);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_2nf\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(13, 13, 13);}#chatgpt-mermaid-\_r_2nf\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_2nf\_ .icon-shape,#chatgpt-mermaid-\_r_2nf\_ .image-shape{background-color:rgb(252, 252, 252);text-align:center;}#chatgpt-mermaid-\_r_2nf\_ .icon-shape p,#chatgpt-mermaid-\_r_2nf\_ .image-shape p{background-color:rgb(252, 252, 252);padding:2px;}#chatgpt-mermaid-\_r_2nf\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_2nf\_ .image-shape .label rect{opacity:0.5;background-color:rgb(252, 252, 252);fill:rgb(252, 252, 252);}#chatgpt-mermaid-\_r_2nf\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_2nf\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_2nf\_ .node .neo-node{stroke:rgb(83, 154, 248);}#chatgpt-mermaid-\_r_2nf\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_2nf\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_2nf\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_2nf\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2nf\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_2nf\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_2nf\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_2nf\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2nf\_ [data-look="neo"].node .neo-line path{stroke:rgb(83, 154, 248);filter:none;}#chatgpt-mermaid-\_r_2nf\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_2nf\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2nf\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_2nf\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_2nf\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2nf\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_2nf\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2nf\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_2nf\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(0, 79, 153);}#chatgpt-mermaid-\_r_2nf\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_2nf\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_2nf\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-width:1px;}#chatgpt-mermaid-\_r_2nf\_ .node rect,#chatgpt-mermaid-\_r_2nf\_ .node circle,#chatgpt-mermaid-\_r_2nf\_ .node ellipse,#chatgpt-mermaid-\_r_2nf\_ .node polygon,#chatgpt-mermaid-\_r_2nf\_ .node path{fill:rgb(229, 243, 255);stroke:rgba(0, 0, 0, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_2nf\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_2nf\_ .mermaid-decision .label-container{fill:rgb(245, 250, 255);stroke:rgb(206, 219, 229);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_2nf\_ .edgePaths .flowchart-link{stroke:rgb(143, 143, 143);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_2nf\_ .marker{fill:rgb(143, 143, 143);stroke:rgb(143, 143, 143);}#chatgpt-mermaid-\_r_2nf\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}AudioBackend ProtocolPythonAudioBackendNativeMacOSAudioBackendsounddeviceSwift and AVAudioEngine

The rest of Voi should not need to know which implementation is currently being used.

## **13. Audio device management**

| Scenario                             | Expected behaviour                             |
| ------------------------------------ | ---------------------------------------------- |
| Mac starts with headphones connected | Use configured or default audio devices        |
| AirPods disconnect                   | Reinitialise audio against an available device |
| Microphone permission denied         | Report the problem without transmitting audio  |
| Output device changes                | Reconfigure playback                           |
| Audio device unavailable             | Continue background assignments                |
| Mac sleeps                           | Suspend audio safely                           |
| Mac wakes                            | Reinitialise permitted audio services          |

Changing audio devices must not restart unrelated background assignments.

## **14. Audio events**

The audio subsystem publishes structured events rather than directly modifying task state.

| Event                        | Purpose                               |
| ---------------------------- | ------------------------------------- |
| `audio.started`              | Audio subsystem initialised           |
| `audio.device_changed`       | Input or output configuration changed |
| `audio.wake_word_detected`   | Activation requested                  |
| `audio.speech_started`       | User speech detected                  |
| `audio.speech_ended`         | User speech concluded                 |
| `audio.playback_started`     | Voi began speaking                    |
| `audio.playback_interrupted` | Current response stopped              |
| `audio.playback_completed`   | Response finished                     |
| `audio.muted`                | Microphone disabled                   |
| `audio.unmuted`              | Microphone restored                   |
| `audio.error`                | Audio processing failure              |

Raw audio frames should travel through dedicated audio streams, not through the general application Event Bus.

## **15. Voice personality**

Although personality primarily belongs to the conversational subsystem, audio delivery contributes substantially to the experience.

| Characteristic         | Desired behaviour                           |
| ---------------------- | ------------------------------------------- |
| Tone                   | Composed and confident                      |
| Speaking pace          | Natural, moderately brisk                   |
| Emotional expression   | Restrained                                  |
| Acknowledgements       | Brief                                       |
| Technical explanations | Precise                                     |
| Notifications          | Informative without unnecessary elaboration |
| Interruptions          | Immediately receptive                       |
| Activation sound       | Subtle and distinctive                      |

Voi should have a consistent identity without attempting to imitate a specific actor's voice.

Example responses:

| Situation                    | Response                                          |
| ---------------------------- | ------------------------------------------------- |
| Assignment accepted          | "Understood."                                     |
| Assignment started           | "That's underway."                                |
| Multiple assignments started | "All three are running."                          |
| Permission required          | "That requires your approval."                    |
| Assignment completed         | "The report is ready."                            |
| Assignment failed            | "The build failed. I've retained the error logs." |

The objective is to sound like a capable colleague rather than a verbose chatbot.

## **16. Repository structure**

```
src/voi/audio/
├── __init__.py
├── manager.py
├── backend.py
├── devices.py
├── capture.py
├── playback.py
├── buffers.py
├── resampling.py
├── wake_word.py
├── vad.py
├── interruption.py
├── session.py
└── models.py

src/voi/platform/macos/
└── audio.py

native/
└── macos-audio/
    └── AudioBridge.swift

tests/
├── unit/
│   ├── test_audio_buffers.py
│   ├── test_audio_states.py
│   └── test_interruption.py
└── integration/
    ├── test_audio_backend.py
    └── test_wake_word.py
```

The native Swift component is conditional. We should create it only if the Python implementation cannot fulfil the audio requirements.

## **17. Testing and acceptance criteria**

| Test                      | Proposed target                                               |
| ------------------------- | ------------------------------------------------------------- |
| Wake-word recognition     | At least 19 successful detections out of 20 quiet-room trials |
| False activation          | Zero during a 30-minute representative background-audio test  |
| Activation latency        | Under 500 ms after wake-word completion                       |
| Immediate command capture | No missing initial words                                      |
| Interruption latency      | Playback stops within 200 ms of detected user speech          |
| Concurrent assignments    | Three active tasks without material audio degradation         |
| Session timeout           | Returns to local standby correctly                            |
| Microphone mute           | No further microphone capture                                 |
| Speaker echo              | No repeated self-triggering under tested conditions           |
| Device recovery           | Audio subsystem recovers without terminating tasks            |
| Buffer overflow           | Bounded memory consumption and recorded errors                |
| Network interruption      | Background assignments remain unaffected                      |

These are engineering targets, not measured results. The wake-word and false-activation trials provide preliminary validation rather than statistically robust accuracy estimates.

## **18. Implementation priority**

| Priority | Capability                                       |
| -------- | ------------------------------------------------ |
| P0       | Microphone streaming                             |
| P0       | Audio playback                                   |
| P0       | Wake-word detection                              |
| P0       | Immediate post-activation command capture        |
| P0       | Conversational sessions                          |
| P0       | Barge-in                                         |
| P0       | Microphone muting                                |
| P0       | Bounded audio buffers                            |
| P0       | Echo cancellation or validated headset operation |
| P1       | Automatic audio device recovery                  |
| P1       | Native speaker-based echo cancellation           |
| P1       | Distinctive activation sound                     |
| P2       | Speaker identification                           |
| P2       | Adaptive listening                               |
| P2       | Emotional voice adaptation                       |

## **Low-Level Design Progress**

| Component                                        | Status   |
| ------------------------------------------------ | -------- |
| 1. Core Domain Models, Commands and Events       | Defined  |
| 2. Task Orchestrator and Scheduler               | Defined  |
| 3. Audio Manager and Wake-Word Detection         | Defined  |
| **4. Realtime Voice Session**                    | **Next** |
| 5. Conversation Controller                       | Pending  |
| 6. Execution Gateway and Tool Registry           | Pending  |
| 7. Agent Manager and Claude Code Adapter         | Pending  |
| 8. macOS Context Manager                         | Pending  |
| 9. State Store and Memory                        | Pending  |
| 10. Permission Engine                            | Pending  |
| 11. Notification Manager                         | Pending  |
| 12. Process Supervisor and Application Lifecycle | Pending  |

**Decisions introduced:** independent microphone and playback states, local wake-word detection, bounded audio buffers, full-duplex conversation, provider-independent audio interfaces and a headset-first feasibility strategy.

**Outstanding risks:** Custom wake-word availability, microphone permissions, echo cancellation, Bluetooth audio behaviour and actual conversational latency remain untested on your Mac.

## **Vocabulary of Note**

| Term          | Meaning                                          | Example                                                        |
| ------------- | ------------------------------------------------ | -------------------------------------------------------------- |
| Full-duplex   | Simultaneous communication in both directions    | "Voi requires full-duplex audio for natural conversation."     |
| Barge-in      | Interrupting an assistant while it is speaking   | "Barge-in is essential to conversational fluidity."            |
| Backpressure  | When incoming data exceeds processing capacity   | "Bounded buffers help manage backpressure."                    |
| Acoustic echo | Speaker-generated sound captured by a microphone | "Acoustic echo cancellation prevents Voi from hearing itself." |

**Next: Component 4 — Realtime Voice Session.** We will establish how Voi connects to Gemini Live, streams bidirectional audio, registers callable functions, handles asynchronous delegation and maintains conversational continuity independently of background tasks.
