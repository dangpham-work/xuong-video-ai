"""Trang nhà phát triển trên web (T5.1): quản lý khóa API, khóa bí mật webhook, bảng giá công khai.

Các route ở đây dùng phiên đăng nhập (cookie). Route gọi bằng khóa API nằm ở `/api/open/v1` (T5.2).
Chỉ chủ shop tạo, thu hồi khóa, xem và đổi khóa bí mật webhook; thành viên chỉ xem danh sách.
"""

from __future__ import annotations

import unicodedata
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import func, select

from app.xvai.api import list_recipes
from app.xvai.saas import api_keys, credit, webhooks
from app.xvai.saas.models import ApiCallLog, ApiKey, WebhookDelivery, Workspace
from app.xvai.saas.routes_jobs import _hidden
from app.xvai.saas.scope import WorkspaceScope, parse_uuid, require_member

router = APIRouter(prefix="/api/app", tags=["Xưởng: nhà phát triển"])

NOT_FOUND_KEY = "Không có khóa này"
NOT_FOUND_DELIVERY = "Không có lần gửi này"
OWNER_ONLY = "Chỉ chủ shop mới làm được việc này"
NO_ROOT = "Máy chủ chưa cấu hình khóa gốc cho webhook (XVAI_WEBHOOK_SECRET)"


class NewKey(BaseModel):
    name: str


def _owner(scope: WorkspaceScope) -> None:
    if scope.role != "owner":
        raise HTTPException(403, OWNER_ONLY)


@router.get("/w/{wid}/api-keys", summary="Khóa API của shop và shop có được dùng API không")
def list_keys(scope: WorkspaceScope = Depends(require_member)):
    rows = scope.db.scalars(select(ApiKey).where(ApiKey.workspace_id == scope.workspace_id)
                            .order_by(ApiKey.created_at.desc())).all()
    reason = api_keys.blocked_reason(scope.workspace)
    cfg = api_keys.settings()
    calls = scope.db.scalars(select(ApiCallLog).where(ApiCallLog.workspace_id == scope.workspace_id)
                             .order_by(ApiCallLog.id.desc()).limit(int(cfg["recent_calls_shown"]))).all()
    month_start = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    month = scope.db.scalar(select(func.count(ApiCallLog.id)).where(
        ApiCallLog.workspace_id == scope.workspace_id, ApiCallLog.created_at >= month_start))
    return {"keys": [api_keys.view(r) for r in rows], "allowed": reason is None, "reason": reason,
            "role": scope.role, "max_active": cfg["max_active_keys"], "concurrency": cfg["concurrency"],
            "recent_calls": [{"method": c.method, "path": c.path, "status": c.status, "duration_ms": c.duration_ms,
                              "created_at": c.created_at.isoformat()} for c in calls],
            "calls_this_month": month}


@router.post("/w/{wid}/api-keys", status_code=201, summary="Tạo khóa API (khóa chỉ trả về một lần)")
def create_key(body: NewKey, scope: WorkspaceScope = Depends(require_member)):
    _owner(scope)
    name = unicodedata.normalize("NFC", body.name).strip()[:64]
    if not name:
        raise HTTPException(422, "Hãy đặt tên cho khóa, ví dụ \"Máy chủ shop\"")
    try:
        row, secret = api_keys.create(scope.db, scope.workspace, scope.user.id, name)
    except api_keys.PlanNotAllowed:
        raise HTTPException(403, api_keys.blocked_reason(scope.workspace)) from None
    except api_keys.TooManyKeys:
        raise HTTPException(409, f"Mỗi shop có tối đa {api_keys.settings()['max_active_keys']} khóa đang dùng. "
                                 "Thu hồi một khóa cũ rồi tạo lại.") from None
    scope.db.commit()
    return {"key": api_keys.view(row), "secret": secret}


@router.delete("/w/{wid}/api-keys/{key_id}", status_code=204, summary="Thu hồi khóa API")
def revoke_key(key_id: str, scope: WorkspaceScope = Depends(require_member)):
    kid = parse_uuid(key_id, NOT_FOUND_KEY)
    row = scope.db.scalar(select(ApiKey).where(ApiKey.id == kid, ApiKey.workspace_id == scope.workspace_id))
    if row is None:
        raise HTTPException(404, NOT_FOUND_KEY)
    _owner(scope)
    if row.revoked_at is None:
        row.revoked_at = datetime.now(UTC)
        scope.db.commit()
    return Response(status_code=204)


def _secret(ws: Workspace) -> str:
    try:
        return api_keys.webhook_secret(ws)
    except api_keys.WebhookNotConfigured:
        raise HTTPException(503, NO_ROOT) from None


