"""Ví và sổ credit (T2.4, Kế hoạch 2 mục 3.2).

Luật: số dư ví luôn bằng tổng `delta` trong `credit_ledger` của workspace.
- `hold`: trừ ngay khi tạo job (ước tính), để hai job song song không tiêu quá số dư.
- `settle_job`: job xong thì ghi `capture` (thực tế, delta 0) và `release` phần thừa;
  job lỗi thì `release` toàn bộ. Gọi lại bao nhiêu lần cũng chỉ quyết toán một lần.
Mọi thay đổi số dư khóa dòng ví (`SELECT … FOR UPDATE`) trong cùng giao dịch.
"""

from __future__ import annotations

import math
import uuid
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.xvai.pipeline.recipe import RECIPES_DIR, RecipeError, load_recipe
from app.xvai.saas.models import CreditLedger, Job, Wallet

PRICE_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "bang_gia.yaml"
Outcome = Literal["done", "system_error", "input_error"]


class InsufficientCredit(Exception):
    """Số dư không đủ."""

    def __init__(self, needed: int, balance: int):
        super().__init__(f"Cần {needed} credit, số dư còn {balance}")
        self.needed, self.balance = needed, balance


class PriceNotFound(Exception):
    """Công thức chưa có trong bảng giá."""


@lru_cache(maxsize=1)
def price_table() -> dict:
    return yaml.safe_load(PRICE_PATH.read_text("utf-8"))


def _defaults(recipe_id: str) -> dict:
    try:
        recipe = load_recipe(recipe_id, RECIPES_DIR)
    except RecipeError:
        return {}
    return {i.key: i.default for i in recipe.inputs if i.default is not None}


def estimate(recipe_id: str, inputs: dict) -> int:
    """Số credit ước tính cho một job, theo `config/xvai/bang_gia.yaml`."""
    return _price(recipe_id, inputs)


def actual(ctx, held: int) -> int:
    """Credit thật của job đã xong: chỉ thu phần đã giao, không bao giờ quá số đã giữ.

    Bớt tiền video không dựng được, và tiền trạm AI bị bỏ qua hoặc phải dùng dự phòng."""
    if ctx.recipe_id not in price_table()["recipes"]:
        return held
    made = len((ctx.data.get("render") or {}).get("videos") or [])
    missing = {name for name, st in ctx.stations.items() if st.status != "done" or st.fallback}
    return min(held, _price(ctx.recipe_id, ctx.inputs, made or None, missing))


def _price(recipe_id: str, inputs: dict, made: int | None = None, missing: set[str] = frozenset()) -> int:
    price = price_table()["recipes"].get(recipe_id)
    if price is None:
        raise PriceNotFound(f"Công thức {recipe_id} chưa có trong bảng giá")
    values = {**_defaults(recipe_id), **{k: v for k, v in inputs.items() if v is not None}}
    variants = max(1, int(values.get("variants", 1)))
    duration = max(1, int(values.get("duration", 30)))
    per_video = int(price["base"]) + int(price["per_extra_30s"]) * max(0, math.ceil(duration / 30) - 1)
    per_video += sum(int(c) for name, c in (price.get("ai_stations") or {}).items() if name not in missing)
    if made is not None:
        variants = min(variants, made)
    by_station = price.get("option_stations") or {}
    options = sum(int(cost) for key, cost in (price.get("options") or {}).items()
                  if values.get(key) is True and by_station.get(key) not in missing)
    return per_video * variants + options


def _lock_wallet(db: Session, workspace_id: uuid.UUID) -> Wallet:
    wallet = db.scalar(select(Wallet).where(Wallet.workspace_id == workspace_id).with_for_update())
    if wallet is None:
        raise LookupError(f"workspace {workspace_id} chưa có ví")
    return wallet


def _apply(db: Session, wallet: Wallet, delta: int, kind: str, *, job_id=None, payment_id=None,
           note: str | None = None) -> None:
    if wallet.balance + delta < 0:
        raise InsufficientCredit(-delta, wallet.balance)
    wallet.balance += delta
    db.add(CreditLedger(workspace_id=wallet.workspace_id, delta=delta, kind=kind, job_id=job_id,
                        payment_id=payment_id, note=note))
    db.flush()


def _entries(db: Session, job_id: uuid.UUID) -> dict[str, CreditLedger]:
    rows = db.scalars(select(CreditLedger).where(CreditLedger.job_id == job_id)).all()
    return {r.kind: r for r in rows}


def hold(db: Session, workspace_id: uuid.UUID, job_id: uuid.UUID, amount: int) -> None:
    """Giữ (trừ) credit cho job. Job đã giữ rồi thì không làm gì (chạy tiếp không trừ lần hai)."""
    wallet = _lock_wallet(db, workspace_id)
    if "hold" in _entries(db, job_id):
        return
    _apply(db, wallet, -int(amount), "hold", job_id=job_id)
    db.get(Job, job_id).credits_held = int(amount)
    db.flush()


def settle_job(db: Session, job_id: uuid.UUID, outcome: Outcome, actual: int) -> None:
    """Quyết toán credit khi job kết thúc. Gọi lại nhiều lần vẫn chỉ ghi một lần."""
    job = db.get(Job, job_id)
    if job is None:
        return
    wallet = _lock_wallet(db, job.workspace_id)
    entries = _entries(db, job_id)
    held = entries.get("hold")
    if held is None or "capture" in entries or "release" in entries:
        return
    amount = -held.delta
    now = datetime.now(UTC)
    if outcome == "done":
        used = max(0, min(int(actual), amount))
        _apply(db, wallet, 0, "capture", job_id=job_id, note=f"dùng {used}/{amount} credit")
        if amount - used:
            _apply(db, wallet, amount - used, "release", job_id=job_id, note="hoàn phần ước tính dư")
        job.status, job.failure_kind = "done", None
    else:
        # Kế hoạch 2, mục 6 dòng 4: GĐ2 hoàn 100% cả lỗi hệ thống lẫn lỗi do đầu vào.
        _apply(db, wallet, amount, "release", job_id=job_id,
               note="hoàn do lỗi hệ thống" if outcome == "system_error" else "hoàn do lỗi đầu vào")
        job.status, job.failure_kind = "failed", ("system" if outcome == "system_error" else "user")
    job.finished_at = now
    db.flush()


def topup(db: Session, workspace_id: uuid.UUID, credits: int, payment_id: uuid.UUID | None,
          note: str | None = None) -> None:
    _apply(db, _lock_wallet(db, workspace_id), int(credits), "topup", payment_id=payment_id, note=note)


def trial(db: Session, workspace_id: uuid.UUID, credits: int, note: str) -> None:
    _apply(db, _lock_wallet(db, workspace_id), int(credits), "grant", note=note)


def grant(db: Session, workspace_id: uuid.UUID, amount: int, note: str, admin_id: uuid.UUID) -> None:
    """Quản trị viên tặng (hoặc trừ) credit; ghi ai làm vào `note`."""
    _apply(db, _lock_wallet(db, workspace_id), int(amount), "grant", note=f"{note} (admin {admin_id})")


def balance_of(db: Session, workspace_id: uuid.UUID) -> int:
    return int(db.scalar(select(Wallet.balance).where(Wallet.workspace_id == workspace_id)) or 0)
