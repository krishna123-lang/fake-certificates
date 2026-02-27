"""
OCR Text Extraction Module
Uses EasyOCR to extract text from certificate images.
"""
import easyocr
import numpy as np
from PIL import Image

# Initialize reader (lazy load)
_reader = None


def _get_reader():
    global _reader
    if _reader is None:
        _reader = easyocr.Reader(["en"], gpu=False)
    return _reader


def extract_text(image: np.ndarray) -> dict:
    """
    Extract text from a certificate image using EasyOCR.

    Returns:
        dict with keys:
        - full_text: concatenated extracted text
        - regions: list of {text, confidence, bbox}
        - avg_confidence: average OCR confidence
        - detected_entities: extracted university name, degree, dates, etc.
    """
    reader = _get_reader()
    results = reader.readtext(image)

    regions = []
    full_text_parts = []

    for bbox, text, confidence in results:
        regions.append({
            "text": text,
            "confidence": round(float(confidence), 4),
            "bbox": [[int(p[0]), int(p[1])] for p in bbox],
        })
        full_text_parts.append(text)

    full_text = " ".join(full_text_parts)
    avg_confidence = (
        round(sum(r["confidence"] for r in regions) / len(regions), 4)
        if regions
        else 0.0
    )

    entities = _extract_entities(full_text)

    return {
        "full_text": full_text,
        "regions": regions,
        "avg_confidence": avg_confidence,
        "num_regions": len(regions),
        "detected_entities": entities,
    }


def _extract_entities(text: str) -> dict:
    """Extract key entities from OCR text."""
    import re
    import json
    import os

    entities = {
        "university_name": None,
        "degree": None,
        "dates": [],
        "student_name": None,
    }

    # Load university database
    db_path = os.path.join(os.path.dirname(__file__), "..", "data", "university_db.json")
    try:
        with open(db_path, "r") as f:
            db = json.load(f)

        text_lower = text.lower()
        for uni in db["universities"]:
            if uni["name"].lower() in text_lower:
                entities["university_name"] = uni["name"]
                break
            for alias in uni.get("aliases", []):
                if alias.lower() in text_lower:
                    entities["university_name"] = uni["name"]
                    break
            if entities["university_name"]:
                break
    except Exception:
        pass

    # Extract dates
    date_patterns = [
        r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",
        r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4}\b",
        r"\b\d{4}\b",
    ]
    for pattern in date_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        entities["dates"].extend(matches)

    # Extract degree
    degree_keywords = [
        "Bachelor of Science", "Bachelor of Arts", "Bachelor of Technology",
        "Bachelor of Engineering", "Bachelor of Commerce",
        "Master of Science", "Master of Arts", "Master of Technology",
        "Master of Engineering", "Master of Business Administration",
        "Doctor of Philosophy", "Ph.D", "PhD", "B.Tech", "M.Tech",
        "B.Sc", "M.Sc", "B.A", "M.A", "B.E", "M.E", "MBA", "B.Com",
    ]
    for deg in degree_keywords:
        if deg.lower() in text_lower:
            entities["degree"] = deg
            break

    return entities


def compute_ocr_score(ocr_result: dict) -> float:
    """
    Compute a verification score based on OCR analysis.
    Higher score = more likely to be authentic.
    """
    score = 50.0  # Base score

    # Good average confidence boosts score
    avg_conf = ocr_result.get("avg_confidence", 0)
    if avg_conf > 0.8:
        score += 20
    elif avg_conf > 0.6:
        score += 10
    elif avg_conf > 0.4:
        score += 5
    else:
        score -= 10

    # University detected
    entities = ocr_result.get("detected_entities", {})
    if entities.get("university_name"):
        score += 15

    # Degree detected
    if entities.get("degree"):
        score += 10

    # Dates present
    if entities.get("dates"):
        score += 5

    # Reasonable number of text regions (certificates usually have 10-50 regions)
    num_regions = ocr_result.get("num_regions", 0)
    if 5 <= num_regions <= 60:
        score += 5
    elif num_regions < 3:
        score -= 15

    return max(0, min(100, score))
