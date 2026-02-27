"""
Image Tampering Detection Module
Uses Error Level Analysis (ELA) and noise analysis to detect manipulation.
"""
import cv2
import numpy as np
from PIL import Image
import io
import tempfile
import os


def detect_tampering(image: np.ndarray) -> dict:
    """
    Detect image tampering using multiple forensic techniques.

    Returns:
        dict with tampering analysis results.
    """
    results = {
        "ela_score": 0.0,
        "noise_score": 0.0,
        "clone_detection_score": 0.0,
        "overall_tampering_score": 0.0,
        "suspicious_regions": 0,
        "details": [],
    }

    # 1. Error Level Analysis
    ela_result = _error_level_analysis(image)
    results["ela_score"] = ela_result["score"]
    results["suspicious_regions"] = ela_result["suspicious_regions"]
    results["details"].extend(ela_result["details"])

    # 2. Noise Analysis
    noise_result = _noise_analysis(image)
    results["noise_score"] = noise_result["score"]
    results["details"].extend(noise_result["details"])

    # 3. Clone/Copy-Move Detection
    clone_result = _clone_detection(image)
    results["clone_detection_score"] = clone_result["score"]
    results["details"].extend(clone_result["details"])

    # Overall score (higher = more likely authentic)
    overall = (
        results["ela_score"] * 0.4
        + results["noise_score"] * 0.3
        + results["clone_detection_score"] * 0.3
    )
    results["overall_tampering_score"] = round(overall, 2)

    return results


def _error_level_analysis(image: np.ndarray, quality: int = 90) -> dict:
    """
    Perform Error Level Analysis (ELA).
    Resaves the image at a known quality and compares differences.
    Tampered regions show higher error levels.
    """
    result = {"score": 70.0, "suspicious_regions": 0, "details": []}

    try:
        # Convert to PIL Image
        pil_img = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))

        # Save at known quality
        buffer = io.BytesIO()
        pil_img.save(buffer, format="JPEG", quality=quality)
        buffer.seek(0)
        resaved = Image.open(buffer)

        # Compute difference
        original_arr = np.array(pil_img).astype(np.float64)
        resaved_arr = np.array(resaved).astype(np.float64)

        diff = np.abs(original_arr - resaved_arr)
        diff_gray = np.mean(diff, axis=2) if len(diff.shape) == 3 else diff

        # Analyze error levels
        mean_error = float(np.mean(diff_gray))
        max_error = float(np.max(diff_gray))
        std_error = float(np.std(diff_gray))

        # Count suspicious regions (high error areas)
        threshold = mean_error + 2 * std_error
        suspicious_mask = diff_gray > threshold
        suspicious_ratio = float(np.sum(suspicious_mask)) / diff_gray.size

        result["suspicious_regions"] = int(suspicious_ratio * 100)

        if suspicious_ratio < 0.05:
            result["score"] = 85.0
            result["details"].append("ELA shows uniform compression — minimal tampering evidence.")
        elif suspicious_ratio < 0.15:
            result["score"] = 60.0
            result["details"].append("ELA shows some areas with different compression levels.")
        else:
            result["score"] = 30.0
            result["details"].append("ELA reveals significant compression inconsistencies — possible tampering.")

    except Exception as e:
        result["details"].append(f"ELA analysis could not be completed: {str(e)}")

    return result


def _noise_analysis(image: np.ndarray) -> dict:
    """
    Analyze noise patterns across the image.
    Tampered regions often have different noise characteristics.
    """
    result = {"score": 70.0, "details": []}

    try:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image

        # Split image into blocks and analyze noise variance
        h, w = gray.shape
        block_size = max(32, min(h, w) // 8)
        noise_levels = []

        for y in range(0, h - block_size, block_size):
            for x in range(0, w - block_size, block_size):
                block = gray[y:y + block_size, x:x + block_size].astype(np.float64)
                # High-pass filter to isolate noise
                denoised = cv2.GaussianBlur(block, (5, 5), 0)
                noise = block - denoised
                noise_levels.append(float(np.std(noise)))

        if noise_levels:
            noise_var = float(np.var(noise_levels))
            noise_mean = float(np.mean(noise_levels))

            # Uniform noise suggests authentic image
            cv_noise = noise_var / (noise_mean + 1e-5)

            if cv_noise < 0.5:
                result["score"] = 85.0
                result["details"].append("Noise pattern is uniform across the image.")
            elif cv_noise < 1.5:
                result["score"] = 65.0
                result["details"].append("Some noise variation detected across regions.")
            else:
                result["score"] = 35.0
                result["details"].append("Significant noise inconsistency — regions may have different origins.")

    except Exception as e:
        result["details"].append(f"Noise analysis error: {str(e)}")

    return result


def _clone_detection(image: np.ndarray) -> dict:
    """
    Simple clone/copy-move detection using ORB features.
    Detects if parts of the image were copied from other parts.
    """
    result = {"score": 80.0, "details": []}

    try:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image

        # ORB feature detection
        orb = cv2.ORB_create(nfeatures=500)
        keypoints, descriptors = orb.detectAndCompute(gray, None)

        if descriptors is not None and len(descriptors) > 10:
            # Match features with themselves (looking for clones)
            bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
            matches = bf.knnMatch(descriptors, descriptors, k=2)

            clone_matches = 0
            for m_list in matches:
                if len(m_list) >= 2:
                    m, n = m_list[0], m_list[1]
                    # Skip self-matches, check spatial distance
                    if m.queryIdx != m.trainIdx:
                        pt1 = keypoints[m.queryIdx].pt
                        pt2 = keypoints[m.trainIdx].pt
                        dist = np.sqrt((pt1[0] - pt2[0]) ** 2 + (pt1[1] - pt2[1]) ** 2)
                        # Similar features far apart might indicate copy-move
                        if dist > 50 and m.distance < 30:
                            clone_matches += 1

            clone_ratio = clone_matches / len(matches) if matches else 0

            if clone_ratio < 0.05:
                result["score"] = 85.0
                result["details"].append("No significant copy-move patterns detected.")
            elif clone_ratio < 0.15:
                result["score"] = 55.0
                result["details"].append("Some similar regions detected — could indicate copy-move editing.")
            else:
                result["score"] = 30.0
                result["details"].append("Multiple copy-move patterns detected — likely manipulated.")
        else:
            result["details"].append("Insufficient features for clone detection.")

    except Exception as e:
        result["details"].append(f"Clone detection error: {str(e)}")

    return result


def compute_tampering_score(tamper_result: dict) -> float:
    """Return the overall tampering score (higher = more authentic)."""
    return tamper_result.get("overall_tampering_score", 50.0)
