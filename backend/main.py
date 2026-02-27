"""
AI Certificate Verification System - FastAPI Backend
Main application entry point with all API endpoints.
"""
import os
import json
import uuid
import time
import traceback
from datetime import datetime
from contextlib import asynccontextmanager

import cv2
import numpy as np
from PIL import Image
from fastapi import FastAPI, UploadFile, File, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from config import UPLOAD_DIR, HEATMAP_DIR, ALLOWED_EXTENSIONS, MAX_FILE_SIZE_MB
from database import init_db, get_session, async_session
from models import VerificationRecord

# Import analysis modules
from modules.ocr_extractor import extract_text, compute_ocr_score
from modules.logo_detector import detect_logos, compute_logo_score
from modules.font_analyzer import analyze_fonts, compute_font_score
from modules.tamper_detector import detect_tampering, compute_tampering_score
from modules.layout_analyzer import analyze_layout, compute_layout_score
from modules.qr_scanner import scan_qr_barcodes, compute_qr_score
from modules.signature_verifier import verify_signature, compute_signature_score
from modules.metadata_analyzer import analyze_metadata, compute_metadata_score
from modules.forgery_heatmap import generate_heatmap
from modules.blockchain import BlockchainManager
from modules.scoring_engine import compute_final_score


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database on startup."""
    await init_db()
    yield


app = FastAPI(
    title="AI Certificate Verification System",
    description="Verify university certificates using AI-powered analysis",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve frontend
FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")
if os.path.exists(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

# Blockchain manager
blockchain = BlockchainManager(async_session)


def _load_image_from_file(file_path: str) -> np.ndarray:
    """Load image from file path, handling PDFs and images."""
    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".pdf":
        return _pdf_to_image(file_path)
    else:
        img = cv2.imread(file_path)
        if img is None:
            raise ValueError(f"Could not read image file: {file_path}")
        return img


def _pdf_to_image(pdf_path: str) -> np.ndarray:
    """Convert first page of PDF to image."""
    try:
        import fitz  # PyMuPDF

        doc = fitz.open(pdf_path)
        page = doc[0]
        # Render at 2x resolution for better OCR
        mat = fitz.Matrix(2, 2)
        pix = page.get_pixmap(matrix=mat)

        img_data = np.frombuffer(pix.samples, dtype=np.uint8)
        img_data = img_data.reshape(pix.height, pix.width, pix.n)

        if pix.n == 4:  # RGBA
            img_bgr = cv2.cvtColor(img_data, cv2.COLOR_RGBA2BGR)
        elif pix.n == 3:  # RGB
            img_bgr = cv2.cvtColor(img_data, cv2.COLOR_RGB2BGR)
        else:
            img_bgr = img_data

        doc.close()
        return img_bgr

    except ImportError:
        raise ValueError("PyMuPDF is required for PDF processing. Install with: pip install PyMuPDF")


@app.get("/")
async def serve_frontend():
    """Serve the frontend HTML."""
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "AI Certificate Verification API", "docs": "/docs"}


@app.post("/api/verify")
async def verify_certificate(
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
):
    """
    Verify a certificate file.

    Accepts: JPG, JPEG, PNG, BMP, TIFF, PDF
    Returns: Complete analysis with confidence score and verdict.
    """
    start_time = time.time()

    # Validate file extension
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {ext}. Allowed: {', '.join(ALLOWED_EXTENSIONS)}",
        )

    # Read file
    file_bytes = await file.read()

    # Validate file size
    file_size_mb = len(file_bytes) / (1024 * 1024)
    if file_size_mb > MAX_FILE_SIZE_MB:
        raise HTTPException(
            status_code=400,
            detail=f"File too large ({file_size_mb:.1f}MB). Maximum: {MAX_FILE_SIZE_MB}MB",
        )

    # Save uploaded file
    file_id = str(uuid.uuid4())[:8]
    safe_filename = f"{file_id}_{file.filename}"
    file_path = os.path.join(UPLOAD_DIR, safe_filename)

    with open(file_path, "wb") as f:
        f.write(file_bytes)

    try:
        # Load image
        image = _load_image_from_file(file_path)

        analysis_results = {}
        module_scores = {}

        # ===== 1. OCR Text Extraction =====
        try:
            ocr_result = extract_text(image)
            module_scores["ocr"] = compute_ocr_score(ocr_result)
            analysis_results["ocr"] = {
                "full_text": ocr_result.get("full_text", "")[:500],
                "num_regions": ocr_result.get("num_regions", 0),
                "avg_confidence": ocr_result.get("avg_confidence", 0),
                "detected_entities": ocr_result.get("detected_entities", {}),
                "score": module_scores["ocr"],
            }
        except Exception as e:
            analysis_results["ocr"] = {"error": str(e), "score": 50}
            module_scores["ocr"] = 50

        # ===== 2. Logo Detection =====
        try:
            logo_result = detect_logos(image)
            module_scores["logo"] = compute_logo_score(logo_result)
            analysis_results["logo"] = {
                "logos_found": logo_result.get("logos_found", 0),
                "analysis": logo_result.get("analysis", {}),
                "score": module_scores["logo"],
            }
        except Exception as e:
            analysis_results["logo"] = {"error": str(e), "score": 50}
            module_scores["logo"] = 50

        # ===== 3. Font Consistency =====
        try:
            ocr_regions = ocr_result.get("regions", []) if "ocr_result" in dir() else []
            font_result = analyze_fonts(image, ocr_regions)
            module_scores["font"] = compute_font_score(font_result)
            analysis_results["font"] = {
                "confidence_variance": font_result.get("confidence_variance", 0),
                "stroke_width_variance": font_result.get("stroke_width_variance", 0),
                "spacing_consistency": font_result.get("spacing_consistency", 0),
                "details": font_result.get("details", []),
                "score": module_scores["font"],
            }
        except Exception as e:
            analysis_results["font"] = {"error": str(e), "score": 50}
            module_scores["font"] = 50

        # ===== 4. Tampering Detection =====
        try:
            tamper_result = detect_tampering(image)
            module_scores["tampering"] = compute_tampering_score(tamper_result)
            analysis_results["tampering"] = {
                "ela_score": tamper_result.get("ela_score", 0),
                "noise_score": tamper_result.get("noise_score", 0),
                "clone_detection_score": tamper_result.get("clone_detection_score", 0),
                "suspicious_regions": tamper_result.get("suspicious_regions", 0),
                "details": tamper_result.get("details", []),
                "score": module_scores["tampering"],
            }
        except Exception as e:
            analysis_results["tampering"] = {"error": str(e), "score": 50}
            module_scores["tampering"] = 50

        # ===== 5. Layout Analysis =====
        try:
            layout_result = analyze_layout(image)
            module_scores["layout"] = compute_layout_score(layout_result)
            analysis_results["layout"] = {
                "margin_consistency": layout_result.get("margin_consistency", 0),
                "alignment_score": layout_result.get("alignment_score", 0),
                "structural_score": layout_result.get("structural_score", 0),
                "details": layout_result.get("details", []),
                "score": module_scores["layout"],
            }
        except Exception as e:
            analysis_results["layout"] = {"error": str(e), "score": 50}
            module_scores["layout"] = 50

        # ===== 6. QR/Barcode Scanning =====
        try:
            qr_result = scan_qr_barcodes(image)
            module_scores["qr_barcode"] = compute_qr_score(qr_result)
            analysis_results["qr_barcode"] = {
                "codes_found": qr_result.get("codes_found", 0),
                "decoded_data": qr_result.get("decoded_data", []),
                "verification_status": qr_result.get("verification_status", "not_found"),
                "university_match": qr_result.get("university_match"),
                "details": qr_result.get("details", []),
                "score": module_scores["qr_barcode"],
            }
        except Exception as e:
            analysis_results["qr_barcode"] = {"error": str(e), "score": 50}
            module_scores["qr_barcode"] = 50

        # ===== 7. Digital Signature =====
        try:
            sig_result = verify_signature(file_path)
            sig_score = compute_signature_score(sig_result)
            analysis_results["digital_signature"] = {
                "has_signature": sig_result.get("has_signature", False),
                "details": sig_result.get("details", []),
                "score": sig_score,
            }
        except Exception as e:
            analysis_results["digital_signature"] = {"error": str(e), "score": 50}

        # ===== 8. Metadata Analysis =====
        try:
            meta_result = analyze_metadata(file_path, image)
            module_scores["metadata"] = compute_metadata_score(meta_result)
            analysis_results["metadata"] = {
                "file_info": meta_result.get("file_info", {}),
                "editing_software_detected": meta_result.get("editing_software_detected", False),
                "suspicious_indicators": meta_result.get("suspicious_indicators", []),
                "details": meta_result.get("details", []),
                "score": module_scores["metadata"],
            }
        except Exception as e:
            analysis_results["metadata"] = {"error": str(e), "score": 50}
            module_scores["metadata"] = 50

        # ===== 9. Forgery Heatmap =====
        heatmap_b64 = None
        heatmap_save_path = os.path.join(HEATMAP_DIR, f"{file_id}_heatmap.png")
        try:
            heatmap_result = generate_heatmap(image, save_path=heatmap_save_path)
            heatmap_b64 = heatmap_result.get("heatmap_base64")
            analysis_results["heatmap"] = {
                "hot_spots_pct": heatmap_result.get("hot_spots", 0),
                "max_error_level": heatmap_result.get("max_error_level", 0),
                "details": heatmap_result.get("details", []),
            }
        except Exception as e:
            analysis_results["heatmap"] = {"error": str(e)}

        # ===== 10. Final Scoring =====
        final_result = compute_final_score(module_scores)

        # ===== 11. Blockchain Registration =====
        blockchain_result = {}
        try:
            blockchain_result = await blockchain.add_certificate(file_bytes, file.filename)
        except Exception as e:
            blockchain_result = {"error": str(e)}

        # ===== Save to Database =====
        record = VerificationRecord(
            filename=file.filename,
            confidence_score=final_result["final_score"],
            verdict=final_result["verdict"],
            analysis_json=json.dumps(analysis_results),
            blockchain_hash=blockchain_result.get("certificate_hash", ""),
            heatmap_path=heatmap_save_path if heatmap_b64 else None,
        )
        session.add(record)
        await session.commit()

        elapsed = round(time.time() - start_time, 2)

        return {
            "success": True,
            "filename": file.filename,
            "processing_time_seconds": elapsed,
            "final_score": final_result["final_score"],
            "verdict": final_result["verdict"],
            "verdict_color": final_result["verdict_color"],
            "explanation": final_result["explanation"],
            "strengths": final_result["strengths"],
            "weaknesses": final_result["weaknesses"],
            "score_breakdown": final_result["breakdown"],
            "analysis": analysis_results,
            "heatmap_base64": heatmap_b64,
            "blockchain": blockchain_result,
        }

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Verification failed: {str(e)}")


@app.get("/api/history")
async def get_history(
    limit: int = 20,
    session: AsyncSession = Depends(get_session),
):
    """Get verification history."""
    result = await session.execute(
        select(VerificationRecord).order_by(desc(VerificationRecord.id)).limit(limit)
    )
    records = result.scalars().all()
    return {
        "total": len(records),
        "records": [r.to_dict() for r in records],
    }


@app.get("/api/blockchain/verify/{cert_hash}")
async def verify_blockchain(cert_hash: str):
    """Check if a certificate hash exists in the blockchain."""
    async with async_session() as session:
        from models import BlockchainBlock

        result = await session.execute(
            select(BlockchainBlock).where(BlockchainBlock.certificate_hash == cert_hash)
        )
        block = result.scalar_one_or_none()

        if block:
            return {
                "verified": True,
                "certificate_hash": cert_hash,
                "block_hash": block.block_hash,
                "registered_at": block.timestamp.isoformat() if block.timestamp else None,
                "filename": block.filename,
            }
        return {
            "verified": False,
            "certificate_hash": cert_hash,
            "message": "Certificate hash not found in blockchain.",
        }


@app.get("/api/blockchain/info")
async def blockchain_info():
    """Get blockchain chain info."""
    return await blockchain.get_chain_info()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
