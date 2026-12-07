"""Đăng ký, đăng nhập, đăng xuất, thông tin tài khoản: /api/app/auth (T2.2)."""

from __future__ import annotations

import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.xvai.saas import auth
from app.xvai.saas.deps import current_user, get_db, is_dev, session_token
from app.xvai.saas.models import Membership, User, Wallet, Workspace

router = APIRouter(prefix="/api/app/auth", tags=["Xưởng: tài khoản"])

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
WRONG_LOGIN = "Email hoặc mật khẩu không đúng"


class Credentials(BaseModel):
    email: str
    password: str


class Registration(Credentials):
    workspace_name: str | None = None


def _clean_email(raw: str) -> str:
    email = unicodedata.normalize("NFC", raw).strip().lower()
    if len(email) > 254 or not _EMAIL.match(email):
        raise HTTPException(422, "Email không hợp lệ")
    return email


def _check_password(password: str) -> None:
    conf = auth.settings()
    if len(password) < int(conf["password_min_length"]):
        raise HTTPException(422, f"Mật khẩu cần ít nhất {conf['password_min_length']} ký tự")
    if len(password) > int(conf["password_max_length"]):
        raise HTTPException(422, f"Mật khẩu dài tối đa {conf['password_max_length']} ký tự")


def _set_cookie(response: Response, token: str) -> None:
    conf = auth.settings()
    response.set_cookie(conf["cookie_name"], token, max_age=int(conf["session_days"]) * 86400,
                        httponly=True, secure=not is_dev(), samesite="lax", path="/")


def _me(db: Session, user: User) -> dict:
    rows = db.execute(
        select(Workspace, Membership.role, Wallet.balance)
        .join(Membership, Membership.workspace_id == Workspace.id)
        .join(Wallet, Wallet.workspace_id == Workspace.id)
        .where(Membership.user_id == user.id)
        .order_by(Workspace.created_at)
    ).all()
    return {"id": str(user.id), "email": user.email, "role": user.role,
            "workspaces": [{"id": str(ws.id), "name": ws.name, "plan": ws.plan, "role": role, "balance": balance}
                           for ws, role, balance in rows]}


@router.post("/register", status_code=201, summary="Đăng ký (tạo luôn một workspace và ví 0 credit)")
def register(body: Registration, response: Response, db: Session = Depends(get_db)):
    email = _clean_email(body.email)
    _check_password(body.password)
    name = unicodedata.normalize("NFC", (body.workspace_name or "").strip())[:120]
    user = User(email=email, password_hash=auth.hash_password(body.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email này đã được dùng") from None
    ws = Workspace(name=name or auth.settings()["default_workspace_name"])
    db.add(ws)
    db.flush()
    db.add_all([Membership(user_id=user.id, workspace_id=ws.id, role="owner"),
                Wallet(workspace_id=ws.id, balance=0)])
    db.flush()
    token = auth.new_session(db, user)
    db.commit()  # commit trước khi trả cookie, để cookie không trỏ tới phiên chưa lưu
    _set_cookie(response, token)
    return _me(db, user)


@router.post("/login", summary="Đăng nhập")
def login(body: Credentials, request: Request, response: Response, db: Session = Depends(get_db)):
    email = unicodedata.normalize("NFC", body.email).strip().lower()
    key = f"{email}|{request.client.host if request.client else '-'}"
    if auth.login_limiter.blocked(key):
        minutes = auth.settings()["login_window_minutes"]
        raise HTTPException(429, f"Đăng nhập sai quá nhiều lần, hãy thử lại sau {minutes} phút")
    user = db.scalar(select(User).where(User.email == email))
    if not auth.verify_password(user.password_hash if user else None, body.password):
        auth.login_limiter.fail(key)
        raise HTTPException(401, WRONG_LOGIN)
    if user.locked_at is not None:
        raise HTTPException(423, "Tài khoản đang bị khóa, hãy liên hệ quản trị viên")
    auth.login_limiter.clear(key)
    token = auth.new_session(db, user)
    db.commit()  # commit trước khi trả cookie, để cookie không trỏ tới phiên chưa lưu
    _set_cookie(response, token)
    return _me(db, user)


@router.post("/logout", status_code=204, summary="Đăng xuất")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    auth.revoke_session(db, session_token(request))
    db.commit()
    response.delete_cookie(auth.settings()["cookie_name"], path="/")
    response.status_code = 204
    return response


@router.get("/me", summary="Tài khoản đang đăng nhập và các workspace")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _me(db, user)
