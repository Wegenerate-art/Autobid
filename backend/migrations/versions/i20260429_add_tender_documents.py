"""Add tender documents

Revision ID: i20260429
Revises: h20260429
Create Date: 2026-04-29 19:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = "i20260429"
down_revision: Union[str, None] = "h20260429"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS tender_document (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tender_id UUID NOT NULL REFERENCES tender(id) ON DELETE CASCADE,
            source_url TEXT,
            filename TEXT NOT NULL,
            content_type TEXT,
            storage_path TEXT NOT NULL,
            size_bytes INTEGER NOT NULL,
            sha256 TEXT NOT NULL,
            status TEXT DEFAULT 'downloaded',
            created_at TIMESTAMPTZ DEFAULT now()
        )
        """
    )
    op.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_tender_document_sha ON tender_document(tender_id, sha256)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_tender_document_tender_id ON tender_document(tender_id)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS tender_document")
