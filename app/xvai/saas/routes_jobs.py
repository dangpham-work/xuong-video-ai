"""Workspace, công thức và job cho web app: /api/app (T2.3).

Dùng lại logic của API công thức GĐ1 (`app/xvai/api.py`), chỉ thêm phạm vi workspace.
"""

from __future__ import annotations

import os
import unicodedata
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.xvai import api as xvai_api
from app.xvai import voice_clone
from app.xvai.pipeline.context import UnsafePathError, job_busy
from app.xvai.saas import credit, plans
from app.xvai.saas.deps import current_user, get_db
from app.xvai.saas.models import CreditLedger, Job, Membership, User, Wallet, Workspace
from app.xvai.saas.scope import WorkspaceScope, require_member

router = APIRouter(prefix="/api/app", tags=["Xưởng: workspace và job"])


class NewWorkspace(BaseModel):
    name: str


class EstimateRequest(BaseModel):
    recipe_id: str
    inputs: dict = {}


def _hidden() -> set[str]:
    """Công thức chưa bán, ẩn khỏi khách: `XVAI_HIDDEN_RECIPES=ma_1,ma_2`. Job cũ vẫn xem và chạy tiếp được."""
    return {x.strip() for x in os.environ.get("XVAI_HIDDEN_RECIPES", "").split(",") if x.strip()}


def _recipe_on_sale(recipe_id: str):
    if recipe_id in _hidden():
        raise HTTPException(404, "Không có công thức này")
    return xvai_api._recipe_or_404(recipe_id)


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
    recipe = _recipe_on_sale(str(form.get("recipe_id") or ""))
    job_id = uuid.uuid4()
    try:
        ctx = await xvai_api.create_job_from_form(form, recipe, scope.jobs_root, job_id=str(job_id))
    except xvai_api.JobFormError as err:
        return JSONResponse({"errors": err.errors}, status_code=422)
    if error := voice_clone.choice_error(str(ctx.inputs.get("voice") or ""), scope.voices_dir):
        xvai_api._cleanup(ctx.job_dir)
        return JSONResponse({"errors": {"voice": error}}, status_code=422)
    try:
        scope.db.add(Job(id=job_id, workspace_id=scope.workspace_id, user_id=scope.user.id, recipe_id=recipe.id))
        scope.db.flush()
        credit.hold(scope.db, scope.workspace_id, job_id, credit.estimate(recipe.id, ctx.inputs))
        scope.db.commit()
    except credit.InsufficientCredit as err:
        scope.db.rollback()
        xvai_api._cleanup(ctx.job_dir)
        raise HTTPException(402, f"Cần {err.needed} credit, số dư còn {err.balance}. Hãy nạp thêm.") from None
    except Exception:
        scope.db.rollback()
        xvai_api._cleanup(ctx.job_dir)
        raise
    xvai_api._schedule(ctx.job_dir)
    return {"job_id": str(job_id)}


@router.get("/w/{wid}/jobs", summary="Các job của workspace")
def list_jobs(scope: WorkspaceScope = Depends(require_member)):
    rows = scope.db.scalars(select(Job).where(Job.workspace_id == scope.workspace_id)
                            .order_by(Job.created_at.desc()).limit(200)).all()
    return {"jobs": [{"id": str(j.id), "recipe_id": j.recipe_id, "status": j.status,
                      "created_at": j.created_at.isoformat()} for j in rows]}


@router.get("/w/{wid}/jobs/{job_id}", summary="Trạng thái job")
def get_job(job_id: str, scope: WorkspaceScope = Depends(require_member)):
    job = scope.get_job(job_id)
    ctx = scope.load_context(job)
    return {"status": job.status, **xvai_api._public(ctx.to_dict(), ctx.job_dir)}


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


@router.post("/w/{wid}/jobs/{job_id}/resume", summary="Chạy tiếp job từ trạm lỗi (không trừ credit lần hai)")
def resume_job(job_id: str, scope: WorkspaceScope = Depends(require_member)):
    job = scope.get_job(job_id)
    ctx = scope.load_context(job)
    if _settled(scope.db, job):
        raise HTTPException(409, "Job đã kết thúc hoặc đã hủy, không chạy tiếp được")
    if job_busy(ctx.job_dir):
        raise HTTPException(409, "Job đang chạy, chờ xong rồi thử lại")
    job.status = "queued"
    scope.db.commit()
    xvai_api._schedule(ctx.job_dir)
    return {"job_id": ctx.job_id}


@router.post("/w/{wid}/jobs/{job_id}/cancel", summary="Hủy job lỗi và hoàn 100% credit")
def cancel_job(job_id: str, scope: WorkspaceScope = Depends(require_member)):
    job = scope.get_job(job_id)
    ctx = scope.load_context(job)
    if job.status != "failed" or _settled(scope.db, job) or job_busy(ctx.job_dir):
        raise HTTPException(409, "Chỉ hủy được job đang lỗi")
    credit.settle_job(scope.db, job.id, "system_error", 0)
    scope.db.commit()
    return {"job_id": str(job.id), "balance": credit.balance_of(scope.db, scope.workspace_id)}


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


