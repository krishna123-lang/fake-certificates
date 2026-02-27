import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
DATA_DIR = os.path.join(BASE_DIR, "data")
HEATMAP_DIR = os.path.join(BASE_DIR, "heatmaps")
DATABASE_URL = f"sqlite+aiosqlite:///{os.path.join(BASE_DIR, 'certificate_verify.db')}"

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".pdf"}
MAX_FILE_SIZE_MB = 20

# Scoring weights for each analysis module
SCORING_WEIGHTS = {
    "ocr": 0.15,
    "logo": 0.20,
    "font": 0.08,
    "tampering": 0.18,
    "layout": 0.12,
    "qr_barcode": 0.17,
    "metadata": 0.10,
}

# Verdict thresholds
VERDICT_REAL_THRESHOLD = 68
VERDICT_SUSPICIOUS_THRESHOLD = 45

# Create directories
for d in [UPLOAD_DIR, DATA_DIR, HEATMAP_DIR]:
    os.makedirs(d, exist_ok=True)
