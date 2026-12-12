"""Webhook gửi đi (Kế hoạch 5, T5.4): `jobs.webhook_url`, thân đã gửi của từng lần gửi.

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("webhook_url", sa.Text()))
    op.add_column("webhook_deliveries", sa.Column("payload", postgresql.JSONB()))
    op.create_index("ix_webhook_deliveries_due", "webhook_deliveries", ["next_attempt_at"],
                    postgresql_where=sa.text("status = 'pending'"))


def downgrade() -> None:
    op.drop_index("ix_webhook_deliveries_due", table_name="webhook_deliveries")
    op.drop_column("webhook_deliveries", "payload")
    op.drop_column("jobs", "webhook_url")
