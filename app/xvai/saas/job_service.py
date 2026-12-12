"""Lõi tạo job dùng chung cho web (`/api/app`) và API đối tác (`/api/open/v1`) (T5.2).

Hàm ở đây không biết HTTP: báo lỗi bằng exception riêng, mỗi router tự đổi sang dạng trả về của mình.
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.xvai import api as xvai_api
from app.xvai import voice_clone
from app.xvai.saas import credit, products, shop_profile
from app.xvai.saas.models import Job, Workspace

# Trạng thái công khai của API. Đổi trạng thái nội bộ thì chỉ sửa bảng này, API giữ nguyên.
PUBLIC_STATUS = {"queued": "queued", "running": "running", "review": "running", "done": "succeeded",
                 "failed": "failed"}


class RecipeNotFound(Exception):
    pass


class ConcurrencyLimit(Exception):
    def __init__(self, active: int):
        super().__init__("concurrency_limit")
        self.active = active


ACTIVE_STATUSES = ("queued", "running")


def admit(db: Session, workspace_id: uuid.UUID, limit: int) -> None:
    """Khóa dòng workspace rồi đếm job đang chờ hoặc chạy, để hai yêu cầu song song không cùng lọt qua.

    Thứ tự khóa: workspace trước, ví sau (giống gia hạn gói), để không tự khóa chéo nhau.
    """
    db.execute(select(Workspace.id).where(Workspace.id == workspace_id).with_for_update())
    active = db.scalar(select(func.count(Job.id)).where(Job.workspace_id == workspace_id,
                                                        Job.status.in_(ACTIVE_STATUSES)))
    if active >= limit:
        raise ConcurrencyLimit(active)


class InvalidInput(Exception):
    def __init__(self, fields: dict):
        super().__init__("invalid_input")
        self.fields = fields


def hidden_recipes() -> set[str]:
    """Công thức chưa bán, ẩn khỏi khách: `XVAI_HIDDEN_RECIPES=ma_1,ma_2`. Job cũ vẫn xem và chạy tiếp được."""
    return {x.strip() for x in os.environ.get("XVAI_HIDDEN_RECIPES", "").split(",") if x.strip()}


def recipe_on_sale(recipe_id: str):
    if recipe_id in hidden_recipes():
        raise RecipeNotFound(recipe_id)
    try:
        return xvai_api._recipe_or_404(recipe_id)
    except HTTPException:  # _recipe_or_404 chỉ báo 404
        raise RecipeNotFound(recipe_id) from None


def _without_review(form):
    from starlette.datastructures import FormData

    try:
        inputs = json.loads(str(form.get("inputs") or "{}"))
    except ValueError:
        return form  # để bước kiểm ô nhập báo lỗi như cũ
    if not isinstance(inputs, dict):
        return form
    inputs["review_script"] = False
    items = [(k, v) for k, v in form.multi_items() if k != "inputs"]
    return FormData(items + [("inputs", json.dumps(inputs, ensure_ascii=False))])


async def create(db: Session, workspace_id: uuid.UUID, user_id: uuid.UUID, form, jobs_root: Path,
                 voices_dir: Path, limit: int | None = None,
                 webhook_url: str | None = None, allow_review: bool = True) -> uuid.UUID:
    """Lưu file, kiểm ô nhập, ghi job, giữ credit rồi xếp hàng. Lỗi ở bước nào thì không để lại gì.

    `limit`: số job chờ hoặc chạy tối đa của shop (API đối tác); web để trống.
    `allow_review=False` (API đối tác, MCP): tắt duyệt kịch bản, vì không có người bấm duyệt (T6.1).
    Báo `RecipeNotFound`, `InvalidInput`, `ConcurrencyLimit`, `credit.InsufficientCredit`.
    """
    recipe = recipe_on_sale(str(form.get("recipe_id") or ""))
    if not allow_review:
        form = _without_review(form)
    job_id = uuid.uuid4()
    try:
        form = products.apply_to_form(db, workspace_id, form, recipe, jobs_root)  # T4.4: sản phẩm đã lưu
    except products.ProductNotFound:
        raise InvalidInput({"product_id": products.NOT_FOUND}) from None
    try:
        ctx = await xvai_api.create_job_from_form(form, recipe, jobs_root, job_id=str(job_id))
    except xvai_api.JobFormError as err:
        raise InvalidInput(err.errors) from None
    if error := voice_clone.choice_error(str(ctx.inputs.get("voice") or ""), voices_dir):
        xvai_api._cleanup(ctx.job_dir)
        raise InvalidInput({"voice": error})
    try:
        shop_profile.attach_to_job(db, workspace_id, ctx, jobs_root)  # T4.3: logo, màu, câu kêu gọi
        if limit is not None:
            admit(db, workspace_id, limit)
        db.add(Job(id=job_id, workspace_id=workspace_id, user_id=user_id, recipe_id=recipe.id,
                   webhook_url=webhook_url))
        db.flush()
        credit.hold(db, workspace_id, job_id, credit.estimate(recipe.id, ctx.inputs))
        db.commit()
    except Exception:
        db.rollback()
        xvai_api._cleanup(ctx.job_dir)
        raise
    xvai_api._schedule(ctx.job_dir)
    return job_id
