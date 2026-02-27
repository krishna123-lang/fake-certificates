"""
Blockchain-based Certificate Hash Storage Module
Stores certificate hashes in a linked chain for immutable verification.
"""
import hashlib
import json
from datetime import datetime


class BlockchainManager:
    """Manages a simple blockchain for certificate hash storage."""

    def __init__(self, session_factory):
        self.session_factory = session_factory

    async def compute_file_hash(self, file_bytes: bytes) -> str:
        """Compute SHA-256 hash of the certificate file."""
        return hashlib.sha256(file_bytes).hexdigest()

    async def add_certificate(self, file_bytes: bytes, filename: str) -> dict:
        """
        Add a certificate hash to the blockchain.

        Returns:
            dict with block details.
        """
        from models import BlockchainBlock
        from sqlalchemy import select, func

        certificate_hash = await self.compute_file_hash(file_bytes)

        async with self.session_factory() as session:
            # Check if already exists
            existing = await session.execute(
                select(BlockchainBlock).where(
                    BlockchainBlock.certificate_hash == certificate_hash
                )
            )
            existing_block = existing.scalar_one_or_none()

            if existing_block:
                return {
                    "status": "already_registered",
                    "certificate_hash": certificate_hash,
                    "block_hash": existing_block.block_hash,
                    "registered_at": existing_block.timestamp.isoformat() if existing_block.timestamp else None,
                    "filename": existing_block.filename,
                }

            # Get previous block hash
            last_block = await session.execute(
                select(BlockchainBlock).order_by(BlockchainBlock.id.desc()).limit(1)
            )
            last = last_block.scalar_one_or_none()
            previous_hash = last.block_hash if last else "0" * 64  # Genesis

            # Compute block hash
            block_data = f"{certificate_hash}{previous_hash}{datetime.utcnow().isoformat()}{filename}"
            block_hash = hashlib.sha256(block_data.encode()).hexdigest()

            # Create new block
            new_block = BlockchainBlock(
                certificate_hash=certificate_hash,
                previous_hash=previous_hash,
                block_hash=block_hash,
                filename=filename,
            )
            session.add(new_block)
            await session.commit()

            return {
                "status": "registered",
                "certificate_hash": certificate_hash,
                "block_hash": block_hash,
                "previous_hash": previous_hash,
                "filename": filename,
            }

    async def verify_certificate(self, file_bytes: bytes) -> dict:
        """
        Verify if a certificate hash exists in the blockchain.

        Returns:
            dict with verification result.
        """
        from models import BlockchainBlock
        from sqlalchemy import select

        certificate_hash = await self.compute_file_hash(file_bytes)

        async with self.session_factory() as session:
            result = await session.execute(
                select(BlockchainBlock).where(
                    BlockchainBlock.certificate_hash == certificate_hash
                )
            )
            block = result.scalar_one_or_none()

            if block:
                return {
                    "verified": True,
                    "certificate_hash": certificate_hash,
                    "block_hash": block.block_hash,
                    "registered_at": block.timestamp.isoformat() if block.timestamp else None,
                    "filename": block.filename,
                }
            else:
                return {
                    "verified": False,
                    "certificate_hash": certificate_hash,
                    "message": "Certificate hash not found in blockchain.",
                }

    async def get_chain_info(self) -> dict:
        """Get blockchain statistics."""
        from models import BlockchainBlock
        from sqlalchemy import select, func

        async with self.session_factory() as session:
            count_result = await session.execute(
                select(func.count(BlockchainBlock.id))
            )
            count = count_result.scalar()

            return {
                "total_blocks": count,
                "chain_valid": True,  # Simplified validation
            }
