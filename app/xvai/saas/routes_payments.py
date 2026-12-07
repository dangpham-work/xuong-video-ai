"""Nạp credit bằng VietQR và webhook Sepay: /api/app (T2.5)."""

from __future__ import annotations

import hmac
import os

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.xvai.saas import payments
from app.xvai.saas.deps import get_db
from app.xvai.saas.models import Payment
from app.xvai.saas.scope import WorkspaceScope, parse_uuid, require_member
from app.xvai.saas.vietqr import vietqr_payload

router = APIRouter(prefix="/api/app", tags=["Xưởng: nạp credit"])


class TopupRequest(BaseModel):
    package_id: str


def _bank() -> dict:
    bank = {"bin": os.environ.get("XVAI_BANK_BIN", ""), "account": os.environ.get("XVAI_BANK_ACCOUNT", ""),
            "name": os.environ.get("XVAI_BANK_ACCOUNT_NAME", "")}
    if not bank["bin"] or not bank["account"]:
        raise HTTPException(503, "Máy chủ chưa cấu hình tài khoản nhận tiền")
    return bank


def _view(pay: Payment, bank: dict | None = None) -> dict:
    out = {"id": str(pay.id), "code": pay.code, "amount_vnd": pay.amount_vnd, "credits": pay.credits,
           "status": pay.status, "expires_at": payments.expires_at(pay).isoformat()}
    if bank:
        out["bank"] = bank
        out["qr_payload"] = vietqr_payload(bank["bin"], bank["account"], pay.amount_vnd, pay.code)
    return out


@router.get("/topup-packages", summary="Các gói nạp")
def list_packages():
    return {"packages": payments.settings()["packages"]}


@router.post("/w/{wid}/topups", status_code=201, summary="Tạo lệnh nạp: mã nạp và chuỗi VietQR")
def create_topup(body: TopupRequest, scope: WorkspaceScope = Depends(require_member)):
    bank = _bank()
    try:
        pay = payments.create_topup(scope.db, scope.workspace_id, body.package_id)
    except payments.UnknownPackage:
        raise HTTPException(422, "Không có gói nạp này") from None
    scope.db.commit()
    return _view(pay, bank)


@router.get("/w/{wid}/topups/{topup_id}", summary="Trạng thái lệnh nạp")
def get_topup(topup_id: str, scope: WorkspaceScope = Depends(require_member)):
    pid = parse_uuid(topup_id, "Không có lệnh nạp này")
    pay = scope.db.scalar(select(Payment).where(Payment.id == pid, Payment.workspace_id == scope.workspace_id))
    if pay is None:
        raise HTTPException(404, "Không có lệnh nạp này")
    return _view(pay, _bank() if pay.status == "pending" else None)


@router.post("/webhooks/sepay", summary="Webhook Sepay báo có giao dịch")
async def sepay_webhook(request: Request, db: Session = Depends(get_db)):
    expected = os.environ.get("XVAI_SEPAY_API_KEY", "")
    if not expected:
        raise HTTPException(503, "Máy chủ chưa cấu hình khóa webhook")
    got = request.headers.get("authorization", "")
    if not hmac.compare_digest(got.encode(), f"Apikey {expected}".encode()):
        raise HTTPException(401, "Sai khóa webhook")
    try:
        payload = await request.json()
    except ValueError:
        raise HTTPException(400, "Dữ liệu không phải JSON") from None
    result = payments.handle_webhook(db, payload if isinstance(payload, dict) else {})
    db.commit()
    return {"success": True, "result": result}
