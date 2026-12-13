"""Trạng thái job `review`: dừng chờ khách duyệt kịch bản (Kế hoạch 6, T6.1).

Revision ID: 0011
Revises: 0010
"""

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_jobs_status", "jobs", type_="check")
    op.create_check_constraint("ck_jobs_status", "jobs", "status IN ('queued', 'running', 'review', 'done', 'failed')")


def downgrade() -> None:
    op.execute("UPDATE jobs SET status = 'queued' WHERE status = 'review'")
    op.drop_constraint("ck_jobs_status", "jobs", type_="check")
    op.create_check_constraint("ck_jobs_status", "jobs", "status IN ('queued', 'running', 'done', 'failed')")
