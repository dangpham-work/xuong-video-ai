"""Quản trị tối thiểu (T2.11): xem job lỗi, tặng credit, khóa tài khoản, đối soát giao dịch.

Chỉ tài khoản `users.role = 'admin'` dùng được (người khác nhận 403). Tạo quản trị viên bằng
`python -m app.xvai.saas.admin promote <email>`; không có đường nào để tự nâng quyền qua API.
Mọi thay đổi credit đi qua sổ credit (`grant`, `topup`), ghi ai làm.
"""

from __future__ import annotations

import json
import unicodedata
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from loguru import logger
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.xvai import api as xvai_api
from app.xvai.cost import load_prices
from app.xvai.saas import credit, payments, plans
from app.xvai.saas.deps import current_user, get_db
from app.xvai.saas.models import CreditLedger, Job, Membership, Payment, User, Wallet, Workspace
from app.xvai.saas.scope import parse_uuid

router = APIRouter(prefix="/api/app/admin", tags=["Xưởng: quản trị"])
LIMIT = 50


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Bạn không có quyền vào trang quản trị")
    return user


class GrantRequest(BaseModel):
    workspace_id: str
    amount: int
    note: str


class LockRequest(BaseModel):
    locked: bool


class ResolveRequest(BaseModel):
    """Cho biết `credits` (nạp lẻ) hoặc `plan_id` (mở gói, credit lấy theo gói)."""

    workspace_id: str
    credits: int = 0
    plan_id: str | None = None


def _workspace(db: Session, wid: str) -> Workspace:
    ws = db.get(Workspace, parse_uuid(wid, "Không tìm thấy shop"))
    if ws is None:
        raise HTTPException(404, "Không tìm thấy shop")
    return ws


