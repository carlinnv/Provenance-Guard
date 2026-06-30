# Provenance-Guard
Provenance Guard is a backend system that creative sharing social media platforms can plug in to classify content submitted by users. Content is scored and given a label: AI-generated, human-generated, or unsure. The program should also handle appeals from users who think that their posts have been misclassified. 



# ✅ Features 

Content Submission Endpoint: Build an API endpoint that accepts a piece of text-based content (a poem, a short story excerpt, a blog post) for attribution analysis. The endpoint must return a structured response including the attribution result, confidence score, and the transparency label text that would be shown to the user.


Multi-Signal Detection Pipeline: Your detection pipeline must use at least 2 distinct signals to classify content. Single-signal detection is not acceptable. Your planning.md and README must explain what each signal captures and why you chose them. A strong default pairing would be LLM-based classification and stylometric heuristics. 


Confidence Scoring with Uncertainty: Your system must return a confidence score, not just a binary label. The score should reflect genuine uncertainty — a 0.51 confidence should produce a meaningfully different transparency label than a 0.95. Your README must explain how you approached this and how you tested whether your scores are meaningful.


Transparency Label: Design and implement the label that would be displayed to a reader on the platform. It must communicate the attribution result in plain language and make the confidence level meaningful to a non-technical reader. Include a typed description of all three label variants (high-confidence AI, high-confidence human, uncertain) in your README — write out the exact text each one displays. You're welcome to include a screenshot or mockup as well, but the written description is what's required.


Appeals Workflow: Implement a mechanism for creators to contest a classification. At minimum, an appeal must: capture the creator's reasoning, log the appeal alongside the original decision, and update the content's status to "under review." Automated re-classification is not required.


Rate Limiting: Implement rate limiting on your submission endpoint. Your README must document the limits you chose and your reasoning for those specific values.


Audit Log: Every attribution decision — including confidence score, signals used, and any appeals — must be captured in a structured audit log. Document the log in your README (or via the GET /log output) with at least 3 entries visible.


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

