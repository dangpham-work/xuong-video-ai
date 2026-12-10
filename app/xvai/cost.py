"""Sổ chi phí thật của một job (API, GPU), để trang quản trị tính lãi gộp (T3.7).

Ghi vào `ctx.data["cost"]`: `items` (từng lần gọi) và tổng `usd`, `gpu_seconds`.
Đơn giá ở `config/xvai/chi_phi.yaml`.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

from app.xvai.pipeline.context import JobContext

PRICES_PATH = Path(__file__).resolve().parents[2] / "config" / "xvai" / "chi_phi.yaml"


@lru_cache(maxsize=1)
def load_prices() -> dict:
    return yaml.safe_load(PRICES_PATH.read_text("utf-8"))


def record(ctx: JobContext, station: str, kind: str, usd: float | None = None,
           gpu_seconds: float | None = None, note: str | None = None) -> None:
    """Ghi một khoản chi. Không có `usd` thì tính từ giây GPU (hoặc đơn giá LLM)."""
    prices = load_prices()
    gpu = float(gpu_seconds or 0)
    if usd is None:
        usd = gpu / 3600 * float(prices["gpu_usd_per_hour"]) if gpu else 0.0
        if kind == "llm" and not gpu:
            usd = float(prices["llm_usd_per_call"])
    block = ctx.data.setdefault("cost", {"items": [], "usd": 0.0, "gpu_seconds": 0.0})
    item = {"station": station, "kind": kind, "usd": round(float(usd), 6), "gpu_seconds": round(gpu, 3)}
    if note:
        item["note"] = note
    block["items"].append(item)
    block["usd"] = round(sum(i["usd"] for i in block["items"]), 6)
    block["gpu_seconds"] = round(sum(i["gpu_seconds"] for i in block["items"]), 3)
    ctx.save()