@router.get("/overview", summary="Job lỗi và giao dịch chờ đối soát")
def overview(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    jobs = db.execute(select(Job, Workspace.name).join(Workspace, Workspace.id == Job.workspace_id)
                      .where(Job.status == "failed").order_by(Job.created_at.desc()).limit(LIMIT)).all()
    pays = db.scalars(select(Payment).where(Payment.status == "review")
                      .order_by(Payment.created_at.desc()).limit(LIMIT)).all()
    return {
        "failed_jobs": [{"id": str(j.id), "workspace_id": str(j.workspace_id), "workspace_name": name,
                         "recipe_id": j.recipe_id, "created_at": j.created_at.isoformat()} for j, name in jobs],
        "review_payments": [{"id": str(p.id), "code": p.code, "amount_vnd": p.amount_vnd,
                             "workspace_id": str(p.workspace_id) if p.workspace_id else None, "plan_id": p.plan_id,
                             "content": str((p.raw or {}).get("content", ""))[:200],
                             "created_at": p.created_at.isoformat()} for p in pays],
    }


def _job_cost(ws_id, job_id) -> dict:
    """Chi phí ghi trong job.json; file đã mất hoặc hỏng thì coi như 0."""
    try:
        raw = json.loads((xvai_api.JOBS_ROOT / str(ws_id) / str(job_id) / "job.json").read_text("utf-8"))
        return raw.get("data", {}).get("cost") or {}
    except (OSError, ValueError):
        return {}


@router.get("/costs", summary="Doanh thu, chi phí AI và lãi gộp theo job")
def costs(days: int = Query(30, ge=1, le=365), admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Doanh thu = credit thật sự đã trừ (sổ credit) × giá credit. Chưa gồm tiền máy chủ."""
    rate, usd_vnd = credit.price_table()["vnd_per_credit"], load_prices()["usd_to_vnd"]
    spent = (select(CreditLedger.job_id, (-func.sum(CreditLedger.delta)).label("credits"))
             .where(CreditLedger.job_id.is_not(None)).group_by(CreditLedger.job_id).subquery())
    rows = db.execute(select(Job, Workspace.name, spent.c.credits).join(Workspace, Workspace.id == Job.workspace_id)
                      .outerjoin(spent, spent.c.job_id == Job.id)
                      .where(Job.created_at >= datetime.now(UTC) - timedelta(days=days),
                             Job.status.in_(("done", "failed"))).order_by(Job.created_at.desc())).all()
    jobs, total = [], {"revenue_vnd": 0, "cost_vnd": 0, "margin_vnd": 0}
    for job, name, credits in rows:
        cost = _job_cost(job.workspace_id, job.id)
        # Job lỗi còn giữ credit (chờ chạy tiếp hoặc hoàn) chưa phải doanh thu.
        revenue = int(credits or 0) * rate if job.status == "done" else 0
        cost_vnd = round(float(cost.get("usd") or 0) * usd_vnd)
        item = {"revenue_vnd": revenue, "cost_vnd": cost_vnd, "margin_vnd": revenue - cost_vnd}
        for key, value in item.items():
            total[key] += value
        jobs.append({"id": str(job.id), "workspace_name": name, "recipe_id": job.recipe_id, "status": job.status,
                     "gpu_seconds": cost.get("gpu_seconds") or 0, "created_at": job.created_at.isoformat(), **item})
    return {"days": days, "job_count": len(jobs), "total": total, "jobs": jobs[:LIMIT]}


BUSINESS_RANGES = (1, 7, 30)
VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


@router.get("/business", summary="Kinh doanh: doanh thu, chi phí, lãi gộp, video lỗi, theo ngày và theo shop")
def business(days: int = Query(7), admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Doanh thu tính như /costs (credit đã trừ của job xong × giá credit), gắn vào ngày tạo job.
    `cash_in_vnd`: tiền khách chuyển khoản trong kỳ (gói và nạp lẻ), để đối chiếu dòng tiền."""
    if days not in BUSINESS_RANGES:
        raise HTTPException(422, "Chỉ xem được hôm nay, 7 ngày hoặc 30 ngày")
    rate, usd_vnd = credit.price_table()["vnd_per_credit"], load_prices()["usd_to_vnd"]
    first = datetime.now(VN_TZ).date() - timedelta(days=days - 1)
    since = datetime.combine(first, datetime.min.time(), VN_TZ)
    spent = (select(CreditLedger.job_id, (-func.sum(CreditLedger.delta)).label("credits"))
             .where(CreditLedger.job_id.is_not(None)).group_by(CreditLedger.job_id).subquery())
    rows = db.execute(select(Job, Workspace.name, spent.c.credits).join(Workspace, Workspace.id == Job.workspace_id)
                      .outerjoin(spent, spent.c.job_id == Job.id)
                      .where(Job.created_at >= since, Job.status.in_(("done", "failed")))).all()
    zero = {"revenue_vnd": 0, "cost_vnd": 0, "margin_vnd": 0}
    series = {(first + timedelta(days=i)).isoformat(): dict(zero) for i in range(days)}
    shops: dict[str, dict] = {}
    total = {**zero, "done_jobs": 0, "failed_jobs": 0}
    for job, name, credits in rows:
        revenue = int(credits or 0) * rate if job.status == "done" else 0
        cost_vnd = round(float(_job_cost(job.workspace_id, job.id).get("usd") or 0) * usd_vnd)
        item = {"revenue_vnd": revenue, "cost_vnd": cost_vnd, "margin_vnd": revenue - cost_vnd}
        day_key = job.created_at.astimezone(VN_TZ).date().isoformat()
        shop = shops.setdefault(str(job.workspace_id), {"workspace_id": str(job.workspace_id), "name": name,
                                                        "jobs": 0, **zero})
        shop["jobs"] += 1
        for key, value in item.items():
            total[key] += value
            shop[key] += value
            if day_key in series:
                series[day_key][key] += value
        total["done_jobs" if job.status == "done" else "failed_jobs"] += 1
    cash = db.scalar(select(func.coalesce(func.sum(Payment.amount_vnd), 0))
                     .where(Payment.status == "paid", Payment.paid_at >= since))
    return {"days": days, "total": {**total, "cash_in_vnd": int(cash)},
            "series": [{"date": d, **v} for d, v in series.items()],
            "shops": sorted(shops.values(), key=lambda x: x["margin_vnd"], reverse=True)[:LIMIT]}


@router.get("/gpu", summary="Trạng thái máy GPU (RunPod)")
def gpu_status(admin: User = Depends(require_admin)):
    from app.xvai import gpu_pod

    return gpu_pod.status_view()


@router.post("/gpu/stop", summary="Tắt máy GPU ngay (chỉ Stop, không xóa ổ đĩa)")
def gpu_stop(admin: User = Depends(require_admin)):
    from app.xvai import gpu_pod

    try:
        gpu_pod.stop_now()
    except gpu_pod.PodError as err:
        raise HTTPException(409, str(err)) from None
    return gpu_pod.status_view()


@router.get("/users", summary="Tìm tài khoản theo email")
def users(q: str = "", admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    q = unicodedata.normalize("NFC", q).strip().lower()
    stmt = select(User).order_by(User.created_at.desc()).limit(LIMIT)
    if q:
        stmt = stmt.where(func.lower(User.email).contains(q, autoescape=True))
    out = []
    for u in db.scalars(stmt).all():
        rows = db.execute(select(Workspace, Wallet.balance).join(Membership, Membership.workspace_id == Workspace.id)
                          .join(Wallet, Wallet.workspace_id == Workspace.id).where(Membership.user_id == u.id)
                          .order_by(Workspace.created_at)).all()
        out.append({"id": str(u.id), "email": u.email, "role": u.role, "locked": u.locked_at is not None,
                    "workspaces": [{"id": str(w.id), "name": w.name, "balance": b} for w, b in rows]})
    return {"users": out}


@router.post("/grant", summary="Tặng (hoặc trừ) credit cho một shop")
def grant(body: GrantRequest, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    note = unicodedata.normalize("NFC", body.note).strip()[:200]
    if body.amount == 0 or not note:
        raise HTTPException(422, "Cần số credit khác 0 và lý do")
    ws = _workspace(db, body.workspace_id)
    try:
        credit.grant(db, ws.id, body.amount, note, admin.id)
    except credit.InsufficientCredit as err:
        db.rollback()
        raise HTTPException(409, f"Shop chỉ còn {err.balance} credit, không trừ được {err.needed}") from None
    db.commit()
    logger.info("admin {} tặng {} credit cho workspace {}", admin.id, body.amount, ws.id)
    return {"workspace_id": str(ws.id), "balance": credit.balance_of(db, ws.id)}


@router.post("/users/{uid}/lock", summary="Khóa hoặc mở khóa tài khoản")
def lock(uid: str, body: LockRequest, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.get(User, parse_uuid(uid, "Không tìm thấy tài khoản"))
    if user is None:
        raise HTTPException(404, "Không tìm thấy tài khoản")
    if user.id == admin.id:
        raise HTTPException(409, "Không tự khóa tài khoản của mình")
    user.locked_at = datetime.now(UTC) if body.locked else None
    db.commit()
    logger.info("admin {} {} tài khoản {}", admin.id, "khóa" if body.locked else "mở khóa", user.id)
    return {"id": str(user.id), "locked": user.locked_at is not None}


@router.post("/payments/{pid}/resolve", summary="Đối soát: cộng credit hoặc mở gói cho giao dịch chờ xử lý")
def resolve(pid: str, body: ResolveRequest, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    pay = db.scalar(select(Payment).where(Payment.id == parse_uuid(pid, "Không tìm thấy giao dịch")).with_for_update())
    if pay is None:
        raise HTTPException(404, "Không tìm thấy giao dịch")
    if pay.status != "review":
        raise HTTPException(409, "Giao dịch này đã được xử lý")
    credits = body.credits
    if body.plan_id:
        try:
            credits = int(plans.get(body.plan_id)["credits"])
        except plans.UnknownPlan:
            raise HTTPException(422, "Không có gói này") from None
    if credits <= 0:
        raise HTTPException(422, "Số credit phải lớn hơn 0")
    ws = _workspace(db, body.workspace_id)
    pay.workspace_id, pay.credits, pay.plan_id = ws.id, credits, body.plan_id
    pay.status, pay.paid_at = "paid", datetime.now(UTC)
    payments.apply_paid(db, pay)
    db.commit()
    logger.info("admin {} đối soát giao dịch {} -> workspace {} ({} credit)", admin.id, pay.id, ws.id, credits)
    return {"id": str(pay.id), "status": pay.status, "balance": credit.balance_of(db, ws.id)}
