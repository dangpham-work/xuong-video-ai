"""Quản trị tối thiểu (T2.11): xem job lỗi, tặng credit, khóa tài khoản, đối soát giao dịch.

Chỉ tài khoản `users.role = 'admin'` dùng được (người khác nhận 403). Tạo quản trị viên bằng
`python -m app.xvai.saas.admin promote <email>`; không có đường nào để tự nâng quyền qua API.
Mọi thay đổi credit đi qua sổ credit (`grant`, `topup`), ghi ai làm.
"""

from __future__ import annotations

import unicodedata
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from loguru import logger
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.xvai.saas import credit
from app.xvai.saas.deps import current_user, get_db
from app.xvai.saas.models import Job, Membership, Payment, User, Wallet, Workspace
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
    workspace_id: str
    credits: int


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
                             "workspace_id": str(p.workspace_id) if p.workspace_id else None,
                             "content": str((p.raw or {}).get("content", ""))[:200],
                             "created_at": p.created_at.isoformat()} for p in pays],
    }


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


@router.post("/payments/{pid}/resolve", summary="Đối soát: cộng credit cho giao dịch chờ xử lý")
def resolve(pid: str, body: ResolveRequest, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    pay = db.scalar(select(Payment).where(Payment.id == parse_uuid(pid, "Không tìm thấy giao dịch")).with_for_update())
    if pay is None:
        raise HTTPException(404, "Không tìm thấy giao dịch")
    if pay.status != "review":
        raise HTTPException(409, "Giao dịch này đã được xử lý")
    if body.credits <= 0:
        raise HTTPException(422, "Số credit phải lớn hơn 0")
    ws = _workspace(db, body.workspace_id)
    pay.workspace_id, pay.credits, pay.status, pay.paid_at = ws.id, body.credits, "paid", datetime.now(UTC)
    credit.topup(db, ws.id, body.credits, payment_id=pay.id)
    db.commit()
    logger.info("admin {} đối soát giao dịch {} -> workspace {} ({} credit)", admin.id, pay.id, ws.id, body.credits)
    return {"id": str(pay.id), "status": pay.status, "balance": credit.balance_of(db, ws.id)}
