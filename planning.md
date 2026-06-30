# System Flows

## Submission Flow

```mermaid
flowchart TD
    Client -->|"POST /submit\n{ text, content_id, creator_id, timestamp }"| A[Submission Endpoint]
    A -->|"raw text + metadata"| B[Rate Limiter]
    B -->|"raw text"| C[Detection Pipeline]

    C -->|"raw text"| D[LLM Classifier]
    C -->|"raw text"| E[Stylometric Heuristics]

    D -->|"llm_score: float"| F[Signal Combiner]
    E -->|"style_score: float"| F

    F -->|"attribution: AI | human | uncertain"| G[Confidence Scorer]
    G -->|"attribution + confidence: float 0–1"| H[Transparency Label Formatter]
    H -->|"label_text: string"| I[Audit Log]
    H -->|"confidence + signals list"| I

    H -->|"decision object:\n{ content_id, label, confidence,\n  transparency_text, signals, status }"| Response
```

## Appeal Flow

```mermaid
flowchart TD
    Client -->|"POST /appeal\n{ content_id, appeal_reason, notes }"| A[Appeal Endpoint]
    A -->|"content_id + appeal_reason"| B[Lookup Original Decision]
    B -->|"original_decision + appeal_data"| C[Status Updater]
    C -->|"status → under_review"| D[Audit Log]
    D -->|"appeal_record:\n{ appeal_id, decision_id,\n  status: under_review,\n  original_label }"| Response
```

---

# End-to-End Text Path

When a user submits a piece of text, it follows this path through the system:

1. First, the text arrives at the content submission endpoint. This is the API entry point that accepts the user’s content and starts the attribution process.
2. The rate limiting layer checks whether the user is allowed to submit right now. Its job is to protect the system from potential bots or an attack.
3. The content is then passed into the detection pipeline. This is the part of the system that gathers more than one signal, such as LLM-based classification and stylometric heuristics, so that we have more than one guess to make a decision.
4. Each signal produces its own evidence. The LLM signal estimates whether the text looks AI-generated, while the stylometric signal looks for writing-pattern clues that lean toward AI-generated or human-generated text.
5. The classifier combines the signals into one attribution result. This is where the system decides whether the text is most likely AI-generated, human-generated, or uncertain.
6. The confidence scorer turns that decision into a confidence value. Its job is to express how sure the system is, so the platform can treat a 0.51 result differently from a 0.95 result.
7. The transparency label formatter converts the result and confidence into the exact label the user sees. This is the user-facing wording that explains the attribution in plain language.
8. The audit log records the decision. It stores the final label, confidence score, signals used, and any later appeal activity so the full decision trail is preserved.
9. If the creator disputes the result, the appeals workflow captures their explanation and changes the content status to under review. This does not replace the original label immediately, but it records the challenge alongside the original decision.

Summary: submission endpoint -> rate limiter -> detection pipeline -> signal analysis -> classifier -> confidence scorer -> transparency label -> audit log, with the appeals workflow available after the label is issued if the creator contests it.


# Detection Signals

The system uses two signals so the attribution decision does not depend on a single source of evidence.

## 1. LLM-Based Classification

- What it measures: This signal looks at the overall likelihood that a passage was produced by a language model, based on sentence patterns, word choice, and how smoothly the text is formed.
- How it differentiates human and AI text: AI-generated text often looks very polished, evenly structured, and broadly generic, while human text more often contains uneven phrasing, more personal choices, and small irregularities. The classifier uses those tendencies to estimate which source is more likely.
- What it cannot capture: It can miss short texts, heavily edited AI text, and strong human writing that is intentionally polished. It can also be fooled by prompts that make AI output sound more casual or more personal.

## 2. Stylometric Heuristics

- What it measures: This signal looks at writing style features such as sentence length patterns, vocabulary variety, repetition, punctuation habits, and how predictable the structure is.
- How it differentiates human and AI text: Human writing usually shows more variation in rhythm, more idiosyncratic style, and less uniform structure. AI-generated text often stays more consistent, more statistically regular, and less personally distinctive, which the heuristics can detect.
- What it cannot capture: It does not reliably identify meaning, intent, or truthfulness. A human who writes in a very formal or repetitive style may look AI-like, and an AI text that has been edited or mixed with human changes may no longer show the same stylistic pattern.

Together, these signals cover both the broad likelihood of model generation and the smaller structural clues inside the writing itself.


# API Surface Brainstorm

This is the smallest endpoint set that covers submission, review, appeals, and audit visibility.

## POST /submit

- What it accepts: A text payload, plus optional metadata such as content ID, creator ID, source platform ID, and timestamp.
- What it returns: A decision object with the content ID, final label, confidence score, transparency label text, the signals used, and the current review status.
- Why it exists: This is the main entry point where a piece of text is classified and immediately assigned the label the user sees.

## POST /appeals

- What it accepts: The original content ID or decision ID, the creator’s appeal reason, and optional supporting notes.
- What it returns: An appeal record with the appeal ID, linked decision ID, the new status of under review, and the original label that is being contested.
- Why it exists: This lets a creator challenge a classification without erasing the original decision.

## GET /status/{content_id}

- What it accepts: The content ID in the path.
- What it returns: The latest attribution status for that content, including the label, confidence, review state, and whether an appeal exists.
- Why it exists: This gives the platform a simple way to check the current state after submission or after an appeal.

## GET /log

- What it accepts: Optional filters such as content ID, label, date range, or decision type.
- What it returns: A structured audit trail with at least the decision event, signals used, confidence score, and any appeal events.
- Why it exists: This supports transparency, debugging, and the README requirement to show visible audit entries.