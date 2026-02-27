"""
Forgery Heatmap Visualization Module
Generates ELA-based heatmap overlays showing potential manipulation areas.
"""
import cv2
import numpy as np
from PIL import Image
import io
import base64
import os


def generate_heatmap(image: np.ndarray, save_path: str = None) -> dict:
    """
    Generate an ELA-based forgery heatmap.

    Color coding:
    - Green: Clean areas (low error)
    - Yellow: Mildly suspicious
    - Red: Potentially tampered (high error)

    Returns:
        dict with base64-encoded heatmap image and analysis.
    """
    results = {
        "heatmap_base64": None,
        "heatmap_path": None,
        "hot_spots": 0,
        "max_error_level": 0.0,
        "details": [],
    }

    try:
        # Convert to PIL for JPEG resave
        pil_img = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))

        # Resave at 90% quality
        buffer = io.BytesIO()
        pil_img.save(buffer, format="JPEG", quality=90)
        buffer.seek(0)
        resaved = Image.open(buffer)

        # Compute error levels
        original_arr = np.array(pil_img).astype(np.float64)
        resaved_arr = np.array(resaved).astype(np.float64)
        diff = np.abs(original_arr - resaved_arr)

        # Amplify differences for visibility
        diff_amplified = np.clip(diff * 15, 0, 255).astype(np.uint8)

        # Convert to grayscale error map
        if len(diff_amplified.shape) == 3:
            error_map = np.mean(diff_amplified, axis=2).astype(np.uint8)
        else:
            error_map = diff_amplified

        # Apply colormap for heatmap visualization
        heatmap = cv2.applyColorMap(error_map, cv2.COLORMAP_JET)

        # Blend heatmap with original image
        original_bgr = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
        if original_bgr.shape[:2] != heatmap.shape[:2]:
            heatmap = cv2.resize(heatmap, (original_bgr.shape[1], original_bgr.shape[0]))

        blended = cv2.addWeighted(original_bgr, 0.5, heatmap, 0.5, 0)

        # Add legend
        blended = _add_legend(blended)

        # Convert to base64
        _, buffer = cv2.imencode(".png", blended)
        heatmap_b64 = base64.b64encode(buffer).decode("utf-8")
        results["heatmap_base64"] = heatmap_b64

        # Save to file if path provided
        if save_path:
            cv2.imwrite(save_path, blended)
            results["heatmap_path"] = save_path

        # Statistics
        max_error = float(np.max(error_map))
        mean_error = float(np.mean(error_map))
        results["max_error_level"] = round(max_error, 2)

        # Count hot spots (high error regions)
        threshold = max(50, mean_error + 2 * float(np.std(error_map)))
        hot_mask = error_map > threshold
        hot_ratio = float(np.sum(hot_mask)) / error_map.size
        results["hot_spots"] = round(hot_ratio * 100, 2)

        if hot_ratio < 0.05:
            results["details"].append("Heatmap shows minimal suspicious areas — image appears clean.")
        elif hot_ratio < 0.15:
            results["details"].append("Heatmap shows some areas of interest — minor inconsistencies detected.")
        else:
            results["details"].append("Heatmap reveals significant areas of concern — potential manipulation detected.")

    except Exception as e:
        results["details"].append(f"Heatmap generation error: {str(e)}")

    return results


def _add_legend(image: np.ndarray) -> np.ndarray:
    """Add a color legend to the heatmap image."""
    h, w = image.shape[:2]

    legend_height = 40
    legend = np.zeros((legend_height, w, 3), dtype=np.uint8)

    # Gradient bar
    bar_start = int(w * 0.1)
    bar_end = int(w * 0.9)
    bar_width = bar_end - bar_start

    for i in range(bar_width):
        val = int(255 * i / bar_width)
        color_strip = np.array([[val]], dtype=np.uint8)
        color_mapped = cv2.applyColorMap(color_strip, cv2.COLORMAP_JET)
        legend[8:28, bar_start + i] = color_mapped[0, 0]

    # Labels
    cv2.putText(legend, "Clean", (bar_start - 5, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
    cv2.putText(legend, "Tampered", (bar_end - 60, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)

    # Combine
    result = np.vstack([image, legend])
    return result
