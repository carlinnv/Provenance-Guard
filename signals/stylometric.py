import re
import math
from collections import Counter



def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r'(?<=[.!?])\s+', text.strip()) if s.strip()]


def _words(text: str) -> list[str]:
    return re.findall(r'\b[a-z]+\b', text.lower())


def _sentence_length_uniformity(sentences: list[str]) -> float:
    """Low variance in sentence length is AI-like (score → 1.0)."""
    if len(sentences) < 2:
        return 0.5
    lengths = [len(s.split()) for s in sentences]
    mean = sum(lengths) / len(lengths)
    stddev = math.sqrt(sum((l - mean) ** 2 for l in lengths) / len(lengths))
    # stddev=0 → 1.0 (uniform, AI-like); stddev≥15 → 0.0 (varied, human-like)
    return max(0.0, 1.0 - stddev / 15.0)


def _vocabulary_variety(words: list[str]) -> float:
    """Low type-token ratio is AI-like (score → 1.0)."""
    if not words:
        return 0.5
    ttr = len(set(words)) / len(words)
    # TTR≈0.3 → 1.0 (repetitive, AI-like); TTR≈1.0 → 0.0 (diverse, human-like)
    return max(0.0, min(1.0, 1.0 - (ttr - 0.3) / 0.7))


def _avg_sentence_length(sentences: list[str]) -> float:
    """AI text clusters around 15-25 words per sentence (score → 1.0)."""
    if not sentences:
        return 0.5
    avg = sum(len(s.split()) for s in sentences) / len(sentences)
    # Peak score in the 15-25 word range; falls off toward 0 outside it
    if 15 <= avg <= 25:
        return 1.0
    if avg < 15:
        return max(0.0, avg / 15.0)
    return max(0.0, 1.0 - (avg - 25) / 20.0)


def _punctuation_uniformity(sentences: list[str]) -> float:
    """All sentences ending the same way is AI-like (score → 1.0)."""
    if len(sentences) < 2:
        return 0.5
    endings = [s[-1] for s in sentences if s]
    most_common_ratio = Counter(endings).most_common(1)[0][1] / len(endings)
    return most_common_ratio


def run_stylometric_heuristics(text: str) -> float:
    if len(text.split()) < 10:
        return 0.5  # insufficient data for reliable features

    sentences = _sentences(text)
    words = _words(text)

    scores = [
        _sentence_length_uniformity(sentences),
        _vocabulary_variety(words),
        _avg_sentence_length(sentences),
        _punctuation_uniformity(sentences),
    ]

    return round(sum(scores) / len(scores), 4)
