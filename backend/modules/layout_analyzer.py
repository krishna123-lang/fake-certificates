"""
Layout & Formatting Analysis Module
Analyzes text alignment, spacing, margins, and structural consistency.
"""
import cv2
import numpy as np


def analyze_layout(image: np.ndarray) -> dict:
    """
    Analyze the layout consistency of the certificate.

    Returns:
        dict with layout analysis results.
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
    h, w = gray.shape[:2]

    results = {
        "margin_consistency": 0.0,
        "alignment_score": 0.0,
        "structural_score": 0.0,
        "overall_layout_score": 0.0,
        "details": [],
    }

    # 1. Margin analysis
    margin_result = _analyze_margins(gray, h, w)
    results["margin_consistency"] = margin_result["score"]
    results["details"].extend(margin_result["details"])

    # 2. Text alignment analysis
    alignment_result = _analyze_alignment(gray, h, w)
    results["alignment_score"] = alignment_result["score"]
    results["details"].extend(alignment_result["details"])

    # 3. Structural consistency
    structural_result = _analyze_structure(gray, h, w)
    results["structural_score"] = structural_result["score"]
    results["details"].extend(structural_result["details"])

    # Overall
    overall = (
        results["margin_consistency"] * 0.3
        + results["alignment_score"] * 0.4
        + results["structural_score"] * 0.3
    )
    results["overall_layout_score"] = round(overall, 2)

    return results


def _analyze_margins(gray: np.ndarray, h: int, w: int) -> dict:
    """Check margin consistency around the certificate."""
    result = {"score": 70.0, "details": []}

    binary = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 11, 2
    )

    # Compute margin sizes
    v_proj = np.sum(binary, axis=0)
    h_proj = np.sum(binary, axis=1)

    threshold = np.max(v_proj) * 0.05

    # Left margin
    left_margin = 0
    for i, val in enumerate(v_proj):
        if val > threshold:
            left_margin = i
            break

    # Right margin
    right_margin = 0
    for i in range(len(v_proj) - 1, -1, -1):
        if v_proj[i] > threshold:
            right_margin = w - i
            break

    # Top margin
    top_margin = 0
    for i, val in enumerate(h_proj):
        if val > threshold:
            top_margin = i
            break

    # Bottom margin
    bottom_margin = 0
    for i in range(len(h_proj) - 1, -1, -1):
        if h_proj[i] > threshold:
            bottom_margin = h - i
            break

    margins = [left_margin, right_margin, top_margin, bottom_margin]
    margin_ratio_lr = abs(left_margin - right_margin) / (w + 1e-5)
    margin_ratio_tb = abs(top_margin - bottom_margin) / (h + 1e-5)

    if margin_ratio_lr < 0.05 and margin_ratio_tb < 0.1:
        result["score"] = 90.0
        result["details"].append("Margins are well-balanced and symmetric.")
    elif margin_ratio_lr < 0.15:
        result["score"] = 70.0
        result["details"].append("Margins are reasonably balanced.")
    else:
        result["score"] = 40.0
        result["details"].append("Margins show significant asymmetry — possible editing.")

    return result


def _analyze_alignment(gray: np.ndarray, h: int, w: int) -> dict:
    """Analyze text block alignment (center, left, right)."""
    result = {"score": 70.0, "details": []}

    binary = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 11, 2
    )

    # Find text line bounding boxes
    h_proj = np.sum(binary, axis=1)
    threshold = np.max(h_proj) * 0.1
    lines = []
    in_line = False
    start = 0

    for i, val in enumerate(h_proj):
        if val > threshold and not in_line:
            in_line = True
            start = i
        elif val <= threshold and in_line:
            in_line = False
            lines.append((start, i))

    if len(lines) < 3:
        result["details"].append("Too few text lines for alignment analysis.")
        return result

    # For each line, find left and right text boundaries
    centers = []
    for y1, y2 in lines:
        row_slice = binary[y1:y2, :]
        v_proj = np.sum(row_slice, axis=0)
        thresh_v = np.max(v_proj) * 0.1

        left = 0
        right = w
        for i, val in enumerate(v_proj):
            if val > thresh_v:
                left = i
                break
        for i in range(len(v_proj) - 1, -1, -1):
            if v_proj[i] > thresh_v:
                right = i
                break

        center = (left + right) / 2
        centers.append(center)

    if centers:
        center_var = float(np.var(centers)) / (w * w) * 10000
        if center_var < 50:
            result["score"] = 90.0
            result["details"].append("Text alignment is very consistent (likely centered).")
        elif center_var < 200:
            result["score"] = 70.0
            result["details"].append("Text alignment is moderately consistent.")
        else:
            result["score"] = 40.0
            result["details"].append("Text alignment is inconsistent — elements may have been moved.")

    return result


def _analyze_structure(gray: np.ndarray, h: int, w: int) -> dict:
    """Analyze overall structural patterns of the certificate."""
    result = {"score": 70.0, "details": []}

    # Check for borders/frames
    edge = cv2.Canny(gray, 50, 150)

    # Check top and bottom strips for border presence
    top_strip = edge[:int(h * 0.05), :]
    bottom_strip = edge[int(h * 0.95):, :]
    left_strip = edge[:, :int(w * 0.05)]
    right_strip = edge[:, int(w * 0.95):]

    border_scores = [
        float(np.mean(top_strip)),
        float(np.mean(bottom_strip)),
        float(np.mean(left_strip)),
        float(np.mean(right_strip)),
    ]

    has_border = sum(1 for s in border_scores if s > 5) >= 2

    if has_border:
        result["score"] = 85.0
        result["details"].append("Certificate has a visible border/frame — common in authentic certificates.")
    else:
        result["score"] = 60.0
        result["details"].append("No significant border detected.")

    return result


def compute_layout_score(layout_result: dict) -> float:
    """Return the overall layout score."""
    return layout_result.get("overall_layout_score", 50.0)
