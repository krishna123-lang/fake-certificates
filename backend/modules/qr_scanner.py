"""
QR Code / Barcode Scanner Module
Uses pyzbar and OpenCV to detect, decode, and verify QR/barcodes.
"""
import cv2
import numpy as np
import json
import os

try:
    from pyzbar.pyzbar import decode as pyzbar_decode
    from pyzbar.pyzbar import ZBarSymbol
    PYZBAR_AVAILABLE = True
except ImportError:
    PYZBAR_AVAILABLE = False


def scan_qr_barcodes(image: np.ndarray) -> dict:
    """
    Scan and decode QR codes and barcodes from the certificate.

    Returns:
        dict with decoded data and verification results.
    """
    results = {
        "codes_found": 0,
        "decoded_data": [],
        "verification_status": "not_found",
        "university_match": None,
        "details": [],
    }

    if not PYZBAR_AVAILABLE:
        results["details"].append("pyzbar library not available — QR scanning disabled.")
        return results

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image

    # Try multiple preprocessing approaches for better detection
    images_to_scan = [
        image,
        gray,
        cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1],
        cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2),
    ]

    all_decoded = []
    seen_data = set()

    for img in images_to_scan:
        try:
            codes = pyzbar_decode(img)
            for code in codes:
                data = code.data.decode("utf-8", errors="replace")
                if data not in seen_data:
                    seen_data.add(data)
                    all_decoded.append({
                        "data": data,
                        "type": code.type,
                        "rect": {
                            "x": int(code.rect.left),
                            "y": int(code.rect.top),
                            "width": int(code.rect.width),
                            "height": int(code.rect.height),
                        },
                    })
        except Exception:
            continue

    results["codes_found"] = len(all_decoded)
    results["decoded_data"] = all_decoded

    if all_decoded:
        results["details"].append(f"Found {len(all_decoded)} QR/barcode(s) in the certificate.")

        # Verify decoded data against university database
        verification = _verify_against_db(all_decoded)
        results["verification_status"] = verification["status"]
        results["university_match"] = verification["university"]
        results["details"].extend(verification["details"])
    else:
        results["details"].append("No QR codes or barcodes found in the certificate.")

    return results


def _verify_against_db(decoded_data: list) -> dict:
    """Verify decoded QR/barcode data against the university database."""
    result = {
        "status": "unverified",
        "university": None,
        "details": [],
    }

    db_path = os.path.join(os.path.dirname(__file__), "..", "data", "university_db.json")
    try:
        with open(db_path, "r") as f:
            db = json.load(f)
    except Exception:
        result["details"].append("Could not load university database for verification.")
        return result

    for code_info in decoded_data:
        data = code_info["data"].lower()

        for uni in db["universities"]:
            qr_pattern = uni.get("qr_pattern", "").lower()
            domain = uni.get("domain", "").lower()

            if qr_pattern and qr_pattern in data:
                result["status"] = "verified"
                result["university"] = uni["name"]
                result["details"].append(
                    f"QR code URL matches {uni['name']} verification pattern."
                )
                return result
            elif domain and domain in data:
                result["status"] = "partial_match"
                result["university"] = uni["name"]
                result["details"].append(
                    f"QR code contains {uni['name']} domain — partial match."
                )
                return result

        # Check if it's a valid URL
        if data.startswith("http://") or data.startswith("https://"):
            result["status"] = "url_found"
            result["details"].append(f"QR code contains URL: {code_info['data']}")
        else:
            result["details"].append(f"QR code data: {code_info['data'][:100]}")

    return result


def compute_qr_score(qr_result: dict) -> float:
    """Compute verification score from QR/barcode analysis."""
    score = 50.0

    codes_found = qr_result.get("codes_found", 0)
    status = qr_result.get("verification_status", "not_found")

    if codes_found == 0:
        # No QR code — many real certificates don't have QR codes
        score = 60.0
    elif status == "verified":
        score = 98.0
    elif status == "partial_match":
        score = 85.0
    elif status == "url_found":
        # Having a QR code with a valid URL is a strong authenticity signal
        score = 80.0
    else:
        # QR found with non-URL data (still a positive signal)
        score = 70.0

    return max(0, min(100, score))
