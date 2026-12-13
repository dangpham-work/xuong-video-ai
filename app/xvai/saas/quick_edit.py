"""Sửa nhanh video đã xong (T6.2, Figma khung 08): đổi câu mở đầu, lời, giá rồi dựng lại từ trạm sau
`review` (hoặc `compliance`). Không trừ thêm credit; số lần sửa giới hạn ở `sua_nhanh.yaml`."""

from __future__ import annotations

import shutil
from functools import lru_cache
from pathlib import Path

import yaml

from app.xvai.pipeline.context import OUTPUT_DIR, JobContext
from app.xvai.pipeline.recipe import RECIPES_DIR, load_recipe
from app.xvai.saas import script_review
from app.xvai.saas.script_review import ReviewError
from app.xvai.vi_text import to_nfc

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "sua_nhanh.yaml"


@lru_cache(maxsize=1)
def settings() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def edits_left(ctx: JobContext) -> int:
    return max(0, int(settings()["max_edits"]) - int((ctx.data.get("quick_edit") or {}).get("count") or 0))


def steps_to_redo(ctx: JobContext) -> list[str]:
    """Các bước sau trạm duyệt (hoặc soát từ khóa) của công thức: chạy lại khi lời đổi."""
    ids = [s.id or s.use for s in load_recipe(ctx.recipe_id, RECIPES_DIR).steps]
    for anchor in ("review", "compliance", "script"):
        if anchor in ids:
            return ids[ids.index(anchor) + 1:]
    return []


def apply(ctx: JobContext, script: dict, price: str | None) -> None:
    """Ghi lời mới, đặt lại các trạm cần chạy lại và xóa thành phẩm cũ. Báo `ReviewError` nếu không sửa được."""
    if "script" not in ctx.data or not steps_to_redo(ctx):
        raise ReviewError(409, "Loại video này chưa sửa nhanh được")
    left = edits_left(ctx)
    if left <= 0:
        raise ReviewError(409, f"Mỗi video chỉ sửa nhanh được {settings()['max_edits']} lần. Hãy tạo bản mới.")
    new = script_review._clean(script, ctx)
    if price is not None:
        price = to_nfc(str(price)).strip()
        if len(price) > int(settings()["price_max"]):
            raise ReviewError(422, f"Giá dài quá {settings()['price_max']} ký tự")
        ctx.inputs["price"] = price
    ctx.data["script"] = {**ctx.data["script"], **new}
    ctx.data["compliance"] = script_review.score(ctx.data["script"])
    for step in steps_to_redo(ctx):
        ctx.stations.pop(step, None)
        ctx.data.pop(step, None)
    shutil.rmtree(ctx.job_dir / OUTPUT_DIR, ignore_errors=True)
    (ctx.job_dir / OUTPUT_DIR).mkdir()
    ctx.data["quick_edit"] = {"count": int((ctx.data.get("quick_edit") or {}).get("count") or 0) + 1}
    ctx.save()
