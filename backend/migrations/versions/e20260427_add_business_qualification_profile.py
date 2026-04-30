"""Add structured business qualification profile

Revision ID: e20260427
Revises: d20260427
Create Date: 2026-04-27 20:30:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = "e20260427"
down_revision: Union[str, None] = "d20260427"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE business ADD COLUMN IF NOT EXISTS certifications JSONB")
    op.execute("ALTER TABLE business ADD COLUMN IF NOT EXISTS past_projects JSONB")
    op.execute("ALTER TABLE business ADD COLUMN IF NOT EXISTS served_regions TEXT[]")
    op.execute("ALTER TABLE business ADD COLUMN IF NOT EXISTS cpv_expertise JSONB")
    op.execute("ALTER TABLE business ADD COLUMN IF NOT EXISTS team_capacity JSONB")
    op.execute("ALTER TABLE business ADD COLUMN IF NOT EXISTS languages TEXT[]")
    op.execute("ALTER TABLE business ADD COLUMN IF NOT EXISTS required_licenses JSONB")
    op.execute("ALTER TABLE business ADD COLUMN IF NOT EXISTS no_bid_rules JSONB")

    op.execute(
        """
        UPDATE business
        SET certifications = CASE
            WHEN certifications IS NOT NULL THEN certifications
            WHEN jsonb_typeof(zertifikate) = 'array' THEN (
                SELECT COALESCE(
                    jsonb_agg(
                        CASE
                            WHEN jsonb_typeof(value) = 'object' THEN value
                            ELSE jsonb_build_object('name', value #>> '{}')
                        END
                    ),
                    '[]'::jsonb
                )
                FROM jsonb_array_elements(zertifikate) AS value
            )
            WHEN jsonb_typeof(zertifikate) = 'object' THEN jsonb_build_array(zertifikate)
            ELSE '[]'::jsonb
        END
        """
    )
    op.execute(
        """
        UPDATE business
        SET past_projects = CASE
            WHEN past_projects IS NOT NULL THEN past_projects
            WHEN jsonb_typeof(referenzen) = 'array' THEN (
                SELECT COALESCE(
                    jsonb_agg(
                        CASE
                            WHEN jsonb_typeof(value) = 'object' THEN value
                            ELSE jsonb_build_object('title', value #>> '{}')
                        END
                    ),
                    '[]'::jsonb
                )
                FROM jsonb_array_elements(referenzen) AS value
            )
            WHEN jsonb_typeof(referenzen) = 'object' THEN jsonb_build_array(referenzen)
            ELSE '[]'::jsonb
        END
        """
    )
    op.execute(
        """
        UPDATE business
        SET served_regions = CASE
            WHEN served_regions IS NOT NULL THEN served_regions
            WHEN region IS NOT NULL AND btrim(region) <> '' THEN ARRAY[region]
            ELSE ARRAY[]::TEXT[]
        END
        """
    )
    op.execute(
        """
        UPDATE business
        SET cpv_expertise = CASE
            WHEN cpv_expertise IS NOT NULL THEN cpv_expertise
            WHEN cpv_codes IS NOT NULL THEN (
                SELECT COALESCE(
                    jsonb_agg(
                        jsonb_build_object(
                            'code', code,
                            'confidence', 'medium',
                            'experience_level', 'configured',
                            'verification_status', 'assumed_unverified'
                        )
                    ),
                    '[]'::jsonb
                )
                FROM unnest(cpv_codes) AS code
            )
            ELSE '[]'::jsonb
        END
        """
    )
    op.execute("UPDATE business SET team_capacity = COALESCE(team_capacity, '{}'::jsonb)")
    op.execute("UPDATE business SET languages = COALESCE(languages, ARRAY[]::TEXT[])")
    op.execute("UPDATE business SET required_licenses = COALESCE(required_licenses, '[]'::jsonb)")
    op.execute("UPDATE business SET no_bid_rules = COALESCE(no_bid_rules, '[]'::jsonb)")


def downgrade() -> None:
    op.execute("ALTER TABLE business DROP COLUMN IF EXISTS no_bid_rules")
    op.execute("ALTER TABLE business DROP COLUMN IF EXISTS required_licenses")
    op.execute("ALTER TABLE business DROP COLUMN IF EXISTS languages")
    op.execute("ALTER TABLE business DROP COLUMN IF EXISTS team_capacity")
    op.execute("ALTER TABLE business DROP COLUMN IF EXISTS cpv_expertise")
    op.execute("ALTER TABLE business DROP COLUMN IF EXISTS served_regions")
    op.execute("ALTER TABLE business DROP COLUMN IF EXISTS past_projects")
    op.execute("ALTER TABLE business DROP COLUMN IF EXISTS certifications")
