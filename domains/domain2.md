# **Voi — Requirements Engineering**

**Domain 2 of 8: Conversation and Reasoning**

We will complete and approve each domain before proceeding to the next. Technology selection and system design will follow once all eight domains have been defined.

## **2.1. Objective**

Voi must interpret natural speech, understand the user's intentions and determine the appropriate response or action without requiring explicit commands, structured prompts or manual mode switching.

Conversation and execution should feel like a single, continuous experience.

## **2.2. Functional requirements**

| ID     | Requirement                                              | Priority    |
| ------ | -------------------------------------------------------- | ----------- |
| CON-01 | Understand natural, unstructured speech                  | MVP         |
| CON-02 | Maintain conversational context                          | MVP         |
| CON-03 | Distinguish conversation from executable instructions    | MVP         |
| CON-04 | Extract multiple assignments from a single instruction   | MVP         |
| CON-05 | Understand references to existing assignments            | MVP         |
| CON-06 | Interpret corrections and follow-up instructions         | MVP         |
| CON-07 | Request clarification when necessary                     | MVP         |
| CON-08 | Provide concise, natural spoken responses                | MVP         |
| CON-09 | Remain conversational while assignments execute          | MVP         |
| CON-10 | Understand references to the user's environment          | Enhancement |
| CON-11 | Interpret conditional instructions and task dependencies | Enhancement |
| CON-12 | Maintain awareness of overarching user objectives        | Enhancement |

## **2.3. Intent classification**

Voi must recognise the following types of user intentions.

| Intent                | Example                                                 |
| --------------------- | ------------------------------------------------------- |
| Conversation          | "What do you think of this idea?"                       |
| Knowledge retrieval   | "Explain how WebSockets work."                          |
| Immediate action      | "Open my project folder."                               |
| Background assignment | "Research speech recognition models."                   |
| Compound assignment   | "Research voice models and have Claude review my code." |
| Task modification     | "Actually, focus on open-source models."                |
| Task cancellation     | "Forget the research assignment."                       |
| Status inquiry        | "How far along are you?"                                |
| Contextual inquiry    | "What's wrong with this function?"                      |
| Conditional action    | "Run the tests when Claude finishes."                   |

The distinction must remain internal to Voi. The user should speak naturally.

## **2.4. Conversational behaviour**

I propose the following behavioural rules.

**Brevity:** Voi should communicate like a competent colleague rather than read aloud a ChatGPT response.

**User:** Research alternatives to PostgreSQL.

**Voi:** Certainly. I'll compare performance, scalability and cost.

**Continuity:** Voi must understand references to previous statements.

**User:** What do you think about using Redis?

**Voi:** It would be suitable for caching, but I wouldn't recommend it as your primary database.

**User:** Have Claude implement that.

**Voi:** I'll have Claude implement Redis as the caching layer.

**Concurrency:** An ongoing assignment must never prevent the user from having another conversation.

**Discretion:** Voi should not announce every internal decision, tool invocation or reasoning step.

**Honesty:** Voi must distinguish between what it intends to do, what it is currently doing and what it has successfully completed.

## **2.5. Edge cases**

| Scenario                  | Expected behaviour                                            |
| ------------------------- | ------------------------------------------------------------- |
| Ambiguous instruction     | Ask a concise clarifying question.                            |
| Misunderstood instruction | Accept the correction and revise the intended action.         |
| Unsupported operation     | Explain the limitation briefly.                               |
| Conflicting instructions  | Resolve the conflict or request clarification.                |
| Unclear task reference    | Ask which assignment the user means.                          |
| Model failure             | Report the failure without terminating unrelated assignments. |
| User interrupts Voi       | Stop speaking and listen.                                     |
| User is thinking aloud    | Do not automatically interpret speculation as authorisation.  |

## **2.6. Acceptance criteria**

Domain 2 is considered complete when Voi can:

- Understand and execute ordinary spoken instructions.
- Extract three independent assignments from one utterance.
- Maintain a conversation while all three assignments execute.
- Correctly identify and modify an existing assignment.
- Understand a follow-up instruction without requiring the original context to be repeated.
- Distinguish an exploratory discussion from an instruction to act.

## **2.7. Product decision — Personality and initiative**

This is the principal decision I want us to settle for this domain.

How should Voi respond when it receives an instruction that leaves some details unspecified?

### **Alternative Angles**

| Approach              | Advantages                                     | Disadvantages                            | Best Suited When          |
| --------------------- | ---------------------------------------------- | ---------------------------------------- | ------------------------- |
| Literal assistant     | Predictable execution                          | Requires frequent clarification          | Precision-critical work   |
| Intelligent colleague | Exercises reasonable judgement                 | Occasionally makes incorrect assumptions | General productivity      |
| Proactive advisor     | Challenges decisions and suggests improvements | Potentially intrusive                    | Complex professional work |

**My recommendation is the intelligent colleague, with selective proactive advice.**

For example, if you say:

> Voi, have Claude implement authentication.

Rather than interrogating you about every implementation detail, Voi should examine the available project context, make reasonable assumptions and proceed within its permissions.

However, if it identifies a consequential architectural problem, it should bring that to your attention.

This is much closer to the J.A.R.V.I.S. experience: competent, concise, independent and capable of exercising judgement without becoming intrusive.

The proposed requirements and priorities remain subject to your approval.

**Do you agree with this conversational behaviour and level of initiative?**

Once approved, we proceed to **Domain 3 — Context and Environmental Awareness**, where we determine what Voi should be able to see, access and understand about your computer.

### **Vocabulary of Note**

| Term       | Meaning                                           | Example                                                                        |
| ---------- | ------------------------------------------------- | ------------------------------------------------------------------------------ |
| Discretion | Judgement about when and how to act               | "Voi should exercise discretion when interrupting the user."                   |
| Utterance  | A spoken statement or instruction                 | "A single utterance may contain multiple assignments."                         |
| Initiative | The ability to act independently when appropriate | "The assistant should demonstrate initiative without exceeding its authority." |
