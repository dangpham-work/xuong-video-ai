"""Thành viên shop (T6.9): /api/app/w/{wid}/members, /invites; nhận lời mời ở /api/app/invites/accept."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Body, Depends, HTTPException, Response
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.xvai.saas import mailer, members
from app.xvai.saas.deps import current_user, get_db
from app.xvai.saas.models import Invite, User
from app.xvai.saas.routes_auth import _clean_email
from app.xvai.saas.scope import WorkspaceScope, require_member

router = APIRouter(prefix="/api/app", tags=["Xưởng: thành viên"])

OWNER_ONLY = "Chỉ chủ shop quản lý thành viên"


def _owner(scope: WorkspaceScope) -> WorkspaceScope:
    if scope.role != "owner":
        raise HTTPException(403, OWNER_ONLY)
    return scope


def _call(fn, *args):
    try:
        return fn(*args)
    except members.MemberError as err:
        raise HTTPException(err.status, err.message) from None


@router.get("/w/{wid}/members", summary="Thành viên và lời mời còn hạn của shop")
def list_members(scope: WorkspaceScope = Depends(require_member)):
    return members.listing(scope.db, scope.workspace_id)


@router.post("/w/{wid}/invites", status_code=201, summary="Mời người vào shop qua email (chủ shop)")
def create_invite(tasks: BackgroundTasks, body: dict = Body(...), scope: WorkspaceScope = Depends(require_member)):
    _owner(scope)
    try:
        email = _clean_email(str(body.get("email") or ""))
    except HTTPException:
        raise HTTPException(422, "Email không hợp lệ") from None
    inv, token = _call(members.create_invite, scope.db, scope.workspace_id, scope.user.id, email,
                       str(body.get("role") or ""))
    scope.db.commit()
    role = members.settings()["roles"][inv.role]
    tasks.add_task(mailer.send_quietly, email, f"Bạn được mời vào shop {scope.workspace.name} trên Xưởng Video AI", (
        f"Chào bạn,\n\n{scope.user.email} mời bạn vào shop \"{scope.workspace.name}\" với vai trò {role}.\n"
        f"Đăng nhập (hoặc đăng ký) bằng đúng email này rồi bấm link:\n\n{mailer.link('/moi', token)}\n\n"
        f"Link hết hạn sau {members.settings()['invite_days']} ngày."))
    return {"id": str(inv.id), "email": inv.email, "role": inv.role, "expires_at": inv.expires_at.isoformat()}


@router.delete("/w/{wid}/invites/{invite_id}", status_code=204, summary="Hủy lời mời (chủ shop)")
def revoke_invite(invite_id: str, scope: WorkspaceScope = Depends(require_member)):
    _owner(scope)
    try:
        iid = uuid.UUID(invite_id)
    except ValueError:
        raise HTTPException(404, "Không có lời mời này") from None
    scope.db.execute(delete(Invite).where(Invite.id == iid, Invite.workspace_id == scope.workspace_id))
    scope.db.commit()
    return Response(status_code=204)


@router.patch("/w/{wid}/members/{user_id}", summary="Đổi vai trò thành viên (chủ shop)")
def change_role(user_id: str, body: dict = Body(...), scope: WorkspaceScope = Depends(require_member)):
    _owner(scope)
    _call(members.set_role, scope.db, scope.workspace_id, scope.user.id, user_id, str(body.get("role") or ""))
    scope.db.commit()
    return members.listing(scope.db, scope.workspace_id)


@router.delete("/w/{wid}/members/{user_id}", status_code=204, summary="Gỡ thành viên khỏi shop (chủ shop)")
def remove_member(user_id: str, scope: WorkspaceScope = Depends(require_member)):
    _owner(scope)
    _call(members.remove, scope.db, scope.workspace_id, scope.user.id, user_id)
    scope.db.commit()
    return Response(status_code=204)


@router.post("/invites/accept", summary="Nhận lời mời vào shop (đăng nhập đúng email được mời)")
def accept_invite(body: dict = Body(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    wid = _call(members.accept, db, user, str(body.get("token") or ""))
    db.commit()
    return {"workspace_id": str(wid)}
