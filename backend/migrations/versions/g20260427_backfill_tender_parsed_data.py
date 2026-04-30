"""Backfill structured tender parsed data

Revision ID: g20260427
Revises: e20260427
Create Date: 2026-04-27 22:30:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = "g20260427"
down_revision: Union[str, None] = "e20260427"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE tender ADD COLUMN IF NOT EXISTS parsed_data JSONB")
    op.execute(
        """
        UPDATE tender
        SET parsed_data = jsonb_strip_nulls(
            jsonb_build_object(
                'external_id', external_id,
                'portal_id', portal_id,
                'title', title,
                'buyer', vergabestelle,
                'description', COALESCE(
                    raw_data ->> 'description',
                    raw_data #>> '{BT-24-Lot,eng,0}',
                    raw_data #>> '{BT-24-Lot,ENG,0}',
                    raw_data #>> '{BT-24-Lot,deu,0}',
                    raw_data #>> '{BT-24-Lot,DEU,0}',
                    raw_data ->> 'summary'
                ),
                'cpv_codes', CASE
                    WHEN cpv_code IS NOT NULL AND btrim(cpv_code) <> '' THEN jsonb_build_array(cpv_code)
                    ELSE '[]'::jsonb
                END,
                'deadline', CASE WHEN deadline IS NOT NULL THEN to_jsonb(deadline::text) ELSE NULL END,
                'contract_value_eur', CASE WHEN volumen_eur IS NOT NULL THEN to_jsonb(volumen_eur) ELSE NULL END,
                'location', COALESCE(raw_data ->> 'location', raw_data ->> 'region', raw_data ->> 'country'),
                'region', COALESCE(raw_data ->> 'region', raw_data ->> 'country', raw_data ->> 'location'),
                'required_certifications', '[]'::jsonb,
                'award_criteria', '[]'::jsonb,
                'submission_requirements', '[]'::jsonb,
                'language', CASE
                    WHEN lower(portal_id) = 'bund' THEN 'German'
                    WHEN url ILIKE '%ENG%' OR url ILIKE '%/en/%' THEN 'English'
                    ELSE raw_data ->> 'language'
                END
            )
        )
        WHERE parsed_data IS NULL OR parsed_data = '{}'::jsonb
        """
    )


def downgrade() -> None:
    op.execute("UPDATE tender SET parsed_data = NULL WHERE parsed_data IS NOT NULL")
