"""Mẫu đã lưu của form tạo video (Kế hoạch 6, T6.6).

Revision ID: 0013
Revises: 0012
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "form_templates",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("workspace_id", sa.UUID(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("recipe_id", sa.String(64), nullable=False),
        sa.Column("inputs", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("jsonb_typeof(inputs) = 'object'", name="ck_form_templates_inputs"),
    )
    op.create_index("ix_form_templates_workspace", "form_templates", ["workspace_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_form_templates_workspace", table_name="form_templates")
    op.drop_table("form_templates")
