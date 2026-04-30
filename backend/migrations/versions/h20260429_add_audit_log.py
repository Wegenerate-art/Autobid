"""Add audit log

Revision ID: h20260429
Revises: g20260427
Create Date: 2026-04-29 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = "h20260429"
down_revision: Union[str, None] = "g20260427"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_log (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            actor_id TEXT,
            actor_session_id TEXT,
            action TEXT NOT NULL,
            method TEXT NOT NULL,
            path TEXT NOT NULL,
            status_code INTEGER,
            metadata_json JSONB,
            created_at TIMESTAMPTZ DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_audit_log_actor_id ON audit_log(actor_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_audit_log_created_at ON audit_log(created_at)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_audit_log_path ON audit_log(path)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS audit_log")
