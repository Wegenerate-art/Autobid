"""Add ADK workflow matching fields

Revision ID: c20260427
Revises: b20260427
Create Date: 2026-04-27 14:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = "c20260427"
down_revision: Union[str, None] = "b20260427"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE bid ADD COLUMN IF NOT EXISTS customer_id UUID REFERENCES customer(id) ON DELETE SET NULL")
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS tender_match (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tender_id UUID NOT NULL REFERENCES tender(id) ON DELETE CASCADE,
            customer_id UUID NOT NULL REFERENCES customer(id) ON DELETE CASCADE,
            fit_score INTEGER NOT NULL,
            confidence INTEGER NOT NULL,
            recommendation TEXT NOT NULL,
            reasoning TEXT,
            qualification JSONB,
            status TEXT DEFAULT 'evaluated',
            created_at TIMESTAMPTZ DEFAULT now(),
            updated_at TIMESTAMPTZ DEFAULT now(),
            CONSTRAINT uq_tender_match_tender_customer UNIQUE (tender_id, customer_id)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS tender_match")
    op.execute("ALTER TABLE bid DROP COLUMN IF EXISTS customer_id")
