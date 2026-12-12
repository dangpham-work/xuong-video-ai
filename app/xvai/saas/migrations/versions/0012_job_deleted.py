"""Khách xóa video ở Thư viện (Kế hoạch 6, T6.4): xóa file, giữ dòng job vì sổ credit trỏ tới nó.

Revision ID: 0012
Revises: 0011
"""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("deleted_at", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("jobs", "deleted_at")
