"""API của Xưởng: công thức và job (`/api/v1/xvai/...`).

Job chạy nền bằng task manager của repo gốc (InMemory hoặc Redis). Đầu ra chỉ
đọc được trong `output/` của job, qua `JobContext.resolve` (chặn `..`).
"""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from loguru import logger

from app.controllers.base import verify_token
from app.utils import utils
from app.xvai.pipeline.context import JobBusyError, JobContext, UnsafePathError, job_busy
from app.xvai.pipeline.recipe import RECIPES_DIR, RecipeError, RecipeInputError, load_recipe, validate_inputs
from app.xvai.pipeline.runner import resume_job
from app.xvai.stations.ingest import load_config as ingest_config

JOBS_ROOT = Path(utils.storage_dir("xvai_jobs"))
_RECIPE_ID = re.compile(r"^[a-z0-9_]+$")
_EXT = re.compile(r"^\.[a-z0-9]{1,5}$")
_CHUNK = 1024 * 1024

router = APIRouter(prefix="/api/v1/xvai", tags=["Xưởng Video AI"], dependencies=[Depends(verify_token)])


def run_xvai_job(job_dir: str) -> None:
    """Chạy (hoặc chạy tiếp) một job; lỗi đã ghi vào job.json nên chỉ log ở đây."""
    try:
        resume_job(Path(job_dir), RECIPES_DIR)
    except JobBusyError:
        logger.warning("job {} đang chạy ở luồng khác, bỏ lần chạy trùng", Path(job_dir).name)
    except Exception as err:  # job.json giữ trạng thái trạm lỗi
        logger.error("job {} dừng: {}", Path(job_dir).name, err)
    finally:
        from app.xvai.saas.jobs_sync import on_job_finished  # GĐ2: trạng thái và credit trong Postgres

        on_job_finished(Path(job_dir))


def _register_for_redis_queue() -> None:
    try:
        from app.controllers.manager import redis_manager

        redis_manager.FUNC_MAP.setdefault("run_xvai_job", run_xvai_job)
    except Exception as err:  # không có redis: InMemory không cần đăng ký
        logger.debug("bỏ qua đăng ký FUNC_MAP: {}", err)


_register_for_redis_queue()


def _schedule(job_dir: Path) -> None:
    import os

    if os.environ.get("XVAI_WORKER", "") == "external":  # GĐ2: worker tách tiến trình (T2.8)
        from app.xvai import queue

        queue.default_queue().push(job_dir)
        return
    from app.controllers.v1.video import task_manager

    task_manager.add_task(run_xvai_job, job_dir=str(job_dir))


def _recipe_or_404(recipe_id: str):
    if not _RECIPE_ID.match(recipe_id):
        raise HTTPException(404, "Không có công thức này")
    try:
        return load_recipe(recipe_id, RECIPES_DIR)
    except RecipeError:
        raise HTTPException(404, "Không có công thức này") from None


def _job_or_404(job_id: str) -> JobContext:
    try:
        job_id = str(uuid.UUID(job_id))
    except ValueError:
        raise HTTPException(404, "Không có job này") from None
    job_dir = JOBS_ROOT / job_id
    if not (job_dir / "job.json").is_file():
        raise HTTPException(404, "Không có job này")
    return JobContext.load(job_dir)


def _public(value, job_dir: Path):
    """Bỏ đường dẫn tuyệt đối của máy chủ khỏi dữ liệu trả về."""
    prefix = str(job_dir) + "/"
    if isinstance(value, str):
        return value.replace(prefix, "")
    if isinstance(value, list):
        return [_public(v, job_dir) for v in value]
    if isinstance(value, dict):
        return {k: _public(v, job_dir) for k, v in value.items()}
    return value


@router.get("/recipes", summary="Danh sách công thức")
def list_recipes():
    items = []
    for path in sorted(RECIPES_DIR.glob("*.yaml")):
        try:
            r = load_recipe(path.stem, RECIPES_DIR)
        except RecipeError as err:
            logger.warning("bỏ công thức hỏng {}: {}", path.name, err)
            continue
        items.append({"id": r.id, "title": r.title, "description": r.description})
    return {"recipes": items}


@router.get("/recipes/{recipe_id}", summary="Chi tiết công thức")
def get_recipe(recipe_id: str):
    return _recipe_or_404(recipe_id).model_dump(mode="json", by_alias=True)


