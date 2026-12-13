"""Danh sách sản phẩm của shop (Kế hoạch 4, T4.4): tên, giá, điểm nổi bật, tối đa 5 ảnh.

Ảnh nằm ở `<thư mục job của workspace>/products/<id>/`; cột `images` giữ tên file theo thứ tự.

Revision ID: 0010
Revises: 0009
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "products",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("workspace_id", sa.UUID(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("price", sa.String(80)),
        sa.Column("highlights", sa.Text()),
        sa.Column("images", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("jsonb_typeof(images) = 'array'", name="ck_products_images"),
    )
    op.create_index("ix_products_workspace", "products", ["workspace_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_products_workspace", table_name="products")
    op.drop_table("products")
