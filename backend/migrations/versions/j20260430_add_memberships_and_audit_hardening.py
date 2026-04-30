"""Add business memberships and audit hardening

Revision ID: j20260430
Revises: i20260429
Create Date: 2026-04-30 09:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = "j20260430"
down_revision: Union[str, None] = "i20260429"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS business_membership (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            business_id UUID NOT NULL REFERENCES business(id) ON DELETE CASCADE,
            actor_id TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'member',
            created_at TIMESTAMPTZ DEFAULT now(),
            CONSTRAINT uq_business_membership_business_actor UNIQUE (business_id, actor_id)
        )
        """
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_business_membership_actor ON business_membership(actor_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_audit_log_actor_id_created ON audit_log(actor_id, created_at DESC)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_audit_log_action_created ON audit_log(action, created_at DESC)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_audit_log_action_created")
    op.execute("DROP INDEX IF EXISTS ix_audit_log_actor_id_created")
    op.execute("DROP TABLE IF EXISTS business_membership")
