import re
from collections import Counter


MODALITY_LABELS = (
    "Clinical Evidence",
    "Safety and Pharmacovigilance",
    "Quality and Manufacturing",
    "Labeling and Regulatory Information",
    "Product Specific and Administrative",
    "Other Regulatory Content",
)


KEYWORDS = {
    "Clinical Evidence": (
        "clinical trial", "efficacy", "endpoint", "study", "patient",
        "pharmacokinetic", "pharmacodynamic", "dose response",
    ),
    "Safety and Pharmacovigilance": (
        "adverse", "contraindication", "warning", "precaution", "pharmacovigilance",
        "side effect", "safety", "risk",
    ),
    "Quality and Manufacturing": (
        "manufacturing", "quality", "impurity", "sterility", "specification",
        "stability", "GMP", "process validation", "batch",
    ),
    "Labeling and Regulatory Information": (
        "indication", "dosage", "administration", "smPC", "label", "product information",
        "prescribing", "section",
    ),
    "Product Specific and Administrative": (
        "product specific guidance", "citizen petition", "marketing authorisation",
        "application", "submission", "administrative", "regulatory pathway",
    ),
}


def classify_text(text: str) -> dict:
    normalized = re.sub(r"\s+", " ", text.lower())
    scores: Counter[str] = Counter()
    for label, terms in KEYWORDS.items():
        scores[label] = sum(normalized.count(term.lower()) for term in terms)

    ranked = scores.most_common()
    top_label, top_score = ranked[0]
    if top_score == 0:
        top_label = "Other Regulatory Content"
        confidence = 0.0
    else:
        total = sum(scores.values())
        confidence = round(top_score / total, 4) if total else 0.0
    return {
        "label": top_label,
        "confidence": confidence,
        "scores": {label: scores[label] for label in MODALITY_LABELS if label in scores},
    }
