"""
File Metadata Analysis Module
Extracts and analyzes file metadata for suspicious indicators.
"""
import os
from datetime import datetime
from PIL import Image
from PIL.ExifTags import TAGS


def analyze_metadata(file_path: str, image: 'np.ndarray' = None) -> dict:
    """
    Extract and analyze file metadata for suspicious indicators.

    Returns:
        dict with metadata analysis results.
    """
    results = {
        "file_info": {},
        "exif_data": {},
        "suspicious_indicators": [],
        "editing_software_detected": False,
        "metadata_score": 50.0,
        "details": [],
    }

    ext = os.path.splitext(file_path)[1].lower()

    # 1. Basic file info
    try:
        stat = os.stat(file_path)
        results["file_info"] = {
            "size_bytes": stat.st_size,
            "size_kb": round(stat.st_size / 1024, 2),
            "created": datetime.fromtimestamp(stat.st_ctime).isoformat(),
            "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            "extension": ext,
        }
    except Exception as e:
        results["details"].append(f"Could not read file info: {str(e)}")

    # 2. Image EXIF analysis
    if ext in {".jpg", ".jpeg", ".png", ".tiff", ".bmp"}:
        _analyze_image_metadata(file_path, results)

    # 3. PDF metadata analysis
    elif ext == ".pdf":
        _analyze_pdf_metadata(file_path, results)

    # Compute metadata score
    results["metadata_score"] = _compute_metadata_score(results)

    return results


def _analyze_image_metadata(file_path: str, results: dict):
    """Extract and analyze image EXIF data."""
    try:
        img = Image.open(file_path)
        exif_data = img._getexif()

        if exif_data:
            parsed_exif = {}
            for tag_id, value in exif_data.items():
                tag_name = TAGS.get(tag_id, str(tag_id))
                try:
                    parsed_exif[tag_name] = str(value)[:200]  # Truncate long values
                except Exception:
                    pass

            results["exif_data"] = parsed_exif

            # Check for suspicious software
            suspicious_software = [
                "photoshop", "gimp", "paint", "canva", "pixlr",
                "affinity", "corel", "inkscape", "illustrator",
            ]
            software = parsed_exif.get("Software", "").lower()
            if any(sw in software for sw in suspicious_software):
                results["editing_software_detected"] = True
                results["suspicious_indicators"].append(
                    f"Image editing software detected: {parsed_exif.get('Software', 'Unknown')}"
                )
                results["details"].append(
                    f"⚠ Created/modified with editing software: {parsed_exif.get('Software', 'Unknown')}"
                )

            # Check for camera info (certificates shouldn't be photos typically)
            if parsed_exif.get("Make") or parsed_exif.get("Model"):
                results["details"].append(
                    f"Camera info found: {parsed_exif.get('Make', '')} {parsed_exif.get('Model', '')} — this is a photograph."
                )

            results["details"].append(f"EXIF data contains {len(parsed_exif)} fields.")
        else:
            results["details"].append("No EXIF data found in the image.")

    except Exception as e:
        results["details"].append(f"Could not read image metadata: {str(e)}")


def _analyze_pdf_metadata(file_path: str, results: dict):
    """Extract and analyze PDF metadata."""
    try:
        import fitz  # PyMuPDF

        doc = fitz.open(file_path)
        metadata = doc.metadata

        if metadata:
            results["exif_data"] = {k: v for k, v in metadata.items() if v}

            # Check producer/creator
            producer = (metadata.get("producer", "") or "").lower()
            creator = (metadata.get("creator", "") or "").lower()

            suspicious_creators = [
                "photoshop", "gimp", "canva", "word", "libreoffice",
                "openoffice", "wps", "google docs",
            ]

            combined = f"{producer} {creator}"
            for sw in suspicious_creators:
                if sw in combined:
                    results["editing_software_detected"] = True
                    results["suspicious_indicators"].append(
                        f"PDF created with: {metadata.get('creator', '')} / {metadata.get('producer', '')}"
                    )
                    results["details"].append(
                        f"⚠ PDF created with consumer software: {metadata.get('creator', 'Unknown')}"
                    )
                    break

            # Check dates
            creation_date = metadata.get("creationDate", "")
            mod_date = metadata.get("modDate", "")

            if creation_date and mod_date and creation_date != mod_date:
                results["details"].append("PDF was modified after creation.")
                results["suspicious_indicators"].append("Modification date differs from creation date.")

            results["details"].append(f"PDF metadata: {len([v for v in metadata.values() if v])} fields present.")

        doc.close()

    except ImportError:
        results["details"].append("PyMuPDF not available for PDF metadata analysis.")
    except Exception as e:
        results["details"].append(f"PDF metadata error: {str(e)}")


def _compute_metadata_score(results: dict) -> float:
    """Compute metadata analysis score."""
    score = 75.0  # Base — missing metadata is neutral, not suspicious

    if results.get("editing_software_detected"):
        score -= 15

    suspicious_count = len(results.get("suspicious_indicators", []))
    score -= suspicious_count * 3

    # Having EXIF/metadata is a slight positive
    if results.get("exif_data"):
        score += 5

    return max(0, min(100, score))


def compute_metadata_score(metadata_result: dict) -> float:
    """Return the metadata score."""
    return metadata_result.get("metadata_score", 50.0)
