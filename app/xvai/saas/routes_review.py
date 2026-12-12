"""Duyệt kịch bản trên web (T6.1): /api/app/w/{wid}/jobs/{job_id}/script."""

from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException

from app.xvai import api as xvai_api
from app.xvai.pipeline.context import JobBusyError, JobContext, job_lock
from pydantic import BaseModel

from app.xvai.saas import quick_edit, script_review
from app.xvai.saas.scope import WorkspaceScope, require_member

router = APIRouter(prefix="/api/app", tags=["Xưởng: duyệt kịch bản"])


def _locked(scope: WorkspaceScope, job_id: str, action):
    """Giữ khóa job trong lúc đọc và ghi job.json, để không chen ngang worker."""
    job = scope.get_job(job_id)
    job_dir = scope.load_context(job).job_dir
    try:
        with job_lock(job_dir):
            ctx = JobContext.load(job_dir)
            return job, ctx, action(ctx)
    except JobBusyError:
        raise HTTPException(409, "Job đang chạy, chờ xong rồi thử lại") from None
    except script_review.ReviewError as err:
        raise HTTPException(err.status, err.message) from None


@router.get("/w/{wid}/jobs/{job_id}/script", summary="Kịch bản đang chờ duyệt, điểm an toàn từ khóa")
def get_script(job_id: str, scope: WorkspaceScope = Depends(require_member)):
    ctx = scope.load_context(scope.get_job(job_id))
    if "script" not in ctx.data:
        raise HTTPException(404, "Job này chưa có kịch bản")
    return script_review.view(ctx) | {"quick_edits_left": quick_edit.edits_left(ctx)}


@router.put("/w/{wid}/jobs/{job_id}/script", summary="Sửa kịch bản trước khi duyệt")
def put_script(job_id: str, body: dict = Body(...), scope: WorkspaceScope = Depends(require_member)):
    return _locked(scope, job_id, lambda ctx: script_review.save(ctx, body))[2]


def _requeue(scope: WorkspaceScope, job, ctx) -> dict:
    job.status = "queued"
    scope.db.commit()
    xvai_api._schedule(ctx.job_dir)
    return {"job_id": str(job.id), "status": "queued"}


@router.post("/w/{wid}/jobs/{job_id}/script/approve", summary="Duyệt kịch bản, dựng video")
def approve(job_id: str, scope: WorkspaceScope = Depends(require_member)):
    job, ctx, _ = _locked(scope, job_id, script_review.approve)
    return _requeue(scope, job, ctx)


@router.post("/w/{wid}/jobs/{job_id}/script/rewrite", summary="Viết lại kịch bản (dừng chờ duyệt lần nữa)")
def rewrite(job_id: str, scope: WorkspaceScope = Depends(require_member)):
    job, ctx, _ = _locked(scope, job_id, script_review.rewrite)
    return _requeue(scope, job, ctx)


class QuickEdit(BaseModel):
    script: dict
    price: str | None = None


@router.post("/w/{wid}/jobs/{job_id}/quick-edit", summary="Sửa nhanh video đã xong rồi dựng lại (không trừ thêm credit)")
def quick_edit_job(job_id: str, body: QuickEdit, scope: WorkspaceScope = Depends(require_member)):
    job = scope.get_job(job_id)
    if job.status != "done":
        raise HTTPException(409, "Chỉ sửa nhanh được video đã xong")
    job, ctx, _ = _locked(scope, job_id, lambda c: quick_edit.apply(c, body.script, body.price))
    return _requeue(scope, job, ctx)
