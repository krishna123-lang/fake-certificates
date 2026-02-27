"""
Digital Signature Verification Module
Checks for digital signatures in PDF files.
"""
import os


def verify_signature(file_path: str) -> dict:
    """
    Check for digital signatures in PDF files.

    Returns:
        dict with signature verification results.
    """
    results = {
        "has_signature": False,
        "signature_valid": None,
        "signature_details": {},
        "details": [],
    }

    ext = os.path.splitext(file_path)[1].lower()

    if ext != ".pdf":
        results["details"].append("Digital signature check is only available for PDF files.")
        return results

    try:
        import fitz  # PyMuPDF

        doc = fitz.open(file_path)

        # Check for signature fields in PDF
        has_sig = False
        sig_count = 0

        for page_num in range(len(doc)):
            page = doc[page_num]

            # Check for signature widgets
            widgets = page.widgets()
            if widgets:
                for widget in widgets:
                    if widget.field_type == fitz.PDF_WIDGET_TYPE_SIGNATURE:
                        has_sig = True
                        sig_count += 1

            # Check for signature-related annotations
            annots = page.annots()
            if annots:
                for annot in annots:
                    if annot.type[1] == "Widget":
                        has_sig = True

        # Also check the PDF trailer for signature references
        try:
            xref_len = doc.xref_length()
            for i in range(1, xref_len):
                obj_str = doc.xref_object(i)
                if "/Type /Sig" in obj_str or "/ByteRange" in obj_str:
                    has_sig = True
                    sig_count += 1
                    break
        except Exception:
            pass

        doc.close()

        results["has_signature"] = has_sig
        results["signature_details"]["count"] = sig_count

        if has_sig:
            results["signature_valid"] = "present"
            results["details"].append(
                f"PDF contains {sig_count} digital signature field(s) — indicates authenticity measures."
            )
        else:
            results["details"].append("No digital signatures found in the PDF.")

    except ImportError:
        results["details"].append("PyMuPDF not available — cannot check PDF signatures.")
    except Exception as e:
        results["details"].append(f"Signature verification error: {str(e)}")

    return results


def compute_signature_score(sig_result: dict) -> float:
    """Compute score from digital signature analysis."""
    if sig_result.get("has_signature"):
        return 90.0
    elif not sig_result.get("details") or "only available for PDF" in str(sig_result.get("details", [])):
        return 50.0  # N/A for images
    else:
        return 40.0  # PDF without signature
