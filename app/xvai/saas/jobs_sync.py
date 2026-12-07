"""Đồng bộ trạng thái job từ `job.json` vào Postgres và quyết toán credit (T2.4).

Job xong (mọi trạm `done`/`skipped`): quyết toán `done`. Job lỗi: chỉ đánh dấu
`failed` và **giữ** credit, để người dùng chạy tiếp không bị trừ lần hai; hoàn 100%
khi người dùng hủy job hoặc khi job lỗi để quá hạn (dọn ở T2.8).
Job của `/api/v1/xvai` không có dòng trong bảng `jobs` nên bị bỏ qua.
"""

from __future__ import annotations

import uuid
from pathlib import Path

from loguru import logger
from sqlalchemy.orm import Session

from app.xvai.pipeline.context import JobContext
from app.xvai.saas import credit
from app.xvai.saas.db import DatabaseNotConfigured, database_url, session_scope
from app.xvai.saas.models import Job


def outcome_of(ctx: JobContext) -> str | None:
    states = [s.status for s in ctx.stations.values()]
    if any(s == "failed" for s in states):
        return "failed"
    if states and all(s in ("done", "skipped") for s in states):
        return "done"
    return None


def sync_job(db: Session, job_dir: Path) -> None:
    try:
        job = db.get(Job, uuid.UUID(Path(job_dir).name))
    except ValueError:
        return
    if job is None:
        return
    outcome = outcome_of(JobContext.load(Path(job_dir)))
    if outcome == "done":
        credit.settle_job(db, job.id, "done", job.credits_held)
    elif outcome == "failed" and job.status != "done":
        job.status = "failed"
        db.flush()


def on_job_finished(job_dir: Path) -> None:
    """Gọi sau mỗi lần chạy job; không có Postgres thì không làm gì."""
    try:
        database_url()
    except DatabaseNotConfigured:
        return
    try:
        with session_scope() as db:
            sync_job(db, job_dir)
    except Exception as err:  # không để lỗi quyết toán làm hỏng worker; job.json vẫn đúng
        logger.error("không đồng bộ được job {} vào Postgres: {}", Path(job_dir).name, err)
