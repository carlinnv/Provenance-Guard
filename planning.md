# Architecture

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
- Output: A float score between 0.0 and 1.0, where 1.0 means the model is highly confident the text is AI-generated and 0.0 means highly confident it is human-generated.

## 2. Stylometric Heuristics

- What it measures: This signal looks at writing style features such as sentence length patterns, vocabulary variety, repetition, punctuation habits, and how predictable the structure is.
- How it differentiates human and AI text: Human writing usually shows more variation in rhythm, more idiosyncratic style, and less uniform structure. AI-generated text often stays more consistent, more statistically regular, and less personally distinctive, which the heuristics can detect.
- What it cannot capture: It does not reliably identify meaning, intent, or truthfulness. A human who writes in a very formal or repetitive style may look AI-like, and an AI text that has been edited or mixed with human changes may no longer show the same stylistic pattern.
- Output: A float score between 0.0 and 1.0, aggregated from the individual style features, where 1.0 indicates a strongly AI-like stylistic pattern and 0.0 indicates a strongly human-like one.

Together, these signals cover both the broad likelihood of model generation and the smaller structural clues inside the writing itself. To combine them, the system computes a weighted average of the two scores — weighting the LLM signal more heavily (e.g. 0.6 × llm_score + 0.4 × style_score) since it captures global generation patterns, while the stylometric signal adds a secondary check on writing texture. The resulting combined score is then thresholded: above 0.7 maps to AI-generated, below 0.3 maps to human-generated, and anything in between is labeled uncertain.

## Uncertainty Representation

The combined score is a continuous value, and the system treats different ranges meaningfully rather than collapsing everything into a single binary decision.

- **Score ≈ 0.9 (high-confidence AI):** Both signals agree strongly that the text is AI-generated. The system issues an AI-generated label with high certainty. Platforms consuming the API can treat this tier as suitable for automated enforcement or prominent disclosure, since the risk of a false positive is low.
- **Score ≈ 0.6 (uncertain):** The signals are in conflict or neither is strong enough to cross a threshold. The system labels the content as uncertain rather than guessing. This is the expected outcome for short texts, heavily edited AI output, or unusually polished human writing — cases where neither signal has enough evidence. Platforms should surface this as "could not determine" rather than a weak AI verdict, and may want to prompt a human review instead of acting automatically.
- **Score ≈ 0.3 (low-confidence human):** The combined score sits at the lower threshold boundary. The system labels the content as human-generated, but the margin is narrow. A 0.3 is meaningfully less certain than a 0.05, and the transparency label should reflect that — for example, "likely human-generated" rather than "human-generated." Platforms can use this distinction to decide whether to surface an appeal option proactively.

The key design principle is that the score is always returned alongside the label so the consuming platform can apply its own policy. A platform enforcing strict disclosure requirements might lower the AI threshold to 0.6; a platform that prioritizes avoiding false positives might raise it to 0.8. The system does not make that policy decision — it exposes the score and lets the label serve as a sensible default.


# Transparency Label Design

The label is the only part of the system the end user sees, so the wording must be accurate without overstating certainty. Each label has a short form (shown inline on a platform) and a long form (shown in a detail view or on hover).

## High-Confidence AI (score ≥ 0.7)

- **Short:** `AI-generated`
- **Long:** `This content was likely produced by an AI writing tool. Our system analyzed sentence patterns and writing style and found strong signals consistent with AI generation.`
- **Note:** If the score is above 0.9, the long form may say "very likely" instead of "likely" to reflect the higher certainty.

## High-Confidence Human (score ≤ 0.3)

- **Short:** `Human-authored`
- **Long:** `This content appears to have been written by a person. Our system found writing patterns consistent with human authorship.`
- **Note:** If the score is between 0.2 and 0.3 (low-confidence end of the human range), the long form uses "likely written by a person" to signal the narrower margin.

## Uncertain (0.3 < score < 0.7)

- **Short:** `Origin unclear`
- **Long:** `Our system could not determine with confidence whether this content was written by a human or generated by an AI. This may occur with short texts, heavily edited content, or writing that does not match typical patterns for either source.`
- **Note:** The uncertain label should never be presented as a weak AI verdict. The short form "Origin unclear" is chosen specifically to avoid implying the system is leaning one way.

## General Rules

- The label never shows the raw score to end users. The score is available only through the API response for platform-level policy decisions.
- All three labels include a link to a brief explainer page describing how the system works and how to file an appeal.
- If an appeal is active, all three labels gain an appended line: `A review of this attribution is currently in progress.`

# Appeals Workflow

## Who Submits Appeals

