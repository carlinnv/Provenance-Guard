# Provenance-Guard
Provenance Guard is a backend system that creative sharing social media platforms can plug in to classify content submitted by users. Content is scored and given a label: AI-generated, human-generated, or unsure. The program should also handle appeals from users who think that their posts have been misclassified. 


# Architecture Overview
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


# Confidence Scoring

Together, these signals cover both the broad likelihood of model generation and the smaller structural clues inside the writing itself. To combine them, the system computes a weighted average of the two scores — weighting the LLM signal more heavily (0.6 × llm_score + 0.4 × style_score) since it captures global generation patterns, while the stylometric signal adds a secondary check on writing texture. The resulting combined score is then thresholded: above 0.7 maps to AI-generated, below 0.35 maps to human-generated, and anything in between is labeled uncertain.

## Example 1 — High confidence (score: 0.71, label: AI-generated)

Submitted text: *"Artificial intelligence is transforming the way we approach problem-solving across industries. By leveraging machine learning algorithms and vast datasets, organizations can now automate complex tasks, improve decision-making, and drive innovation at unprecedented speed and scale."*

```json
{
  "label": "AI-generated",
  "confidence": 0.71,
  "signals": { "llm_score": 0.85, "style_score": 0.50 },
  "transparency_text": "This content was likely produced by an AI writing tool. Our system analyzed sentence patterns and writing style and found strong signals consistent with AI generation."
}
```

The LLM signal (0.85) strongly flags this as AI-generated. The stylometric signal is more moderate (0.50) because the passage is short. The weighted combination (0.71) clears the 0.7 threshold, so the system assigns the AI-generated label. The transparency text says "likely" rather than "very likely" because the score falls between 0.7 and 0.9.

## Example 2 — Low confidence (score: 0.49, label: Origin unclear)

Submitted text: *"I don't know, honestly. Writing used to feel easier before I started second-guessing everything. Some days a sentence just comes out right and others it's like pulling teeth — my drafts end up full of crossed-out lines and half-finished thoughts that never quite land."*

```json
{
  "label": "Origin unclear",
  "confidence": 0.49,
  "signals": { "llm_score": 0.52, "style_score": 0.44 },
  "transparency_text": "Our system could not determine with confidence whether this content was written by a human or generated by an AI. This may occur with short texts, heavily edited content, or writing that does not match typical patterns for either source."
}
```

Both signals land in the middle range: the LLM signal (0.52) is uncertain, and the stylometric signal (0.44) picks up some regularity but not enough to be decisive. The combined score of 0.49 sits in the uncertain band (0.35–0.70), so the system returns "Origin unclear" rather than committing to either label. The gap between 0.49 and 0.71 produces meaningfully different outputs: a different label, a different threshold branch, and different transparency wording.



# Transparency Label 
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


# Rate Limiting 

The `/submit` endpoint is limited to **5 requests per minute** and **30 requests per day**, enforced per IP address via Flask-Limiter.

**5/minute** — A writer revising and re-submitting a draft could realistically do this several times in quick succession, so 5/minute gives real users plenty of room. A script flooding the endpoint would trip this limit within seconds of starting. The LLM signal also takes ~1–2 seconds per call, so a human cannot naturally hit this ceiling.

**30/day** — Even a prolific user working through multiple drafts across a full day is unlikely to submit more than 10–15 times. 30 is generous enough not to frustrate legitimate users, but low enough to prevent a bad actor from bulk-classifying large content libraries through this endpoint in a single day.


Audit Log: Every attribution decision — including confidence score, signals used, and any appeals — must be captured in a structured audit log. Document the log in your README (or via the GET /log output) with at least 3 entries visible.

The audit log is an append-only JSONL file (`audit_log.jsonl`). Every entry is a JSON object on its own line. There are two event types:

**`classified`** — written on every `/submit` call:
```json
{
  "event": "classified",
  "content_id": "94d987af-1126-49dd-ae01-f65b1118cf1a",
  "creator_id": "user-1",
  "timestamp": "2026-06-30T16:28:18.859919+00:00",
  "attribution": "AI-generated",
  "signals": { "llm_score": 0.85, "style_score": 0.5 },
  "confidence": 0.71,
  "status": "classified"
}
```

