"""Add digest, bid document fields, and submission jobs

Revision ID: b20260427
Revises: a20260427
Create Date: 2026-04-27 09:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = "b20260427"
down_revision: Union[str, None] = "a20260427"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE bid ADD COLUMN IF NOT EXISTS generated_text TEXT")
    op.execute("ALTER TABLE bid ADD COLUMN IF NOT EXISTS docx_filename TEXT")
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS digest (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            sent_at TIMESTAMPTZ DEFAULT now(),
            tender_count INTEGER DEFAULT 0,
            top_tenders UUID[],
            status TEXT DEFAULT 'pending',
            error TEXT
        )
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS submission_job (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tender_id UUID NOT NULL REFERENCES tender(id) ON DELETE CASCADE,
            bid_id UUID NOT NULL REFERENCES bid(id) ON DELETE CASCADE,
            mode TEXT DEFAULT 'dry_run',
            status TEXT DEFAULT 'pending',
            logs JSONB,
            submitted_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ DEFAULT now()
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS submission_job")
    op.execute("DROP TABLE IF EXISTS digest")
    op.execute("ALTER TABLE bid DROP COLUMN IF EXISTS docx_filename")
    op.execute("ALTER TABLE bid DROP COLUMN IF EXISTS generated_text")
