"""Lệnh nạp credit và xử lý webhook Sepay (T2.5).

Tài liệu Sepay đọc ngày 08/12/2026: https://docs.sepay.vn/tich-hop-webhooks.html
- Xác thực API Key: header `Authorization: Apikey <khóa>`.
- Trả HTTP 200 kèm `{"success": true}`; Sepay có thể gửi trùng một giao dịch, lọc theo `id`.
Một giao dịch ngân hàng chỉ cộng credit một lần (`payments.provider_tx_id` duy nhất).
Không chắc chắn (sai mã, thiếu tiền, lệnh đã hết hạn hoặc đã trả) thì không tự cộng,
ghi `review` để quản trị viên đối soát.
"""

from __future__ import annotations

import re
import secrets
import string
import uuid
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.xvai.saas import credit, plans
from app.xvai.saas.models import Payment

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "thanh_toan.yaml"
_ALPHABET = string.ascii_uppercase + string.digits
Result = Literal["credited", "duplicate", "review", "ignored"]


class UnknownPackage(ValueError):
    pass


@lru_cache(maxsize=1)
def settings() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def package(package_id: str) -> dict:
    for p in settings()["packages"]:
        if p["id"] == package_id:
            return p
    raise UnknownPackage(package_id)


def _new_code() -> str:
    conf = settings()
    return conf["code_prefix"] + "".join(secrets.choice(_ALPHABET) for _ in range(int(conf["code_length"])))


def create_topup(db: Session, workspace_id: uuid.UUID, package_id: str) -> Payment:
    return _create(db, workspace_id, package(package_id))


def create_plan_order(db: Session, workspace_id: uuid.UUID, plan_id: str) -> Payment:
    """Đơn mua hoặc gia hạn gói. Giá và credit chốt lúc tạo đơn, đổi bảng giá sau đó không ảnh hưởng."""
    return _create(db, workspace_id, plans.get(plan_id, selling_only=True), plan_id)


def apply_paid(db: Session, pay: Payment) -> None:
    """Giao cho khách thứ họ đã trả tiền: mở gói kèm credit, hoặc chỉ cộng credit nạp lẻ."""
    if pay.plan_id:
        plans.activate(db, pay.workspace_id, pay.plan_id, pay.credits, pay.id)
    else:
        credit.topup(db, pay.workspace_id, pay.credits, payment_id=pay.id)


def _create(db: Session, workspace_id: uuid.UUID, p: dict, plan_id: str | None = None) -> Payment:
    for _ in range(5):
        pay = Payment(workspace_id=workspace_id, code=_new_code(), amount_vnd=int(p["amount_vnd"]),
                      credits=int(p["credits"]), plan_id=plan_id)
        try:
            with db.begin_nested():
                db.add(pay)
            return pay
        except IntegrityError:  # trùng mã (rất hiếm): sinh mã khác
            continue
    raise RuntimeError("không sinh được mã nạp duy nhất")


def expires_at(pay: Payment) -> datetime:
    return pay.created_at + timedelta(hours=int(settings()["expires_hours"]))


def find_code(content: str) -> str | None:
    """Tìm mã nạp trong nội dung chuyển khoản; không phân biệt hoa thường, cho phép dấu cách sau tiền tố."""
    conf = settings()
    pattern = rf"{re.escape(conf['code_prefix'])}\s*([A-Z0-9]{{{int(conf['code_length'])}}})(?![A-Z0-9])"
    m = re.search(pattern, (content or "").upper())
    return conf["code_prefix"] + m.group(1) if m else None


def _review(db: Session, tx_id: str, amount: int, raw: dict, pay: Payment | None = None) -> Result:
    if pay is not None and pay.status == "pending":
        pay.status, pay.provider_tx_id, pay.raw = "review", tx_id, raw
    else:
        db.add(Payment(workspace_id=None, code=f"RV{tx_id}"[:16], amount_vnd=max(1, amount), credits=0,
                       status="review", provider_tx_id=tx_id, raw=raw))
    db.flush()
    return "review"


def handle_webhook(db: Session, payload: dict) -> Result:
    if str(payload.get("transferType", "")).lower() != "in":
        return "ignored"
    tx_id = str(payload.get("id", "")).strip()
    if not tx_id:
        return "ignored"
    if db.scalar(select(Payment.id).where(Payment.provider_tx_id == tx_id)) is not None:
        return "duplicate"
    amount = int(payload.get("transferAmount") or 0)
    code = find_code(f"{payload.get('content', '')} {payload.get('code') or ''}")
    pay = db.scalar(select(Payment).where(Payment.code == code).with_for_update()) if code else None
    try:
        with db.begin_nested():
            if pay is None or pay.workspace_id is None:
                return _review(db, tx_id, amount, payload)
            if pay.status != "pending" or amount < pay.amount_vnd or datetime.now(UTC) > expires_at(pay):
                return _review(db, tx_id, amount, payload, pay)
            pay.status, pay.provider_tx_id, pay.raw, pay.paid_at = "paid", tx_id, payload, datetime.now(UTC)
            db.flush()
            apply_paid(db, pay)
            return "credited"
    except IntegrityError:  # cùng giao dịch tới song song: lần sau là trùng
        return "duplicate"
