"""Hồ sơ shop (Kế hoạch 4, T4.3): ngành hàng, màu chính, câu kêu gọi, giọng và kiểu dựng mặc định.

Tên shop là `workspaces.name`. Logo nằm ở `<thư mục job của workspace>/shop/logo.png`.

Revision ID: 0009
Revises: 0008
"""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "shop_profiles",
        sa.Column("workspace_id", sa.UUID(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("industry", sa.String(60)),
        sa.Column("accent_color", sa.String(7)),
        sa.Column("cta", sa.String(80)),
        sa.Column("default_voice", sa.String(120)),
        sa.Column("default_template", sa.String(64)),
        sa.Column("has_logo", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("accent_color IS NULL OR accent_color ~ '^#[0-9A-F]{6}$'", name="ck_shop_profiles_color"),
    )


def downgrade() -> None:
    op.drop_table("shop_profiles")
