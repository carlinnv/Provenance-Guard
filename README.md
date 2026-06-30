# Provenance-Guard
Provenance Guard is a backend system that creative sharing social media platforms can plug in to classify content submitted by users. Content is scored and given a label: AI-generated, human-generated, or unsure. The program should also handle appeals from users who think that their posts have been misclassified. 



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

