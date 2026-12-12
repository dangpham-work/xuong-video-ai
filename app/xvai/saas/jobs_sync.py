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

from app.xvai.pipeline.context import CANCEL_FILE, JobContext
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
    if (Path(job_dir) / CANCEL_FILE).exists() and outcome != "done":
        credit.settle_job(db, job.id, "system_error", 0)  # T6.3: khách hủy, hoàn 100%
        job.status = "failed"
        db.flush()
    elif outcome == "done":
        credit.settle_job(db, job.id, "done", credit.actual(ctx, job.credits_held))
        job.status = "done"  # sửa nhanh (T6.2): đã quyết toán lần đầu nên settle_job không đổi trạng thái
        db.flush()
        if before != "done":
            _email_done(db, job)
    elif outcome == "failed" and job.status != "done":
        job.status = "failed"
        db.flush()
    elif outcome is None and (ctx.data.get("review") or {}).get("waiting") and job.status in ("queued", "running"):
        job.status = "review"  # T6.1: dừng chờ khách duyệt kịch bản
        db.flush()
    if job.status != before:  # job tạo qua API có webhook_url: báo cho đối tác (T5.4)
        from app.xvai.saas import webhooks

        webhooks.enqueue_for(db, job, ctx)


def _email_done(db: Session, job: Job) -> None:
    """Job tạo trên web xong thì báo người tạo (Figma khung 07). Job qua API đã có webhook."""
    if job.webhook_url:
        return
    from app.xvai.saas import mailer
    from app.xvai.saas.models import User

    user = db.get(User, job.user_id)
    if user is None:
        return
    import os

    base = os.environ.get("XVAI_PUBLIC_URL", "http://127.0.0.1:3000").rstrip("/")
    mailer.send_quietly(user.email, "Video của bạn đã xong",
                        f"Xưởng Video AI đã làm xong video.\n\nXem và tải về: {base}/w/{job.workspace_id}/jobs/{job.id}\n")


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
