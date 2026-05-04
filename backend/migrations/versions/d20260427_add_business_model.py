"""Add canonical business model

Revision ID: d20260427
Revises: c20260427
Create Date: 2026-04-27 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = "d20260427"
down_revision: Union[str, None] = "c20260427"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS business (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            legacy_customer_id UUID UNIQUE REFERENCES customer(id) ON DELETE SET NULL,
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
    op.execute("ALTER TABLE business ALTER COLUMN id SET DEFAULT gen_random_uuid()")
    op.execute(
        """
        INSERT INTO business (
            id,
            legacy_customer_id,
            name,
            branche,
            region,
            cpv_codes,
            stundensatz_eur,
            marge_prozent,
            min_volume_eur,
            max_volume_eur,
            tonalitaet,
            referenzen,
            zertifikate,
            created_at
        )
        SELECT
            gen_random_uuid(),
            customer.id,
            customer.name,
            customer.branche,
            customer.region,
            customer.cpv_codes,
            customer.stundensatz_eur,
            customer.marge_prozent,
            customer.min_volume_eur,
            customer.max_volume_eur,
            customer.tonalitaet,
            customer.referenzen,
            customer.zertifikate,
            customer.created_at
        FROM customer
        WHERE NOT EXISTS (
            SELECT 1 FROM business WHERE business.legacy_customer_id = customer.id
        )
        """
    )
    op.execute("ALTER TABLE bid ADD COLUMN IF NOT EXISTS business_id UUID REFERENCES business(id) ON DELETE SET NULL")
    op.execute(
        """
        UPDATE bid
        SET business_id = business.id
        FROM business
        WHERE bid.business_id IS NULL
          AND bid.customer_id = business.legacy_customer_id
        """
    )
    op.execute("ALTER TABLE tender_match ADD COLUMN IF NOT EXISTS business_id UUID REFERENCES business(id) ON DELETE CASCADE")
    op.execute(
        """
        UPDATE tender_match
        SET business_id = business.id
        FROM business
        WHERE tender_match.business_id IS NULL
          AND tender_match.customer_id = business.legacy_customer_id
        """
    )
    op.execute("ALTER TABLE tender_match ALTER COLUMN customer_id DROP NOT NULL")
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1
                FROM pg_constraint
                WHERE conname = 'uq_tender_match_tender_business'
            ) THEN
                ALTER TABLE tender_match
                ADD CONSTRAINT uq_tender_match_tender_business UNIQUE (tender_id, business_id);
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE tender_match DROP CONSTRAINT IF EXISTS uq_tender_match_tender_business")
    op.execute("ALTER TABLE tender_match DROP COLUMN IF EXISTS business_id")
    op.execute("ALTER TABLE bid DROP COLUMN IF EXISTS business_id")
    op.execute("DROP TABLE IF EXISTS business")
