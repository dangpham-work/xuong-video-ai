"""Workspace, công thức và job cho web app: /api/app (T2.3).

Dùng lại logic của API công thức GĐ1 (`app/xvai/api.py`), chỉ thêm phạm vi workspace.
"""

from __future__ import annotations

import unicodedata
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Body, Depends, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.background import BackgroundTask
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.xvai import api as xvai_api
from app.xvai import voice_clone
from app.xvai.pipeline.context import CANCEL_FILE, JobBusyError, JobContext, UnsafePathError, job_busy, job_lock
from app.xvai.saas import credit, job_service, library, plans
from app.xvai.saas.deps import current_user, get_db
from app.xvai.saas.models import CreditLedger, Job, Membership, User, Wallet, Workspace
from app.xvai.saas.scope import WorkspaceScope, require_member

router = APIRouter(prefix="/api/app", tags=["Xưởng: workspace và job"])


class NewWorkspace(BaseModel):
    name: str


class EstimateRequest(BaseModel):
    recipe_id: str
    inputs: dict = {}


_hidden = job_service.hidden_recipes


def _recipe_on_sale(recipe_id: str):
    try:
        return job_service.recipe_on_sale(recipe_id)
    except job_service.RecipeNotFound:
        raise HTTPException(404, "Không có công thức này") from None


def _settled(db: Session, job: Job) -> bool:
    kinds = set(db.scalars(select(CreditLedger.kind).where(CreditLedger.job_id == job.id)).all())
    return bool(kinds & {"capture", "release"})