@router.get("/w/{wid}/webhook", summary="Khóa bí mật (đã che) và 50 lần gửi webhook gần nhất")
def webhook_info(scope: WorkspaceScope = Depends(require_member)):
    ws = scope.workspace
    rows = scope.db.scalars(select(WebhookDelivery).where(WebhookDelivery.workspace_id == scope.workspace_id)
                            .order_by(WebhookDelivery.created_at.desc()).limit(50)).all()
    try:
        hint = api_keys.webhook_hint(api_keys.webhook_secret(ws))
    except api_keys.WebhookNotConfigured:
        hint = None
    return {"secret_hint": hint, "rotated_at": ws.webhook_rotated_at.isoformat() if ws.webhook_rotated_at else None,
            "retry_minutes": api_keys.settings()["webhook_retry_minutes"], "role": scope.role,
            "deliveries": [_delivery(d) for d in rows]}


def _delivery(d: WebhookDelivery) -> dict:
    return {"id": str(d.id), "event": d.event, "job_id": str(d.job_id) if d.job_id else None, "url": d.url,
            "status": d.status, "attempts": d.attempts, "response_code": d.response_code,
            "duration_ms": d.duration_ms, "payload": d.payload,
            "next_attempt_at": d.next_attempt_at.isoformat() if d.next_attempt_at else None,
            "created_at": d.created_at.isoformat()}


class TestEvent(BaseModel):
    url: str


def _send_now(scope: WorkspaceScope, row: WebhookDelivery) -> dict:
    try:
        webhooks.send(scope.db, row, retry=False)
    except api_keys.WebhookNotConfigured:
        scope.db.rollback()
        raise HTTPException(503, NO_ROOT) from None
    scope.db.commit()
    return {"delivery": _delivery(row)}


@router.post("/w/{wid}/webhook/test", summary="Gửi sự kiện thử `ping` tới một địa chỉ (gửi ngay, không gửi lại)")
def send_test(body: TestEvent, scope: WorkspaceScope = Depends(require_member)):
    _owner(scope)
    url = body.url.strip()
    try:
        webhooks.check_url(url)
    except webhooks.UnsafeUrl as bad:
        raise HTTPException(422, str(bad)) from None
    payload = {"event": "ping", "job_id": None, "status": None, "files": [],
               "created_at": datetime.now(UTC).isoformat()}
    return _send_now(scope, webhooks.new_delivery(scope.db, scope.workspace_id, url, "ping", payload))


@router.post("/w/{wid}/webhook/deliveries/{delivery_id}/resend", summary="Gửi lại một lần gửi (đúng thân cũ, gửi ngay)")
def resend(delivery_id: str, scope: WorkspaceScope = Depends(require_member)):
    did = parse_uuid(delivery_id, NOT_FOUND_DELIVERY)
    old = scope.db.scalar(select(WebhookDelivery).where(WebhookDelivery.id == did,
                                                        WebhookDelivery.workspace_id == scope.workspace_id))
    if old is None:
        raise HTTPException(404, NOT_FOUND_DELIVERY)
    _owner(scope)
    row = webhooks.new_delivery(scope.db, scope.workspace_id, old.url, old.event, old.payload or {}, old.job_id)
    return _send_now(scope, row)


@router.post("/w/{wid}/webhook/reveal", summary="Xem khóa bí mật webhook đầy đủ")
def reveal_secret(scope: WorkspaceScope = Depends(require_member)):
    _owner(scope)
    return {"secret": _secret(scope.workspace)}


@router.post("/w/{wid}/webhook/rotate", summary="Đổi khóa bí mật webhook (khóa cũ hết hiệu lực ngay)")
def rotate_secret(scope: WorkspaceScope = Depends(require_member)):
    _owner(scope)
    ws = scope.db.scalar(select(Workspace).where(Workspace.id == scope.workspace_id).with_for_update())
    _secret(ws)  # báo 503 trước khi đổi nếu máy chủ chưa cấu hình
    ws.webhook_secret_version += 1
    ws.webhook_rotated_at = datetime.now(UTC)
    scope.db.commit()
    return {"secret": _secret(ws), "rotated_at": ws.webhook_rotated_at.isoformat()}


@router.get("/recipe-prices", summary="Giá credit của các công thức đang bán (công khai, cho trang Tài liệu API)")
def recipe_prices():
    table = credit.price_table()
    rows = []
    for r in list_recipes()["recipes"]:
        price = table["recipes"].get(r["id"])
        if r["id"] in _hidden() or price is None:
            continue
        rows.append({"id": r["id"], "title": r["title"], "base": price["base"],
                     "per_extra_30s": price["per_extra_30s"],
                     "example_3x30s": credit.estimate(r["id"], {"variants": 3, "duration": 30})})
    return {"recipes": rows, "vnd_per_credit": table["vnd_per_credit"]}
