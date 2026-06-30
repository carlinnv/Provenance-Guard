import json
import os
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

client = Groq(api_key=os.environ["GROQ_API_KEY"])

_SYSTEM_PROMPT = (
    "You are an AI content detection classifier. "
    "Given a passage of text, estimate the probability that it was produced by an AI language model. "
    "Return ONLY a JSON object with a single key: {\"score\": <float 0.0 to 1.0>}. "
    "0.0 means certainly human-written. 1.0 means certainly AI-generated."
)


def run_llm_classifier(text: str) -> float:
    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": text},
        ],
        temperature=0,
        response_format={"type": "json_object"},
    )
    result = json.loads(response.choices[0].message.content)
    return float(result["score"])