**`appeal`** — written on every `/appeal` call, linked to the original by `content_id`:
```json
{
  "event": "appeal",
  "appeal_id": "e1845a76-f7e8-40ed-b848-f096827ccc07",
  "content_id": "94d987af-1126-49dd-ae01-f65b1118cf1a",
  "timestamp": "2026-06-30T16:28:55.121820+00:00",
  "creator_reasoning": "This was written by me.",
  "notes": null,
  "original_label": "AI-generated",
  "status": "under_review"
}
```

A third classification entry with a different result:
```json
{
  "event": "classified",
  "content_id": "b3412cf6-b9b8-46ba-bf8f-ac95fd3290bf",
  "creator_id": "ratelimit-test",
  "timestamp": "2026-06-30T16:34:04.119540+00:00",
  "attribution": "Origin unclear",
  "signals": { "llm_score": 0.87, "style_score": 0.4333 },
  "confidence": 0.6953,
  "status": "classified"
}
```

To query the full live log: `GET /log` returns all entries as a JSON array. Whether a classification has an appeal filed can be determined by scanning for an `"event": "appeal"` entry sharing the same `content_id`.


## Proof of Rate Limit Output for Graders
I received the following output when I sent 12 rapid requests. This is more than the 5 per minute limit, which is why only the first five return "200"'s. 
```200
200
200
200
200
429
429
429
429
429
429
429
```


# Known Limitations

**Poems and other intentionally repetitive human writing** are the most predictable failure case. The stylometric heuristics score low vocabulary type-token ratio and uniform sentence endings as AI-like signals — but those are defining features of poetry, not evidence of machine generation. A sonnet with a consistent rhyme scheme and constrained word set will score higher than it should on the stylometric signal, pushing the combined score toward the uncertain zone or even a false AI-generated label.

**Machine-translated human text** is a related failure mode. When a person writes in their native language and the text is run through a translation service, the output tends to be syntactically regular and stylistically flat — patterns that both signals associate with AI generation. The system has no way to distinguish this from genuinely AI-generated text using the signals currently implemented.


# Spec Reflection

**One way the spec helped:** The spec required the appeal workflow to capture the creator's reasoning, log it alongside the original decision, and update the content's status — three concrete requirements that made the implementation straightforward. Having the status model spelled out (classified → under_review) meant the append-only JSONL design fell naturally into place: each event type carries its own status, and the current state of any piece of content is the status on its most recent log entry.

**One way implementation diverged:** The spec described the human threshold as "below 0.3 maps to human-generated," but testing showed the stylometric signal rarely produces scores that low for genuine human prose — it tends to cluster around 0.4–0.5 even for clearly human writing. The threshold was raised to 0.35 to make the human-authored label reachable in practice. Without that adjustment, the human-authored label would almost never trigger, making the system effectively a two-label classifier.


# AI Usage Section

**Instance 1 — Stylometric feature selection:** I asked the AI to implement a stylometric signal using sentence length uniformity, vocabulary variety, bigram repetition, and punctuation uniformity. The AI produced the function as described, but during testing all scores clustered between 0.45 and 0.47 regardless of the input. I investigated and found that bigram repetition returns near-zero for typical prose because short texts rarely repeat two-word sequences — it wasn't differentiating anything. I overrode the AI's implementation by replacing bigram repetition with average sentence length, which captures the 15–25 word clustering pattern common in AI-generated text and produces a wider, more useful score range.

**Instance 2 — creator_id handling:** When scaffolding the submission endpoint, the AI auto-generated a UUID for `creator_id` the same way it did for `content_id`. I corrected this: `content_id` identifies a submission and should be system-generated, but `creator_id` identifies a person and must come from the caller — auto-generating it would silently discard the actual user identity on every request where the field was omitted. I changed it to `body.get("creator_id")` with no default, so a missing creator is stored as `null` rather than a random ID.