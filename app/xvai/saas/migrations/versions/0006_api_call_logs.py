"""Nhật ký gọi API đối tác (Kế hoạch 5, T5.2).

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "api_call_logs",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("workspace_id", sa.UUID(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("key_id", sa.UUID(), sa.ForeignKey("api_keys.id", ondelete="SET NULL")),
        sa.Column("method", sa.String(8), nullable=False),
        sa.Column("path", sa.String(128), nullable=False),
        sa.Column("status", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_api_call_logs_workspace", "api_call_logs", ["workspace_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_api_call_logs_workspace", table_name="api_call_logs")
    op.drop_table("api_call_logs")
