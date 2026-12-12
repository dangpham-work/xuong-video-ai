"""Lõi tạo job dùng chung cho web (`/api/app`) và API đối tác (`/api/open/v1`) (T5.2).

Hàm ở đây không biết HTTP: báo lỗi bằng exception riêng, mỗi router tự đổi sang dạng trả về của mình.
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.xvai import api as xvai_api
from app.xvai import voice_clone
from app.xvai.saas import credit
from app.xvai.saas.models import Job

# Trạng thái công khai của API. Đổi trạng thái nội bộ thì chỉ sửa bảng này, API giữ nguyên.
PUBLIC_STATUS = {"queued": "queued", "running": "running", "done": "succeeded", "failed": "failed"}


class RecipeNotFound(Exception):
    pass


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


async def create(db: Session, workspace_id: uuid.UUID, user_id: uuid.UUID, form, jobs_root: Path,
                 voices_dir: Path) -> uuid.UUID:
    """Lưu file, kiểm ô nhập, ghi job, giữ credit rồi xếp hàng. Lỗi ở bước nào thì không để lại gì.

    Báo `RecipeNotFound`, `InvalidInput`, `credit.InsufficientCredit`.
    """
    recipe = recipe_on_sale(str(form.get("recipe_id") or ""))
    job_id = uuid.uuid4()
    try:
        ctx = await xvai_api.create_job_from_form(form, recipe, jobs_root, job_id=str(job_id))
    except xvai_api.JobFormError as err:
        raise InvalidInput(err.errors) from None
    if error := voice_clone.choice_error(str(ctx.inputs.get("voice") or ""), voices_dir):
        xvai_api._cleanup(ctx.job_dir)
        raise InvalidInput({"voice": error})
    try:
        db.add(Job(id=job_id, workspace_id=workspace_id, user_id=user_id, recipe_id=recipe.id))
        db.flush()
        credit.hold(db, workspace_id, job_id, credit.estimate(recipe.id, ctx.inputs))
        db.commit()
    except Exception:
        db.rollback()
        xvai_api._cleanup(ctx.job_dir)
        raise
    xvai_api._schedule(ctx.job_dir)
    return job_id
