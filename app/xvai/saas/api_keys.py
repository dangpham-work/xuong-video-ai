"""Khóa API của đối tác và khóa bí mật webhook (Kế hoạch 5, T5.1; cấu hình `config/xvai/api_doi_tac.yaml`).

- Khóa có dạng `xv_live_` + 32 ký tự, chỉ trả về một lần lúc tạo. Database giữ SHA-256 của khóa
  (tra cứu bằng chỉ mục duy nhất) và `hint` để người dùng nhận ra khóa. Không ghi khóa vào log.
- Khóa chỉ dùng được khi gói của shop còn hạn và nằm trong `allowed_plans`.
- Khóa bí mật webhook không lưu ở đâu cả: suy ra bằng HMAC từ `XVAI_WEBHOOK_SECRET` (biến môi trường của
  máy chủ), id workspace và `webhook_secret_version`. Đổi khóa thì tăng phiên bản.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path

import yaml
from fastapi import Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.xvai.saas import plans
from app.xvai.saas.deps import get_db
from app.xvai.saas.models import ApiKey, Workspace

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "api_doi_tac.yaml"
WEBHOOK_ROOT_ENV = "XVAI_WEBHOOK_SECRET"
_MIN_ROOT_LEN = 32


class PlanNotAllowed(Exception):
    pass


class TooManyKeys(Exception):
    pass


class WebhookNotConfigured(Exception):
    pass


@lru_cache(maxsize=1)
def settings() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def hash_key(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def blocked_reason(ws: Workspace) -> str | None:
    """Câu báo khi shop chưa được dùng API; None nếu được."""
    if not plans.is_active(ws):
        return "Gói của shop chưa có hoặc đã hết hạn. Gia hạn gói để dùng API."
    if ws.plan_id not in settings()["allowed_plans"]:
        return f"API chỉ có ở gói {settings()['allowed_plans_label']}. Nâng gói để tạo khóa."
    return None


def active_count(db: Session, workspace_id: uuid.UUID) -> int:
    return db.scalar(select(func.count()).select_from(ApiKey)
                     .where(ApiKey.workspace_id == workspace_id, ApiKey.revoked_at.is_(None)))


def create(db: Session, ws: Workspace, user_id: uuid.UUID, name: str) -> tuple[ApiKey, str]:
    """Tạo khóa mới. Trả về (dòng database, khóa gốc); khóa gốc không được lưu ở đâu."""
    if blocked_reason(ws):
        raise PlanNotAllowed
    # Khóa dòng workspace để hai lần tạo cùng lúc không vượt giới hạn.
    db.scalar(select(Workspace.id).where(Workspace.id == ws.id).with_for_update())
    if active_count(db, ws.id) >= settings()["max_active_keys"]:
        raise TooManyKeys
    prefix = settings()["key_prefix"]
    secret = prefix + secrets.token_urlsafe(24)
    row = ApiKey(workspace_id=ws.id, created_by=user_id, name=name, key_hash=hash_key(secret),
                 hint=f"{secret[:len(prefix) + 4]}…{secret[-4:]}")
    db.add(row)
    db.flush()
    return row, secret


def view(row: ApiKey) -> dict:
    iso = lambda d: d.isoformat() if d else None  # noqa: E731
    return {"id": str(row.id), "name": row.name, "hint": row.hint, "created_at": iso(row.created_at),
            "last_used_at": iso(row.last_used_at), "revoked_at": iso(row.revoked_at)}


@dataclass(frozen=True)
class ApiKeyScope:
    workspace_id: uuid.UUID
    key_id: uuid.UUID
    db: Session


def _fail(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status, {"code": code, "message": message})


def _read_key(request: Request) -> str | None:
    auth = request.headers.get("authorization", "")
    if auth[:7].lower() == "bearer ":
        return auth[7:].strip() or None
    return request.headers.get("x-api-key", "").strip() or None


def require_api_key(request: Request, db: Session = Depends(get_db)) -> ApiKeyScope:
    """Dependency cho các route `/api/open/v1` (T5.2): xác thực khóa, kiểm gói, ghi lần dùng gần nhất."""
    secret = _read_key(request)
    if not secret:
        raise _fail(401, "missing_api_key", "Thiếu khóa API. Gửi đầu đề Authorization: Bearer <khóa>.")
    row = db.scalar(select(ApiKey).where(ApiKey.key_hash == hash_key(secret)))
    if row is None or row.revoked_at is not None:
        raise _fail(401, "invalid_api_key", "Khóa API không đúng hoặc đã bị thu hồi.")
    ws = db.get(Workspace, row.workspace_id)
    if not plans.is_active(ws):
        raise _fail(402, "plan_expired", "Gói của shop đã hết hạn. Gia hạn gói để dùng tiếp API.")
    if ws.plan_id not in settings()["allowed_plans"]:
        raise _fail(403, "plan_not_allowed", f"API chỉ có ở gói {settings()['allowed_plans_label']}.")
    now = datetime.now(UTC)
    if row.last_used_at is None or now - row.last_used_at > timedelta(seconds=settings()["last_used_every_seconds"]):
        row.last_used_at = now
        db.commit()
    scope = ApiKeyScope(workspace_id=row.workspace_id, key_id=row.id, db=db)
    request.state.api_key_scope = scope  # để nhật ký gọi (T5.2) biết shop nào gọi
    return scope


def webhook_secret(ws: Workspace) -> str:
    root = os.environ.get(WEBHOOK_ROOT_ENV, "")
    if len(root) < _MIN_ROOT_LEN:
        raise WebhookNotConfigured
    msg = f"webhook:{ws.id}:{ws.webhook_secret_version}".encode()
    mac = hmac.new(root.encode("utf-8"), msg, hashlib.sha256).digest()
    return "whsec_" + base64.urlsafe_b64encode(mac).decode().rstrip("=")


def webhook_hint(secret: str) -> str:
    return f"whsec_{'•' * 24}{secret[-4:]}"
