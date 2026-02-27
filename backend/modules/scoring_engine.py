"""
Confidence Scoring Engine
Aggregates scores from all analysis modules into a final verdict.
"""
from config import SCORING_WEIGHTS, VERDICT_REAL_THRESHOLD, VERDICT_SUSPICIOUS_THRESHOLD


def compute_final_score(module_scores: dict) -> dict:
    """
    Compute the final confidence score from all module scores.

    Args:
        module_scores: dict mapping module name to score (0-100).
            Keys: ocr, logo, font, tampering, layout, qr_barcode, metadata

    Returns:
        dict with final_score, verdict, breakdown, and explanation.
    """
    weighted_scores = {}
    total_weight = 0
    weighted_sum = 0

    for module, weight in SCORING_WEIGHTS.items():
        score = module_scores.get(module, 50.0)  # Default 50 if module didn't run
        weighted_scores[module] = {
            "raw_score": round(score, 2),
            "weight": weight,
            "weighted_score": round(score * weight, 2),
        }
        weighted_sum += score * weight
        total_weight += weight

    # Normalize
    final_score = round(weighted_sum / total_weight, 2) if total_weight > 0 else 50.0

    # Determine verdict
    if final_score >= VERDICT_REAL_THRESHOLD:
        verdict = "REAL"
        verdict_color = "green"
        explanation = "The certificate shows strong indicators of authenticity across multiple analysis dimensions."
    elif final_score >= VERDICT_SUSPICIOUS_THRESHOLD:
        verdict = "SUSPICIOUS"
        verdict_color = "orange"
        explanation = "The certificate shows mixed signals. Some indicators suggest authenticity while others raise concerns."
    else:
        verdict = "FAKE"
        verdict_color = "red"
        explanation = "The certificate shows multiple indicators of potential forgery or manipulation."

    # Identify strengths and weaknesses
    strengths = []
    weaknesses = []

    for module, info in weighted_scores.items():
        module_label = module.replace("_", " ").title()
        if info["raw_score"] >= 75:
            strengths.append(f"{module_label}: {info['raw_score']}%")
        elif info["raw_score"] < 50:
            weaknesses.append(f"{module_label}: {info['raw_score']}%")

    return {
        "final_score": final_score,
        "verdict": verdict,
        "verdict_color": verdict_color,
        "explanation": explanation,
        "breakdown": weighted_scores,
        "strengths": strengths,
        "weaknesses": weaknesses,
    }