async def _save_upload(upload, dst: Path, limit: int) -> None:
    size = 0
    with open(dst, "wb") as fh:
        while chunk := await upload.read(_CHUNK):
            size += len(chunk)
            if size > limit:
                fh.close()
                dst.unlink(missing_ok=True)
                raise HTTPException(413, f"File vượt dung lượng cho phép ({limit // (1024 * 1024)} MB)")
            fh.write(chunk)


class JobFormError(Exception):
    """Dữ liệu nhập của form tạo job sai; `errors` trả về cho người dùng (422)."""

    def __init__(self, errors: dict):
        super().__init__("dữ liệu nhập sai")
        self.errors = errors


async def create_job_from_form(form, recipe, jobs_root: Path, job_id: str | None = None) -> JobContext:
    """Lưu file tải lên, kiểm dữ liệu nhập, tạo thư mục job dưới `jobs_root`.

    Dùng chung cho `/api/v1/xvai` (một thư mục chung) và `/api/app` (mỗi workspace một
    thư mục). Lỗi thì xóa thư mục job đã tạo dở và ném `JobFormError` hoặc `HTTPException`.
    """
    try:
        inputs = json.loads(str(form.get("inputs") or "{}"))
        if not isinstance(inputs, dict):
            raise ValueError
    except ValueError:
        raise JobFormError({"inputs": "Dữ liệu nhập phải là JSON dạng đối tượng"}) from None

    file_keys = [i.key for i in recipe.inputs if i.type == "files"]
    smuggled = {k: "Chỉ nhận file tải lên, không nhận đường dẫn" for k in file_keys if k in inputs}
    if smuggled:
        raise JobFormError(smuggled)

    conf = ingest_config()
    job_id = job_id or str(uuid.uuid4())
    job_dir = jobs_root / job_id
    uploads = job_dir / "uploads"
    count = 0
    try:
        for field in (i for i in recipe.inputs if i.type == "files"):
            paths = []
            for upload in form.getlist(field.key):
                if not hasattr(upload, "read"):
                    continue
                count += 1
                if count > conf["max_files"]:
                    raise HTTPException(413, f"Chỉ nhận tối đa {conf['max_files']} file mỗi lần")
                ext = Path(upload.filename or "").suffix.lower()
                uploads.mkdir(parents=True, exist_ok=True)
                dst = uploads / f"up_{count:02d}{ext if _EXT.match(ext) else ''}"
                await _save_upload(upload, dst, conf["max_bytes"])
                paths.append(dst.relative_to(job_dir).as_posix())
            if paths:
                inputs[field.key] = paths
        clean = validate_inputs(recipe, inputs)
    except RecipeInputError as err:
        _cleanup(job_dir)
        raise JobFormError(err.errors) from None
    except HTTPException:
        _cleanup(job_dir)
        raise
    return JobContext.create(jobs_root, clean, job_id=job_id, recipe_id=recipe.id)


@router.post("/jobs", summary="Tạo job từ công thức")
async def create_job(request: Request):
    form = await request.form()
    recipe = _recipe_or_404(str(form.get("recipe_id") or ""))
    try:
        ctx = await create_job_from_form(form, recipe, JOBS_ROOT)
    except JobFormError as err:
        return JSONResponse({"errors": err.errors}, status_code=422)
    _schedule(ctx.job_dir)
    return {"job_id": ctx.job_id}


def _cleanup(job_dir: Path) -> None:
    import shutil

    shutil.rmtree(job_dir, ignore_errors=True)


@router.get("/jobs/{job_id}", summary="Trạng thái job")
def get_job(job_id: str):
    ctx = _job_or_404(job_id)
    return _public(ctx.to_dict(), ctx.job_dir)


@router.post("/jobs/{job_id}/resume", summary="Chạy tiếp job từ trạm lỗi")
def resume(job_id: str):
    ctx = _job_or_404(job_id)
    if job_busy(ctx.job_dir):
        raise HTTPException(409, "Job đang chạy, chờ xong rồi thử lại")
    _schedule(ctx.job_dir)
    return {"job_id": ctx.job_id}


@router.get("/jobs/{job_id}/files/{name}", summary="Tải file đầu ra")
def get_file(job_id: str, name: str):
    ctx = _job_or_404(job_id)
    if "/" in name or "\\" in name or name.startswith("."):
        raise HTTPException(404, "Không có file này")
    try:
        path = ctx.resolve(f"output/{name}")
    except UnsafePathError:
        raise HTTPException(404, "Không có file này") from None
    if not path.is_file():
        raise HTTPException(404, "Không có file này")
    return FileResponse(path, filename=name)
