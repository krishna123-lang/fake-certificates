"""
Font Consistency Analysis Module
Analyzes font uniformity across the certificate to detect inconsistencies.
"""
import cv2
import numpy as np


def analyze_fonts(image: np.ndarray, ocr_regions: list = None) -> dict:
    """
    Analyze font consistency across the certificate.

    Uses OCR region confidence variance and character spacing
    analysis to detect inconsistent fonts (a sign of tampering).

    Returns:
        dict with analysis results and scoring details.
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
    h, w = gray.shape[:2]

    results = {
        "confidence_variance": 0.0,
        "spacing_consistency": 0.0,
        "stroke_width_variance": 0.0,
        "font_consistency_score": 0.0,
        "details": [],
    }

    # 1. Analyze OCR confidence variance
    if ocr_regions and len(ocr_regions) > 2:
        confidences = [r["confidence"] for r in ocr_regions]
        conf_var = float(np.var(confidences))
        conf_mean = float(np.mean(confidences))
        results["confidence_variance"] = round(conf_var, 4)

        if conf_var < 0.03:
            results["details"].append("Font rendering is highly consistent (low OCR variance).")
        elif conf_var < 0.08:
            results["details"].append("Font rendering shows moderate consistency.")
        else:
            results["details"].append("Font rendering shows high variance — possible multiple fonts or editing.")
    else:
        results["details"].append("Insufficient OCR regions for font analysis.")

    # 2. Analyze stroke width consistency using morphological operations
    stroke_analysis = _analyze_stroke_width(gray)
    results["stroke_width_variance"] = stroke_analysis["variance"]
    results["details"].extend(stroke_analysis["details"])

    # 3. Analyze character spacing
    spacing_analysis = _analyze_spacing(gray)
    results["spacing_consistency"] = spacing_analysis["consistency"]
    results["details"].extend(spacing_analysis["details"])

    # Compute overall font consistency score
    font_score = _compute_font_consistency(results)
    results["font_consistency_score"] = font_score

    return results


def _analyze_stroke_width(gray: np.ndarray) -> dict:
    """Analyze stroke width consistency of text in the image."""
    result = {"variance": 0.0, "details": []}

    # Edge detection
    edges = cv2.Canny(gray, 50, 150)

    # Distance transform to estimate stroke widths
    binary = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 11, 2
    )
    dist = cv2.distanceTransform(binary, cv2.DIST_L2, 5)

    # Get stroke widths at text pixels
    stroke_widths = dist[dist > 0]

    if len(stroke_widths) > 100:
        variance = float(np.var(stroke_widths))
        result["variance"] = round(variance, 4)

        if variance < 2.0:
            result["details"].append("Stroke widths are very consistent — uniform font usage.")
        elif variance < 5.0:
            result["details"].append("Stroke widths show moderate variation.")
        else:
            result["details"].append("High stroke width variation — possible mixed fonts or editing.")
    else:
        result["details"].append("Insufficient text detected for stroke analysis.")

    return result


def _analyze_spacing(gray: np.ndarray) -> dict:
    """Analyze line and character spacing consistency."""
    result = {"consistency": 0.0, "details": []}

    # Horizontal projection for line spacing
    binary = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 11, 2
    )
    h_proj = np.sum(binary, axis=1)

    # Find text lines (rows with significant ink)
    threshold = np.max(h_proj) * 0.1
    text_lines = []
    in_line = False
    line_start = 0

    for i, val in enumerate(h_proj):
        if val > threshold and not in_line:
            in_line = True
            line_start = i
        elif val <= threshold and in_line:
            in_line = False
            text_lines.append((line_start, i))

    if len(text_lines) > 2:
        # Calculate line spacings
        spacings = []
        for i in range(1, len(text_lines)):
            gap = text_lines[i][0] - text_lines[i - 1][1]
            spacings.append(gap)

        if spacings:
            spacing_var = float(np.var(spacings))
            spacing_mean = float(np.mean(spacings))
            consistency = max(0, 1 - (spacing_var / (spacing_mean + 1e-5)))
            result["consistency"] = round(consistency, 4)

            if consistency > 0.8:
                result["details"].append("Line spacing is very consistent.")
            elif consistency > 0.5:
                result["details"].append("Line spacing shows some variation.")
            else:
                result["details"].append("Line spacing is inconsistent — possible layout tampering.")
    else:
        result["details"].append("Too few text lines for spacing analysis.")
        result["consistency"] = 0.5

    return result


def _compute_font_consistency(results: dict) -> float:
    """Compute overall font consistency score."""
    score = 75.0  # Base — most real certificates should start high

    # OCR confidence variance (relaxed for scanned/photographed docs)
    conf_var = results.get("confidence_variance", 0)
    if conf_var < 0.03:
        score += 15
    elif conf_var < 0.08:
        score += 5
    else:
        score -= 5

    # Stroke width (scanned docs naturally have more variance)
    stroke_var = results.get("stroke_width_variance", 0)
    if stroke_var < 2.0:
        score += 10
    elif stroke_var > 5.0:
        score -= 5

    # Spacing (softer penalty)
    spacing = results.get("spacing_consistency", 0.5)
    score += (spacing - 0.5) * 10

    return max(0, min(100, score))


def compute_font_score(font_result: dict) -> float:
    """Return the font consistency score."""
    return font_result.get("font_consistency_score", 50.0)