Appeals are submitted by the content creator or the account that owns the content — not by general platform users or third parties. The assumption is that the person most motivated to contest a wrong label is the one whose work was classified.

## What They Provide

When submitting an appeal via `POST /appeal`, the creator provides:

- **Content ID or decision ID** — identifies the specific classification being contested.
- **Appeal reason** — a free-text explanation of why they believe the label is wrong. This is required. Examples: "I wrote this myself," "this was drafted by AI but substantially rewritten by me," or "the text was flagged incorrectly."
- **Supporting notes** (optional) — any additional context, such as a link to a draft, a timestamp of creation, or a description of their writing process.

## What the System Does on Receipt

1. The appeal endpoint validates that the content ID exists and that an active decision is attached to it.
2. The content status is updated to `under_review`. The original label is not removed or changed — it stays visible with the appended line indicating a review is in progress.
3. An appeal record is written to the audit log, linking the appeal ID to the original decision ID and storing the creator's reason and notes.
4. The system does not make an automated ruling on the appeal. It queues the appeal for a human reviewer.

## What a Human Reviewer Sees

When a reviewer opens the appeal queue, each entry shows:

- The original content (full text of the submission)
- The system's label and confidence score at the time of classification
- The individual signal scores that produced the combined score (llm_score, style_score)
- The creator's appeal reason and any supporting notes
- The timestamp of the original decision and the timestamp of the appeal
- The content's status (always `under_review` in the queue)

The reviewer can then mark the appeal as **upheld** (label is corrected and the audit log records the override) or **denied** (original label stands and the audit log records the denial). Either outcome clears the `under_review` status and removes the in-progress notice from the label.

# Edge Cases

## 1. Repetitive Human Text (Poems, Song Lyrics, Liturgical Writing)

Some genres use repetition as a deliberate craft choice — refrains, anaphora, parallel stanzas. The stylometric signal reads repetition as AI-like regularity, since AI-generated text tends to be statistically uniform. A well-structured poem could score high on the style signal even though it is entirely human-authored.

**Why it is hard to catch:** The signal is not wrong in what it measures — the text genuinely is repetitive. The problem is that the signal has no awareness of genre convention. A sonnet and a GPT output can look identical from a stylometric standpoint.

**Expected system behavior:** The combined score will likely land in the uncertain range or tip toward AI-generated depending on how strong the LLM signal is. If the LLM signal is also high, the system may issue an incorrect AI-generated label with meaningful confidence, which is the failure mode worth designing against.

**Mitigation to consider:** Accept an optional `content_type` field in the submission metadata (e.g. `poem`, `lyrics`, `legal`). If present, the confidence scorer could widen the uncertain band for known repetitive genres before thresholding, reducing the chance of a false positive label.

## 2. Machine-Translated Human Text

A creator writes in their native language, then uses a translation tool to produce the English version they submit. The translation step replaces idiosyncratic phrasing with grammatically smooth, structurally uniform output — exactly the pattern both signals associate with AI generation. The content is human-authored but the surface text looks machine-produced.

**Why it is hard to catch:** The creator's appeal claim ("I wrote this") is true but incomplete. A human reviewer reading the appeal would not know a translation step occurred unless the creator mentions it, and the signal scores would appear to support the original label. This is one of the few cases where a correct appeal might still be hard to verify.

**Expected system behavior:** Both signals may agree strongly, pushing the combined score above 0.7 and producing a high-confidence AI-generated label. The system has no way to detect the translation step from the submitted text alone.

**Mitigation to consider:** Add an optional `original_language` field to the submission payload. If the value differs from the output language, the system can flag the result as translation-influenced in the audit log and soften the label to "Origin unclear" regardless of the combined score. This does not fix the signal problem but prevents the system from issuing a confident wrong verdict.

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


# AI Tool Plan 
## Milestone 3 (Submission Endpoint + First Signal)
I will provide the detection signals section and the system flow diagrams to the AI tool. I will then ask it to generate a Flask app skeleton and the first signal function from these sources. I will verify the output by testing a few inputs directly and printing their output before wiring into the endpoint. 

## Milestone 4 (Second Signal + Confidence Scoring) 
I will, once again, provide the detection signals section, uncertainty representation section, and system flow diagrams from this file. I expect to receive the second signal function and confidence scoring logic. I will then manually test that AI-generated text and human-generated texts return varying confidence scores. 

## Milestone 5 (Production Layer)
I will provide the AI tool with the Transparency Label Design, Appeals Workflow, and system diagram sections from this file. I expect to receive the label generation logic and the /appeal endpoint. I will verify the output by testing a variety of inputs and ensuring that all three labels appear and are reachable. I will also make sure that the appeals' statuses are updated accordingly. 