from signals.llm_classifier import run_llm_classifier
from signals.stylometric import run_stylometric_heuristics

def combine_signals(llm_score: float, style_score: float) -> float:
    return 0.6 * llm_score + 0.4 * style_score


def score_to_label(score: float) -> str:
    if score >= 0.7:
        return "AI-generated"
    if score <= 0.3:
        return "Human-authored"
    return "Origin unclear"


text = "Artificial intelligence represents a transformative paradigm shift in modern society. It is important to note that while the benefits of AI are numerous, it is equally essential to consider the ethical implications. Furthermore, stakeholders across various sectors must collaborate to ensure responsible deployment."

llm_score = run_llm_classifier(text)
style_score = run_stylometric_heuristics(text)

combined = round(combine_signals(llm_score, style_score), 4)
label = score_to_label(combined)

print(llm_score, style_score, combined) 
print(label) 