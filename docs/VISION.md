# Product vision
Voi is a voice-native intelligence layer for the personal computer that enables humans and AI agents to work concurrently, eliminating unnecessary context switching through natural conversation, contextual awareness and autonomous task execution.

**Tagline:** Stay in your flow.

Primary user: developers and other knowledge workers who already use multiple AI tools and want to remain immersed in their work. First use case: working in an editor while delegating code investigation, research and test execution.

Principles: voice first; uninterrupted foreground work; intelligent colleague rather than chat interface; real execution rather than simulated results; bounded delegated autonomy; context captured at instruction origin; selective speech; verifiable outputs; user retains authority. Reasonable low-risk assumptions are acceptable, but speculation is not authorisation. No unexpected mouse/keyboard control, clipboard manipulation, app focus change or arbitrary shell.

**Why Voi exists:** today's browser agents take over the user's own browser, mouse and keyboard, and the user has to wait. Voi gives the AI its own browser in the background, for sites that web search cannot reach, while the user keeps working (R18).

Non-goals: taking over the user's own mouse, keyboard, browser or apps, chat window, web dashboard, mandatory typing, unrestricted autonomous administration, always-on screen recording, distributed infrastructure, production-grade multi-user deployment. Terminal is optional administration, not the normal interaction path. A small native companion shows what Voi is doing without taking focus; it is not a chat window (R17, ADR-29). macOS first.

Success: the user continues editing while three real independent assignments progress, can ask for status or redirect one, and receives usable artifacts and truthful spoken outcomes without leaving their editor.
