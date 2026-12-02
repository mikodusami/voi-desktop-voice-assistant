A senior Google AI engineer would now translate the product vision into **measurable engineering requirements** before selecting technologies or designing the architecture.

We know what problem Voi solves. We must now establish precisely what the system must do, how it should behave, and what constitutes success.

For a three-day hackathon, I would adopt a lightweight version of a production engineering process rather than spend excessive time on documentation.

## **1. Engineering roadmap**

| Phase                       | Deliverable                                         | Status      |
| --------------------------- | --------------------------------------------------- | ----------- |
| 1. Product Vision           | Problem statement, philosophy and product identity  | Complete    |
| 2. Requirements Engineering | Functional and non-functional requirements          | **Current** |
| 3. Scope Definition         | MVP boundaries and prioritised feature backlog      | Preliminary |
| 4. Technical Feasibility    | Validate the most difficult technical assumptions   | Pending     |
| 5. Technology Selection     | Models, languages, frameworks and tooling           | Pending     |
| 6. System Design            | Architecture, components, interfaces and data flows | Pending     |
| 7. Detailed Design          | State management, concurrency and execution logic   | Pending     |
| 8. Implementation Planning  | Dependency-ordered engineering tasks                | Pending     |
| 9. Implementation           | Incremental development                             | Pending     |
| 10. Evaluation              | Testing, benchmarking and acceptance criteria       | Pending     |

## **2. Phase 2 — Requirements Engineering**

I would divide Voi into eight functional domains, each of which we will specify independently.

| Domain        | Responsibility              | Central Question                                |
| ------------- | --------------------------- | ----------------------------------------------- |
| Audio         | Listening and speaking      | How does Voi hear and communicate?              |
| Conversation  | Understanding and reasoning | How does Voi interpret human intentions?        |
| Context       | Environmental awareness     | How does Voi understand what the user is doing? |
| Orchestration | Task coordination           | How does Voi manage simultaneous assignments?   |
| Execution     | Tools and external agents   | How does Voi perform actual work?               |
| Memory        | Information retention       | What should Voi remember?                       |
| Autonomy      | Independent decision-making | When can Voi act without instruction?           |
| Security      | Permissions and safeguards  | What is Voi permitted to do?                    |

These are functional domains, not necessarily separate services or architectural components. We will make that distinction during system design.

## **3. Non-functional requirements**

A capable AI system is not necessarily a usable one. We must also establish measurable quality targets.

| Requirement             | Proposed initial target                                        |
| ----------------------- | -------------------------------------------------------------- |
| Wake-word detection     | Under 500 ms after the wake word is spoken                     |
| Voice acknowledgement   | Within 1.5 seconds for ordinary commands                       |
| Conversation response   | Begin responding within 2 seconds for simple questions         |
| Concurrent assignments  | At least 3 independent tasks                                   |
| Foreground interference | No unauthorised mouse or keyboard takeover                     |
| Context switching       | Zero mandatory application switches during supported workflows |
| Task isolation          | Failure of one task must not terminate unrelated tasks         |
| Recoverability          | Failed assignments can be retried or cancelled                 |
| Privacy                 | Explicit control over microphone and screen access             |
| Observability           | Task activity and errors accessible through the terminal       |

These are proposed engineering targets, not demonstrated performance figures. We will revise them after technical feasibility testing.

## **4. How we should specify each domain**

For every functional domain, we establish:

- **Requirements:** What the system must do.
- **Behaviour:** How it responds under different circumstances.
- **Edge cases:** What happens when something goes wrong.
- **Acceptance criteria:** How we objectively verify that it works.
- **Priority:** Whether it belongs in the MVP or a subsequent release.

For an AI system, we must also distinguish between deterministic behaviour and probabilistic behaviour. Task cancellation, permissions and execution state should be deterministic. Language understanding and reasoning can be probabilistic, but must be evaluated.

## **5. Engineering principles for Voi**

I would establish these principles before writing any production code.

| Principle                     | Rationale                                                                    |
| ----------------------------- | ---------------------------------------------------------------------------- |
| Separation of concerns        | Voice interaction must operate independently of task execution.              |
| Modularity                    | New capabilities should be introduced without redesigning the entire system. |
| Fault isolation               | One failing agent must not compromise the assistant.                         |
| Extensibility                 | New models, tools and agents should be interchangeable.                      |
| Observability                 | Every significant system action should be traceable.                         |
| Human sovereignty             | The user retains ultimate authority over the system.                         |
| Incremental delivery          | Every development milestone produces a working system.                       |
| Evaluation-driven development | AI behaviour is tested rather than assumed to be correct.                    |

## **6. Where we begin**

**Domain 1 — Audio and Voice Interaction**

Voice is Voi's primary interface. Consequently, its design deserves the same attention that a conventional application would give its entire graphical interface.

We need to determine the following behaviour:

| Capability           | Proposed behaviour                                             |
| -------------------- | -------------------------------------------------------------- |
| Activation           | Saying "Voi" activates the assistant.                          |
| Listening            | Voi accepts natural, uninterrupted speech.                     |
| Interruption         | The user can interrupt Voi while it is speaking.               |
| Continuity           | Follow-up instructions do not require repeating the wake word. |
| Background execution | Voi remains available while agents work.                       |
| Notification         | Voi can initiate speech when a significant event occurs.       |
| Silence              | Voi refrains from unnecessary commentary.                      |
| Deactivation         | A voice command or inactivity ends active listening.           |

### **First product decision: How should Voi listen?**

## **Alternative Angles**

| Approach                           | Advantages                                       | Disadvantages                                 | Best Suited When       |
| ---------------------------------- | ------------------------------------------------ | --------------------------------------------- | ---------------------- |
| Wake word + conversational session | Natural, predictable and relatively private      | Requires session management                   | **MVP — recommended**  |
| Wake word for every command        | Simple and reliable                              | Repetitive and unnatural                      | Basic voice assistants |
| Continuous contextual listening    | Closest to J.A.R.V.I.S.                          | Privacy, accidental activation and complexity | Advanced releases      |
| Adaptive listening                 | Adjusts listening behaviour according to context | More difficult to implement reliably          | Mature product         |

My recommendation is wake-word activation followed by a natural conversational session, with optional continuous listening introduced later.

For example:

**You:** Voi, have Claude investigate the authentication bug.

**Voi:** Understood.

**You:** And run the existing tests in the meantime.

**Voi:** Both are underway.

You continue working for several minutes.

**Voi:** The tests have passed. Claude has identified a potential issue with token validation.

**You:** Tell it to fix that.
