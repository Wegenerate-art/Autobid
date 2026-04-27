"""Create core tables

Revision ID: a20260427
Revises: f30966d89ae2
Create Date: 2026-04-27 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "a20260427"
down_revision: Union[str, None] = "f30966d89ae2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS customer (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name TEXT NOT NULL,
            branche TEXT NOT NULL,
            region TEXT NOT NULL,
            cpv_codes TEXT[],
            stundensatz_eur NUMERIC(10, 2),
            marge_prozent NUMERIC(5, 2),
            min_volume_eur NUMERIC(12, 2),
            max_volume_eur NUMERIC(12, 2),
            tonalitaet TEXT,
            referenzen JSONB,
            zertifikate JSONB,
            created_at TIMESTAMPTZ DEFAULT now()
        )
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS tender (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            external_id TEXT UNIQUE NOT NULL,
            portal_id TEXT NOT NULL,
            title TEXT NOT NULL,
            vergabestelle TEXT,
            cpv_code TEXT,
            volumen_eur NUMERIC(12, 2),
            deadline TIMESTAMPTZ,
            url TEXT,
            raw_data JSONB,
            parsed_data JSONB,
            match_score INTEGER,
            status TEXT DEFAULT 'new',
            created_at TIMESTAMPTZ DEFAULT now()
        )
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS bid (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            tender_id UUID NOT NULL REFERENCES tender(id) ON DELETE CASCADE,
            status TEXT DEFAULT 'draft',
            pdf_path TEXT,
            docx_path TEXT,
            kalkulation JSONB,
            submitted_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ DEFAULT now()
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS bid")
    op.execute("DROP TABLE IF EXISTS tender")
    op.execute("DROP TABLE IF EXISTS customer")