@router.get("/workspaces", summary="Các workspace của tôi")
def list_workspaces(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.execute(select(Workspace, Membership.role).join(Membership, Membership.workspace_id == Workspace.id)
                      .where(Membership.user_id == user.id).order_by(Workspace.created_at)).all()
    return {"workspaces": [{"id": str(ws.id), "name": ws.name, "plan": ws.plan, "role": role} for ws, role in rows]}


@router.post("/workspaces", status_code=201, summary="Tạo workspace (agency quản lý nhiều shop)")
def create_workspace(body: NewWorkspace, user: User = Depends(current_user), db: Session = Depends(get_db)):
    name = unicodedata.normalize("NFC", body.name).strip()[:120]
    if not name:
        raise HTTPException(422, "Tên workspace không được để trống")
    ws = Workspace(name=name)
    db.add(ws)
    db.flush()
    db.add_all([Membership(user_id=user.id, workspace_id=ws.id, role="owner"), Wallet(workspace_id=ws.id, balance=0)])
    db.commit()
    return {"id": str(ws.id), "name": ws.name, "plan": ws.plan, "role": "owner"}


@router.get("/w/{wid}/recipes", summary="Danh sách công thức")
def list_recipes(scope: WorkspaceScope = Depends(require_member)):
    return {"recipes": [r for r in xvai_api.list_recipes()["recipes"] if r["id"] not in _hidden()]}


@router.get("/w/{wid}/recipes/{recipe_id}", summary="Chi tiết công thức (ô nhập để sinh form)")
def get_recipe(recipe_id: str, scope: WorkspaceScope = Depends(require_member)):
    _recipe_on_sale(recipe_id)
    return xvai_api.get_recipe(recipe_id)


@router.post("/w/{wid}/jobs", summary="Tạo job từ công thức")
async def create_job(request: Request, scope: WorkspaceScope = Depends(require_member)):
    if reason := plans.blocked_reason(scope.workspace):
        raise HTTPException(402, reason)
    form = await request.form()
    try:
        job_id = await job_service.create(scope.db, scope.workspace_id, scope.user.id, form,
                                          scope.jobs_root, scope.voices_dir)
    except job_service.RecipeNotFound:
        raise HTTPException(404, "Không có công thức này") from None
    except job_service.InvalidInput as err:
        return JSONResponse({"errors": err.fields}, status_code=422)
    except credit.InsufficientCredit as err:
        raise HTTPException(402, f"Cần {err.needed} credit, số dư còn {err.balance}. Hãy nạp thêm.") from None
    return {"job_id": str(job_id)}


@router.get("/w/{wid}/jobs", summary="Các job của workspace: tìm theo tên sản phẩm, lọc loại, sắp hết hạn")
def list_jobs(q: str = "", recipe: str = "", expiring: bool = False, limit: int = 200,
              scope: WorkspaceScope = Depends(require_member)):
    rows = scope.db.scalars(select(Job).where(Job.workspace_id == scope.workspace_id, Job.deleted_at.is_(None))
                            .order_by(Job.created_at.desc()).limit(max(1, min(limit, 500)))).all()
    ws = scope.workspace
    out = [library.row(j, ws, scope.jobs_root / str(j.id)) for j in rows]
    return {"jobs": [r for r in out if library.matches(r, q[:120], recipe, expiring)],
            "keep_days": library.keep_days(ws)}


@router.delete("/w/{wid}/jobs/{job_id}", status_code=204, summary="Xóa video (job chưa xong thì hoàn credit trước)")
def delete_job(job_id: str, scope: WorkspaceScope = Depends(require_member)):
    job = scope.get_job(job_id)
    job_dir = scope.jobs_root / str(job.id)
    if job_dir.is_dir() and job_busy(job_dir):
        raise HTTPException(409, "Video đang dựng. Hủy trước rồi mới xóa được.")
    if not _settled(scope.db, job):
        credit.settle_job(scope.db, job.id, "system_error", 0)
    job.deleted_at = datetime.now(UTC)
    scope.db.commit()
    library.remove_files(job_dir)


@router.get("/w/{wid}/jobs/{job_id}", summary="Trạng thái job")
def get_job(job_id: str, scope: WorkspaceScope = Depends(require_member)):
    job = scope.get_job(job_id)
    ctx = scope.load_context(job)
    expires = job.created_at + timedelta(days=library.keep_days(scope.workspace))
    return {"status": job.status, **xvai_api._public(ctx.to_dict(), ctx.job_dir),
            "cancelled": (ctx.job_dir / CANCEL_FILE).exists(), "created_at": job.created_at.isoformat(),
            "expires_at": expires.isoformat()}


@router.get("/w/{wid}/jobs/{job_id}/archive", summary="Tải cả bộ: video, ảnh bìa, phụ đề, caption, báo cáo (zip)")
def get_archive(job_id: str, scope: WorkspaceScope = Depends(require_member)):
    job = scope.get_job(job_id)
    ctx = scope.load_context(job)
    path = library.build_archive(ctx)
    if path is None:
        raise HTTPException(404, "Video này không còn file để tải")
    name = library.archive_name(ctx)
    return FileResponse(path, media_type="application/zip", filename=name,
                        background=BackgroundTask(path.unlink, missing_ok=True))


@router.post("/w/{wid}/jobs/estimate", summary="Ước tính credit trước khi chạy")
def estimate_job(body: EstimateRequest, scope: WorkspaceScope = Depends(require_member)):
    _recipe_on_sale(body.recipe_id)
    try:
        need = credit.estimate(body.recipe_id, body.inputs)
    except credit.PriceNotFound:
        raise HTTPException(404, "Công thức chưa có giá") from None
    balance = credit.balance_of(scope.db, scope.workspace_id)
    return {"credits": need, "balance": balance, "enough": balance >= need}


@router.get("/w/{wid}/wallet", summary="Số dư và lịch sử credit")
def wallet(scope: WorkspaceScope = Depends(require_member)):
    rows = scope.db.scalars(select(CreditLedger).where(CreditLedger.workspace_id == scope.workspace_id)
                            .order_by(CreditLedger.id.desc()).limit(100)).all()
    return {"balance": credit.balance_of(scope.db, scope.workspace_id),
            "ledger": [{"kind": r.kind, "delta": r.delta, "job_id": str(r.job_id) if r.job_id else None,
                        "note": r.note, "created_at": r.created_at.isoformat()} for r in rows]}


class ResumeRequest(BaseModel):
    voice: str | None = None  # T6.3: đổi giọng khi trạm đọc giọng lỗi


@router.post("/w/{wid}/jobs/{job_id}/resume", summary="Chạy tiếp job từ trạm lỗi (không trừ credit lần hai)")
def resume_job(job_id: str, body: ResumeRequest | None = Body(None), scope: WorkspaceScope = Depends(require_member)):
    job = scope.get_job(job_id)
    ctx = scope.load_context(job)
    quick_edit = bool(ctx.data.get("quick_edit")) and job.status == "failed"  # T6.2: dựng lại sau sửa nhanh bị lỗi
    if (_settled(scope.db, job) and not quick_edit) or (ctx.job_dir / CANCEL_FILE).exists():
        raise HTTPException(409, "Job đã kết thúc hoặc đã hủy, không chạy tiếp được")
    if job_busy(ctx.job_dir):
        raise HTTPException(409, "Job đang chạy, chờ xong rồi thử lại")
    if body and body.voice:
        if error := voice_clone.choice_error(body.voice, scope.voices_dir):
            raise HTTPException(422, error)
        try:
            with job_lock(ctx.job_dir):
                fresh = JobContext.load(ctx.job_dir)
                fresh.inputs["voice"] = body.voice
                fresh.save()
        except JobBusyError:
            raise HTTPException(409, "Job đang chạy, chờ xong rồi thử lại") from None
    job.status = "queued"
    scope.db.commit()
    xvai_api._schedule(ctx.job_dir)
    return {"job_id": ctx.job_id}


@router.post("/w/{wid}/jobs/{job_id}/cancel", summary="Hủy job (đang chờ, đang chạy, chờ duyệt hoặc lỗi) và hoàn 100% credit")
def cancel_job(job_id: str, scope: WorkspaceScope = Depends(require_member)):
    job = scope.get_job(job_id)
    ctx = scope.load_context(job)
    if job.status == "done" or _settled(scope.db, job):
        raise HTTPException(409, "Video đã xong hoặc đã hủy, không hủy được nữa")
    (ctx.job_dir / CANCEL_FILE).write_text("1", encoding="utf-8")  # worker thấy thì dừng trước trạm kế
    if job_busy(ctx.job_dir):  # đang chạy: hoàn credit khi worker dừng (jobs_sync)
        scope.db.commit()
        return JSONResponse({"job_id": str(job.id), "status": "cancelling"}, status_code=202)
    credit.settle_job(scope.db, job.id, "system_error", 0)
    scope.db.commit()
    return {"job_id": str(job.id), "status": "cancelled", "balance": credit.balance_of(scope.db, scope.workspace_id)}


@router.get("/w/{wid}/jobs/{job_id}/files/{name}", summary="Tải file đầu ra")
def get_file(job_id: str, name: str, scope: WorkspaceScope = Depends(require_member)):
    ctx = scope.load_context(scope.get_job(job_id))
    if "/" in name or "\\" in name or name.startswith("."):
        raise HTTPException(404, "Không có file này")
    try:
        path = ctx.resolve(f"output/{name}")
    except UnsafePathError:
        raise HTTPException(404, "Không có file này") from None
    if not path.is_file():
        raise HTTPException(404, "Không có file này")
    return FileResponse(path, filename=name)


