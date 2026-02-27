# 🎓 CertVerify AI — Certificate Verification System

AI-powered web application that verifies university certificates by analyzing multiple dimensions of authenticity.

## Features

| Module | Description |
|--------|-------------|
| **OCR Text Extraction** | EasyOCR-based text extraction with entity detection (university, degree, dates) |
| **Logo Detection** | Contour-based logo detection with position & size validation |
| **Font Consistency** | Stroke width variance, spacing consistency, and OCR confidence analysis |
| **Tampering Detection** | Error Level Analysis (ELA), noise analysis, and copy-move detection |
| **Layout Analysis** | Margin symmetry, text alignment, and structural pattern validation |
| **QR/Barcode Scanner** | pyzbar-based decoding with university database verification |
| **Digital Signature** | PDF digital signature field detection via PyMuPDF |
| **Metadata Analysis** | EXIF/PDF metadata extraction, editing software detection |
| **Forgery Heatmap** | ELA-based color-coded manipulation visualization |
| **Blockchain Storage** | SHA-256 hash registration in linked block chain |
| **Confidence Scoring** | Weighted multi-module scoring with Real/Suspicious/Fake verdict |

## Tech Stack

- **Backend**: Python, FastAPI, SQLAlchemy (SQLite)
- **Frontend**: HTML, CSS, JavaScript (vanilla)
- **ML/CV**: EasyOCR, OpenCV, scikit-image, NumPy, Pillow
- **QR/Barcode**: pyzbar
- **PDF**: PyMuPDF (fitz)

## Quick Start

```bash
# 1. Install dependencies
cd backend
pip install -r requirements.txt

# 2. Run the server
python main.py

# 3. Open browser
# http://localhost:8000
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/verify` | Upload & verify a certificate |
| GET | `/api/history` | Get verification history |
| GET | `/api/blockchain/verify/{hash}` | Verify certificate by hash |
| GET | `/api/blockchain/info` | Get blockchain statistics |

## Architecture

```
Certificate Upload → Image Loading / PDF Conversion
    ├── OCR Text Extraction (EasyOCR)
    ├── Logo Detection (OpenCV contours + SSIM)
    ├── Font Consistency (stroke + spacing analysis)
    ├── Tampering Detection (ELA + noise + clone)
    ├── Layout Analysis (margins + alignment)
    ├── QR/Barcode (pyzbar → university DB)
    ├── Digital Signature (PyMuPDF)
    ├── Metadata Analysis (EXIF / PDF metadata)
    ├── Forgery Heatmap (ELA visualization)
    └── Blockchain Registration (SHA-256 chain)
         ↓
    Weighted Scoring Engine → Final Verdict
```
