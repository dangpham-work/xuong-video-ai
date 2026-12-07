"""Giao dịch chờ đối soát (sai mã) lưu với credits = 0.

Revision ID: 0002
Revises: 0001
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_payments_positive", "payments", type_="check")
    op.create_check_constraint("ck_payments_positive", "payments", "amount_vnd > 0 AND credits >= 0")


def downgrade() -> None:
    op.execute("DELETE FROM payments WHERE credits = 0")
    op.drop_constraint("ck_payments_positive", "payments", type_="check")
    op.create_check_constraint("ck_payments_positive", "payments", "amount_vnd > 0 AND credits > 0")
