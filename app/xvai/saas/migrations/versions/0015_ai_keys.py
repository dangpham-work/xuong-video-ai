"""Khóa AI của khách, mã hóa (Kế hoạch 4, T4.5).

Revision ID: 0015
Revises: 0014
"""

import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_keys",
        sa.Column("workspace_id", sa.UUID(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("provider", sa.String(16), nullable=False),
        sa.Column("key_enc", sa.Text(), nullable=False),
        sa.Column("last4", sa.String(4), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("provider IN ('gemini', 'openai')", name="ck_ai_keys_provider"),
    )


def downgrade() -> None:
    op.drop_table("ai_keys")
