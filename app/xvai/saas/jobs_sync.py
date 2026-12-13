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
from app.xvai.pipeline.recipe import RECIPES_DIR, RecipeError, load_recipe
from app.xvai.saas import credit
from app.xvai.saas.db import DatabaseNotConfigured, database_url, session_scope
from app.xvai.saas.models import Job


def expected_steps(ctx: JobContext) -> list[str] | None:
    try:
        recipe = load_recipe(ctx.recipe_id, RECIPES_DIR) if ctx.recipe_id else None
    except RecipeError:
        recipe = None
    return [st.id or st.use for st in recipe.steps] if recipe else None


def outcome_of(ctx: JobContext) -> str | None:
    """"failed" nếu có trạm lỗi (bộ chạy dừng ở đó); "done" khi mọi bước của công thức đã
    xong hoặc bỏ qua; còn lại None (đang chạy). Giữa lúc chạy `job.json` chỉ có một phần trạm."""
    states = {k: s.status for k, s in ctx.stations.items()}
    if any(s == "failed" for s in states.values()):
        return "failed"
    steps = expected_steps(ctx) or list(states)
    if steps and all(states.get(k) in ("done", "skipped") for k in steps):
        return "done"
    return None


def sync_job(db: Session, job_dir: Path) -> None:
    try:
        job = db.get(Job, uuid.UUID(Path(job_dir).name))
    except ValueError:
        return
    if job is None:
        return
    ctx = JobContext.load(Path(job_dir))
    outcome = outcome_of(ctx)
    before = job.status
    if outcome == "done":
        credit.settle_job(db, job.id, "done", credit.actual(ctx, job.credits_held))
    elif outcome == "failed" and job.status != "done":
        job.status = "failed"
        db.flush()
    if job.status != before:  # job tạo qua API có webhook_url: báo cho đối tác (T5.4)
        from app.xvai.saas import webhooks

        webhooks.enqueue_for(db, job, ctx)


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
