"""Gói tháng, dùng thử, xác thực email và đặt lại mật khẩu.

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("workspaces", sa.Column("plan_id", sa.String(32)))
    op.add_column("workspaces", sa.Column("plan_expires_at", sa.DateTime(timezone=True)))
    op.add_column("payments", sa.Column("plan_id", sa.String(32)))  # có giá trị: đơn mua gói; trống: nạp lẻ
    op.add_column("users", sa.Column("email_verified_at", sa.DateTime(timezone=True)))
    op.create_table(
        "email_tokens",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("purpose", sa.String(16), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("purpose IN ('verify', 'reset')", name="ck_email_tokens_purpose"),
    )
    op.create_index("ix_email_tokens_user", "email_tokens", ["user_id", "purpose", "created_at"])
    op.create_table(
        "trial_claims",
        sa.Column("mailbox", sa.String(64), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("trial_claims")
    op.drop_table("email_tokens")
    op.drop_column("users", "email_verified_at")
    op.drop_column("payments", "plan_id")
    op.drop_column("workspaces", "plan_expires_at")
    op.drop_column("workspaces", "plan_id")
