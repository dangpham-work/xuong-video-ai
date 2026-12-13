"""Vai trò chỉ xem, lời mời thành viên, phông phụ đề và chế độ từ khóa của shop (Kế hoạch 6, T6.9).

Revision ID: 0014
Revises: 0013
"""

import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_memberships_role", "memberships", type_="check")
    op.create_check_constraint("ck_memberships_role", "memberships", "role IN ('owner', 'member', 'viewer')")
    op.create_table(
        "invites",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("workspace_id", sa.UUID(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("invited_by", sa.UUID(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('member', 'viewer')", name="ck_invites_role"),
    )
    op.create_index("ix_invites_workspace", "invites", ["workspace_id"])
    op.add_column("shop_profiles", sa.Column("subtitle_font", sa.String(64)))
    op.add_column("shop_profiles", sa.Column("compliance_mode", sa.String(16)))


def downgrade() -> None:
    op.drop_column("shop_profiles", "compliance_mode")
    op.drop_column("shop_profiles", "subtitle_font")
    op.drop_index("ix_invites_workspace", table_name="invites")
    op.drop_table("invites")
    op.execute("DELETE FROM memberships WHERE role = 'viewer'")
    op.drop_constraint("ck_memberships_role", "memberships", type_="check")
    op.create_check_constraint("ck_memberships_role", "memberships", "role IN ('owner', 'member')")
