# **Voi — Requirements Engineering**

**Domain 3 of 8: Context and Environmental Awareness**

Domain 2 — Conversation and Reasoning — is approved.

## **3.1. Objective**

Voi must understand the user's working environment sufficiently to eliminate the need to manually transfer information between applications and AI systems.

The user should be able to refer to something on their computer as naturally as they would when speaking to a colleague sitting beside them.

For example:

> Voi, explain this error and have Claude investigate it while I continue working.

The user should not have to copy the error message, identify the application or manually provide the project directory if Voi can reliably ascertain that information.

## **3.2. Levels of contextual awareness**

| Level | Capability            | Example                                                      |
| ----- | --------------------- | ------------------------------------------------------------ |
| 1     | Application awareness | Know which application is active.                            |
| 2     | Window awareness      | Identify the current document, window or project.            |
| 3     | Selection awareness   | Understand highlighted text or code.                         |
| 4     | Screen awareness      | Interpret visible content through vision.                    |
| 5     | Workspace awareness   | Understand the surrounding files and project structure.      |
| 6     | Historical awareness  | Understand previous activities and assignments.              |
| 7     | Objective awareness   | Understand what the user is ultimately trying to accomplish. |

Each level builds upon the preceding capabilities, although they need not be implemented in strict numerical order.

## **3.3. Functional requirements**

| ID     | Requirement                                                | Priority    |
| ------ | ---------------------------------------------------------- | ----------- |
| CTX-01 | Identify the active application                            | MVP         |
| CTX-02 | Identify the active window and its title                   | MVP         |
| CTX-03 | Capture screen content on demand                           | MVP         |
| CTX-04 | Interpret visible content using an AI model                | MVP         |
| CTX-05 | Understand contextual references such as "this" and "here" | MVP         |
| CTX-06 | Access authorised files and directories                    | MVP         |
| CTX-07 | Preserve the originating context of a delegated assignment | MVP         |
| CTX-08 | Retrieve selected text or code from supported applications | High        |
| CTX-09 | Understand the structure of an active codebase             | High        |
| CTX-10 | Return results to their original application or location   | High        |
| CTX-11 | Maintain awareness across multiple applications            | Enhancement |
| CTX-12 | Track changes in the user's working environment            | Enhancement |
| CTX-13 | Observe and understand workflows over time                 | Enhancement |
| CTX-14 | Infer overarching user objectives                          | Enhancement |

## **3.4. Context Anchoring**

I would introduce a basic form of Context Anchoring into the MVP, rather than postponing the entire capability.

Whenever Voi receives a contextual assignment, it should retain the relevant information about where that assignment originated.

| Context attribute    | Example                                            |
| -------------------- | -------------------------------------------------- |
| Application          | Visual Studio Code                                 |
| Workspace            | `/projects/voi`                                    |
| Active file          | `main.py`                                          |
| Relevant content     | Authentication function                            |
| User instruction     | Investigate the authentication error               |
| Intended destination | Project directory                                  |
| Captured context     | Relevant screen or file content at assignment time |

This prevents a fundamental concurrency problem: the user may have switched applications by the time an agent finishes its assignment.

Voi must not confuse where the user is working now with where an assignment originally belonged.

## **3.5. Expected user experience**

| User instruction                    | Voi's behaviour                                            |
| ----------------------------------- | ---------------------------------------------------------- |
| "What am I looking at?"             | Interpret the active screen.                               |
| "Explain this error."               | Retrieve and analyse the relevant error.                   |
| "Have Claude fix this."             | Identify the relevant project and delegate the assignment. |
| "Research this paragraph."          | Capture the relevant content and conduct research.         |
| "Put the results in that document." | Resolve the intended document and prepare the results.     |
| "What were we working on earlier?"  | Retrieve available historical context.                     |
| "Don't look at my screen."          | Disable screen access.                                     |

The user should not need to learn a special command syntax.

## **3.6. Context acquisition strategy**

The principal product decision for this domain is **when Voi should observe the user's environment.**

### **Alternative Angles**

| Approach                 | Advantages                      | Disadvantages                              | Best Suited When                 |
| ------------------------ | ------------------------------- | ------------------------------------------ | -------------------------------- |
| On-demand observation    | Private, efficient, predictable | Limited historical awareness               | MVP                              |
| Event-driven observation | Greater contextual continuity   | Requires application monitoring            | Advanced productivity            |
| Periodic observation     | Builds environmental awareness  | Increased cost and privacy concerns        | Advanced contextual intelligence |
| Continuous observation   | Closest to J.A.R.V.I.S.         | High resource consumption and privacy risk | Mature product                   |

**My recommendation is a hybrid of on-demand observation and lightweight event-driven awareness.**

Voi can maintain basic awareness of the active application and window, while only capturing detailed screen content when a user instruction requires it and permission has been granted.

This provides considerable contextual intelligence without continuously transmitting screenshots to an AI model.

## **3.7. Edge cases**

| Scenario                                   | Expected behaviour                                      |
| ------------------------------------------ | ------------------------------------------------------- |
| User changes applications during execution | Preserve the assignment's original context.             |
| Multiple documents are open                | Resolve the intended document or ask for clarification. |
| Screen contains sensitive information      | Avoid unnecessary capture or transmission.              |
| Application access is restricted           | Explain the limitation.                                 |
| Screen interpretation is uncertain         | Avoid acting on unsupported assumptions.                |
| Original file has been modified            | Validate its current state before applying changes.     |
| User revokes permission                    | Immediately discontinue the relevant observation.       |

## **3.8. Acceptance criteria**

Domain 3 is considered complete when Voi can:

- Identify the active application and window.
- Interpret visible screen content when requested.
- Understand contextual instructions without manual copying and pasting.
- Associate assignments with their originating files or applications.
- Retain that context after the user switches applications.
- Operate without interfering with the user's mouse, keyboard or active workspace.
- Respect revoked screen-access permissions.

## **3.9. Proposed scope boundary**

For the hackathon, I would prioritise three working environments:

| Environment      | Purpose                                       |
| ---------------- | --------------------------------------------- |
| Code editor      | Pair programming and coding agent delegation  |
| Web browser      | Research and information retrieval            |
| Local filesystem | File access, organisation and result delivery |

Supporting every desktop application immediately would introduce unnecessary integration complexity. The specific operating system, application integrations and screen-access mechanisms remain undecided.

**Decision requiring your approval:** Voi maintains lightweight awareness of the active application and window, acquires detailed visual context on demand, and preserves the originating context of every contextual assignment.

Continuous screen observation and comprehensive workflow learning remain future enhancements.

If approved, we proceed to **Domain 4 — Task Orchestration**, which I consider the most important engineering domain in Voi. It governs concurrency, delegation, task modification, cancellation, dependencies and background execution.

### **Vocabulary of Note**

| Term                | Meaning                                      | Example                                                         |
| ------------------- | -------------------------------------------- | --------------------------------------------------------------- |
| Ascertain           | Establish something with certainty           | "Voi must ascertain which document I am referring to."          |
| Context acquisition | Obtaining relevant environmental information | "Context acquisition should occur without disrupting the user." |
| Event-driven        | Operating in response to specific events     | "Application awareness will be event-driven."                   |
