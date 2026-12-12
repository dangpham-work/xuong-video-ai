"""Gói tháng và dùng thử (T4.1, T4.2; cấu hình `config/xvai/goi.yaml`).

Gói gắn với workspace: `plan_id` là gói gần nhất, `plan_expires_at` là lúc hết hạn. Còn hạn mới
tạo được video mới; hết hạn vẫn vào xem, tải video cũ, và credit còn nguyên.
"""

from __future__ import annotations

import hashlib
import math
import uuid
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path

import yaml
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.xvai.saas import credit
from app.xvai.saas.models import Membership, TrialClaim, User, Workspace

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "goi.yaml"
_GMAIL = ("gmail.com", "googlemail.com")


class UnknownPlan(ValueError):
    pass


@lru_cache(maxsize=1)
def settings() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def get(plan_id: str | None, selling_only: bool = False) -> dict:
    for p in settings()["plans"]:
        if p["id"] == plan_id and (p["selling"] or not selling_only):
            return p
    raise UnknownPlan(plan_id)


def selling() -> list[dict]:
    keys = ("id", "name", "amount_vnd", "credits", "own_ai_key")
    return [{k: p[k] for k in keys} for p in settings()["plans"] if p["selling"]]


def _name(plan_id: str | None) -> str | None:
    if plan_id is None:
        return None
    if plan_id == settings()["trial"]["id"]:
        return settings()["trial"]["name"]
    try:
        return get(plan_id)["name"]
    except UnknownPlan:
        return plan_id


def is_active(ws: Workspace) -> bool:
    return ws.plan_expires_at is not None and ws.plan_expires_at > datetime.now(UTC)


def blocked_reason(ws: Workspace) -> str | None:
    """Câu báo khi shop chưa được tạo video mới; None nếu gói còn hạn."""
    if is_active(ws):
        return None
    if ws.plan_expires_at is None:
        return "Shop chưa có gói. Chọn gói để bắt đầu làm video."
    return "Gói của shop đã hết hạn. Hãy gia hạn để làm video mới, credit còn lại vẫn giữ nguyên."


def view(ws: Workspace) -> dict:
    left = ws.plan_expires_at - datetime.now(UTC) if is_active(ws) else timedelta(0)
    return {"plan_days_left": math.ceil(left / timedelta(days=1)),
            "plan_id": ws.plan_id, "plan_name": _name(ws.plan_id), "plan_active": is_active(ws),
            "plan_expires_at": ws.plan_expires_at.isoformat() if ws.plan_expires_at else None}


def _extend(db: Session, workspace_id: uuid.UUID, plan_id: str, days: int) -> Workspace:
    # populate_existing: đọc lại hạn gói sau khi có khóa, để hai lần gia hạn song song không mất ngày.
    ws = db.scalar(select(Workspace).where(Workspace.id == workspace_id).with_for_update()
                   .execution_options(populate_existing=True))
    now = datetime.now(UTC)
    start = max(now, ws.plan_expires_at) if ws.plan_expires_at else now
    ws.plan_id, ws.plan_expires_at = plan_id, start + timedelta(days=days)
    return ws


def activate(db: Session, workspace_id: uuid.UUID, plan_id: str, credits: int, payment_id: uuid.UUID) -> None:
    """Mở hoặc gia hạn gói đã trả tiền và cộng credit kèm theo, trong giao dịch database của người gọi."""
    ws = _extend(db, workspace_id, plan_id, int(settings()["plan_days"]))
    ws.plan = "thang"  # video lưu theo hạn của gói tháng (luu_tru.yaml), kể cả sau khi gói hết hạn
    db.flush()
    credit.topup(db, workspace_id, credits, payment_id=payment_id, note=f"Gói {_name(plan_id)}")


def _mailbox(email: str) -> str:
    """Băm của hộp thư thật: bỏ phần sau dấu +, và dấu chấm với Gmail, để một hộp thư chỉ thử một lần."""
    local, _, domain = email.strip().lower().rpartition("@")
    local = local.split("+", 1)[0]
    if domain in _GMAIL:
        local, domain = local.replace(".", ""), _GMAIL[0]
    return hashlib.sha256(f"{local}@{domain}".encode()).hexdigest()


def start_trial(db: Session, user: User) -> bool:
    """Mở dùng thử cho shop đầu tiên của người dùng; trả False nếu hộp thư này đã dùng thử."""
    claimed = db.execute(insert(TrialClaim).values(mailbox=_mailbox(user.email)).on_conflict_do_nothing()
                         .returning(TrialClaim.mailbox)).scalar()
    if claimed is None:
        return False
    ws = db.scalar(select(Workspace).join(Membership, Membership.workspace_id == Workspace.id)
                   .where(Membership.user_id == user.id, Membership.role == "owner")
                   .order_by(Workspace.created_at).limit(1))
    if ws is None or ws.plan_id is not None:  # đã mua gói trước khi xác thực: không đè gói trả tiền
        return False
    trial = settings()["trial"]
    _extend(db, ws.id, trial["id"], int(trial["days"]))
    db.flush()
    credit.trial(db, ws.id, int(trial["credits"]), note=trial["name"])
    return True
