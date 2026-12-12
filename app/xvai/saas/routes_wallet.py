"""Báo cáo ví (T6.10, Figma khung 13): credit đã dùng theo ngày, xuất CSV lịch sử, phiếu thu.

Phiếu thu chỉ xác nhận shop đã trả tiền; không phải hóa đơn giá trị gia tăng.
"""

from __future__ import annotations

import csv
import io
import uuid
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select

from app.xvai.saas.models import CreditLedger, Payment
from app.xvai.saas.scope import WorkspaceScope, require_member

router = APIRouter(prefix="/api/app", tags=["Xưởng: ví"])

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "vi.yaml"
KIND_VI = {"topup": "Nạp credit", "grant": "Tặng credit", "hold": "Giữ credit cho video",
           "capture": "Video xong", "release": "Hoàn credit"}
NO_PAYMENT = "Không có lần thanh toán này"


@lru_cache(maxsize=1)
def settings() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def _tz() -> ZoneInfo:
    return ZoneInfo(settings()["timezone"])


@router.get("/w/{wid}/wallet/usage", summary="Credit đã dùng mỗi ngày (giữ trừ phần đã hoàn)")
def usage(days: int = Query(14, ge=1), scope: WorkspaceScope = Depends(require_member)):
    if days > int(settings()["usage_days_max"]):
        raise HTTPException(422, f"Tối đa {settings()['usage_days_max']} ngày")
    tz = _tz()
    today = datetime.now(tz).date()
    first = today - timedelta(days=days - 1)
    start = datetime.combine(first, datetime.min.time(), tz)
    rows = scope.db.execute(select(CreditLedger.created_at, CreditLedger.delta).where(
        CreditLedger.workspace_id == scope.workspace_id, CreditLedger.kind.in_(("hold", "release")),
        CreditLedger.created_at >= start)).all()
    used: dict[date, int] = {}
    for when, delta in rows:
        d = when.astimezone(tz).date()
        used[d] = used.get(d, 0) - int(delta)
    series = [{"date": (first + timedelta(days=i)).isoformat(), "used": max(0, used.get(first + timedelta(days=i), 0))}
              for i in range(days)]
    return {"days": series, "total": sum(x["used"] for x in series)}


def _cell(value) -> str:
    """Chặn công thức khi mở bằng Excel (CSV injection): ô bắt đầu bằng = + - @ thì thêm dấu nháy."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") and not text.lstrip("-").isdigit() else text


@router.get("/w/{wid}/wallet/export.csv", summary="Tải lịch sử credit (CSV, mở được bằng Excel)")
def export_csv(scope: WorkspaceScope = Depends(require_member)):
    tz = _tz()
    rows = scope.db.scalars(select(CreditLedger).where(CreditLedger.workspace_id == scope.workspace_id)
                            .order_by(CreditLedger.id.desc()).limit(int(settings()["export_max_rows"]))).all()
    buf = io.StringIO()
    out = csv.writer(buf)
    out.writerow(["Thời gian", "Loại", "Credit", "Mã video", "Ghi chú"])
    for r in rows:
        out.writerow([r.created_at.astimezone(tz).strftime("%d/%m/%Y %H:%M"), KIND_VI.get(r.kind, r.kind),
                      r.delta, r.job_id or "", _cell(r.note)])
    name = f"lich-su-credit-{datetime.now(tz):%Y%m%d}.csv"
    return Response("﻿" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})


def _payment_view(p: Payment) -> dict:
    return {"id": str(p.id), "code": p.code, "amount_vnd": p.amount_vnd, "credits": p.credits, "plan_id": p.plan_id,
            "paid_at": p.paid_at.isoformat() if p.paid_at else None}


@router.get("/w/{wid}/payments", summary="Các lần thanh toán đã nhận")
def payments(scope: WorkspaceScope = Depends(require_member)):
    rows = scope.db.scalars(select(Payment).where(Payment.workspace_id == scope.workspace_id,
                                                  Payment.status == "paid").order_by(Payment.paid_at.desc())).all()
    return {"payments": [_payment_view(p) for p in rows]}


@router.get("/w/{wid}/payments/{payment_id}/receipt", summary="Phiếu thu của một lần thanh toán (in ra PDF)")
def receipt(payment_id: str, scope: WorkspaceScope = Depends(require_member)):
    try:
        pid = uuid.UUID(payment_id)
    except ValueError:
        raise HTTPException(404, NO_PAYMENT) from None
    p = scope.db.scalar(select(Payment).where(Payment.id == pid, Payment.workspace_id == scope.workspace_id,
                                              Payment.status == "paid"))
    if p is None:
        raise HTTPException(404, NO_PAYMENT)
    from app.xvai.saas import plans

    conf = settings()["receipt"]
    paid = (p.paid_at or p.created_at).astimezone(_tz())
    return {**_payment_view(p), "number": f"PT-{paid:%Y%m%d}-{p.code}", "shop_name": scope.workspace.name,
            "item": f"Gói {plans._name(p.plan_id) or p.plan_id}" if p.plan_id else f"Nạp {p.credits} credit",
            "seller": {k: conf[k] for k in ("seller_name", "seller_tax_id", "seller_address", "support_email")},
            "note": conf["note"]}
