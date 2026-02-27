from sqlalchemy import Column, Integer, String, Float, Text, DateTime
from sqlalchemy.sql import func
from database import Base


class VerificationRecord(Base):
    __tablename__ = "verification_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    filename = Column(String(255), nullable=False)
    upload_time = Column(DateTime, server_default=func.now())
    confidence_score = Column(Float, nullable=False)
    verdict = Column(String(20), nullable=False)  # Real / Suspicious / Fake
    analysis_json = Column(Text, nullable=False)  # Full analysis results as JSON
    blockchain_hash = Column(String(64), nullable=True)
    heatmap_path = Column(String(500), nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "filename": self.filename,
            "upload_time": self.upload_time.isoformat() if self.upload_time else None,
            "confidence_score": self.confidence_score,
            "verdict": self.verdict,
            "blockchain_hash": self.blockchain_hash,
        }


class BlockchainBlock(Base):
    __tablename__ = "blockchain"

    id = Column(Integer, primary_key=True, autoincrement=True)
    certificate_hash = Column(String(64), unique=True, nullable=False)
    previous_hash = Column(String(64), nullable=False)
    block_hash = Column(String(64), unique=True, nullable=False)
    timestamp = Column(DateTime, server_default=func.now())
    filename = Column(String(255), nullable=False)
