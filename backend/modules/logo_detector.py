"""
Logo Detection & Comparison Module
Detects logo regions in certificates and compares with known patterns.
Uses contour detection and structural similarity (SSIM).
"""
import cv2
import numpy as np
from skimage.metrics import structural_similarity as ssim


def detect_logos(image: np.ndarray) -> dict:
    """
    Detect potential logo regions in the certificate image.

    Returns:
        dict with keys:
        - logos_found: number of potential logos detected
        - logo_regions: list of bounding boxes
        - analysis: description of findings
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
    h, w = gray.shape[:2]

    # Apply adaptive thresholding to find distinct regions
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    thresh = cv2.adaptiveThreshold(
        blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 11, 2
    )

    # Find contours
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    logo_regions = []
    min_area = (h * w) * 0.005  # At least 0.5% of image
    max_area = (h * w) * 0.25   # At most 25% of image

    for contour in contours:
        area = cv2.contourArea(contour)
        if min_area < area < max_area:
            x, y, cw, ch = cv2.boundingRect(contour)
            aspect_ratio = cw / ch if ch > 0 else 0

            # Logos are typically roughly square or slightly rectangular
            if 0.3 < aspect_ratio < 3.0:
                # Check if the region has enough detail (not just a text block)
                roi = gray[y:y + ch, x:x + cw]
                edge_density = cv2.Canny(roi, 50, 150).mean()

                if edge_density > 10:  # Has meaningful edges
                    logo_regions.append({
                        "bbox": [int(x), int(y), int(cw), int(ch)],
                        "area": int(area),
                        "aspect_ratio": round(aspect_ratio, 2),
                        "edge_density": round(float(edge_density), 2),
                    })

    # Sort by area descending, take top 5
    logo_regions.sort(key=lambda r: r["area"], reverse=True)
    logo_regions = logo_regions[:5]

    analysis = _analyze_logo_quality(logo_regions, h, w)

    return {
        "logos_found": len(logo_regions),
        "logo_regions": logo_regions,
        "analysis": analysis,
    }


def _analyze_logo_quality(logo_regions: list, img_h: int, img_w: int) -> dict:
    """Analyze detected logos for authenticity indicators."""
    analysis = {
        "has_logo": len(logo_regions) > 0,
        "logo_position_valid": False,
        "logo_size_appropriate": False,
        "details": [],
    }

    if not logo_regions:
        analysis["details"].append("No logo-like region detected in the certificate.")
        return analysis

    # Check if the main logo is in a typical position (top area of certificate)
    main_logo = logo_regions[0]
    bbox = main_logo["bbox"]
    logo_center_y = (bbox[1] + bbox[3] / 2) / img_h

    if logo_center_y < 0.4:
        analysis["logo_position_valid"] = True
        analysis["details"].append("Main logo is in expected top region.")
    else:
        analysis["details"].append("Main logo position is unusual (not in top area).")

    # Check logo size
    logo_area_ratio = main_logo["area"] / (img_h * img_w)
    if 0.01 < logo_area_ratio < 0.15:
        analysis["logo_size_appropriate"] = True
        analysis["details"].append("Logo size is appropriate for a certificate.")
    else:
        analysis["details"].append(f"Logo size ratio ({logo_area_ratio:.3f}) is unusual.")

    return analysis


def compare_logos(logo_region: np.ndarray, reference_logo: np.ndarray) -> float:
    """
    Compare a detected logo region with a reference logo using SSIM.
    Returns similarity score 0-1.
    """
    # Resize both to same dimensions
    target_size = (100, 100)
    logo_resized = cv2.resize(logo_region, target_size)
    ref_resized = cv2.resize(reference_logo, target_size)

    # Convert to grayscale if needed
    if len(logo_resized.shape) == 3:
        logo_resized = cv2.cvtColor(logo_resized, cv2.COLOR_BGR2GRAY)
    if len(ref_resized.shape) == 3:
        ref_resized = cv2.cvtColor(ref_resized, cv2.COLOR_BGR2GRAY)

    score = ssim(logo_resized, ref_resized)
    return max(0, float(score))


def compute_logo_score(logo_result: dict) -> float:
    """Compute verification score based on logo detection analysis."""
    score = 50.0

    if not logo_result.get("logos_found"):
        score -= 20  # No logo is suspicious

    analysis = logo_result.get("analysis", {})

    if analysis.get("has_logo"):
        score += 15

    if analysis.get("logo_position_valid"):
        score += 15

    if analysis.get("logo_size_appropriate"):
        score += 10

    # Multiple logo-like regions can be normal (seals, watermarks)
    logos_found = logo_result.get("logos_found", 0)
    if 1 <= logos_found <= 3:
        score += 10
    elif logos_found > 5:
        score -= 5

    return max(0, min(100, score))
