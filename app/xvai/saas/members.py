"""Thành viên shop và lời mời (T6.9). Không biết HTTP."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path

import yaml
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.xvai.saas.models import Invite, Membership, User

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "thanh_vien.yaml"
INVITE_ROLES = ("member", "viewer")


class MemberError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


@lru_cache(maxsize=1)
def settings() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _now() -> datetime:
    return datetime.now(UTC)


def listing(db: Session, workspace_id: uuid.UUID) -> dict:
    rows = db.execute(select(User.id, User.email, Membership.role).join(Membership, Membership.user_id == User.id)
                      .where(Membership.workspace_id == workspace_id).order_by(User.email)).all()
    order = {"owner": 0, "member": 1, "viewer": 2}
    invites = db.scalars(select(Invite).where(Invite.workspace_id == workspace_id, Invite.expires_at > _now())
                         .order_by(Invite.created_at)).all()
    return {
        "members": sorted(({"user_id": str(uid), "email": email, "role": role} for uid, email, role in rows),
                          key=lambda m: order.get(m["role"], 9)),
        "invites": [{"id": str(i.id), "email": i.email, "role": i.role, "expires_at": i.expires_at.isoformat()}
                    for i in invites],
        "roles": settings()["roles"],
    }


def create_invite(db: Session, workspace_id: uuid.UUID, by: uuid.UUID, email: str, role: str) -> tuple[Invite, str]:
    if role not in INVITE_ROLES:
        raise MemberError(422, "Vai trò không hợp lệ")
    already = db.scalar(select(func.count()).select_from(Membership).join(User, User.id == Membership.user_id)
                        .where(Membership.workspace_id == workspace_id, User.email == email))
    if already:
        raise MemberError(409, "Người này đã ở trong shop")
    db.execute(delete(Invite).where(Invite.workspace_id == workspace_id, Invite.email == email))
    members = db.scalar(select(func.count()).select_from(Membership).where(Membership.workspace_id == workspace_id))
    pending = db.scalar(select(func.count()).select_from(Invite)
                        .where(Invite.workspace_id == workspace_id, Invite.expires_at > _now()))
    if members + pending >= int(settings()["max_members"]):
        raise MemberError(409, f"Shop tối đa {settings()['max_members']} người, kể cả lời mời chưa nhận")
    token = secrets.token_urlsafe(32)
    inv = Invite(workspace_id=workspace_id, email=email, role=role, token_hash=digest(token), invited_by=by,
                 expires_at=_now() + timedelta(days=int(settings()["invite_days"])))
    db.add(inv)
    db.flush()
    return inv, token


def accept(db: Session, user: User, token: str) -> uuid.UUID:
    inv = db.scalar(select(Invite).where(Invite.token_hash == digest(str(token or ""))).with_for_update())
    if inv is None or inv.expires_at <= _now():
        raise MemberError(404, "Lời mời không còn hiệu lực. Hãy nhờ chủ shop mời lại.")
    if inv.email != user.email:
        raise MemberError(403, "Lời mời này gửi cho email khác. Hãy đăng nhập đúng email được mời.")
    exists = db.get(Membership, (user.id, inv.workspace_id))
    if exists is None:
        db.add(Membership(user_id=user.id, workspace_id=inv.workspace_id, role=inv.role))
    workspace_id = inv.workspace_id
    db.delete(inv)
    db.flush()
    return workspace_id


def _member(db: Session, workspace_id: uuid.UUID, user_id: str) -> Membership:
    try:
        uid = uuid.UUID(str(user_id))
    except ValueError:
        raise MemberError(404, "Không có thành viên này") from None
    m = db.get(Membership, (uid, workspace_id))
    if m is None:
        raise MemberError(404, "Không có thành viên này")
    return m


def set_role(db: Session, workspace_id: uuid.UUID, me: uuid.UUID, user_id: str, role: str) -> None:
    if role not in INVITE_ROLES:
        raise MemberError(422, "Vai trò không hợp lệ")
    m = _member(db, workspace_id, user_id)
    if m.user_id == me or m.role == "owner":
        raise MemberError(409, "Không đổi được vai trò của chủ shop")
    m.role = role
    db.flush()


def remove(db: Session, workspace_id: uuid.UUID, me: uuid.UUID, user_id: str) -> None:
    m = _member(db, workspace_id, user_id)
    if m.user_id == me or m.role == "owner":
        raise MemberError(409, "Không gỡ được chủ shop")
    db.delete(m)
    db.flush()
