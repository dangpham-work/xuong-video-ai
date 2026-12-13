"""Bộ chạy công thức: gọi từng trạm theo thứ tự, ghi trạng thái vào `job.json`.

Biểu thức trong tham số bước: `${inputs.<ô>}` và `${steps.<id bước>.<khóa>}`.
Không dùng `eval`; biểu thức khác hai dạng trên bị từ chối.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime, timezone
import shutil
import uuid
from pathlib import Path
from typing import Any

from loguru import logger

from app.xvai.pipeline.context import CANCEL_FILE, JobContext, StationState, job_lock
from app.xvai.pipeline.recipe import RECIPES_DIR, Recipe, load_recipe, validate_inputs
from app.xvai.pipeline.station import StationError, StationPaused, get_station, load_builtin_stations

_EXPR = re.compile(r"\$\{([^}]*)\}")
_FALSE = {"false", "0", "", "no", "off"}

ProgressFn = Callable[[str, StationState], None]


class JobCancelled(Exception):
    """Khách đã bấm hủy (có file `cancel` trong thư mục job); hoàn credit do bước đồng bộ lo."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _lookup(expr: str, ctx: JobContext) -> Any:
    parts = expr.strip().split(".")
    if len(parts) == 2 and parts[0] == "inputs" and parts[1] in ctx.inputs:
        return ctx.inputs[parts[1]]
    if len(parts) == 3 and parts[0] == "steps":
        step = ctx.data.get(parts[1])
        if isinstance(step, dict) and parts[2] in step:
            return step[parts[2]]
    raise StationError(f"Công thức dùng biến không có: ${{{expr}}}")


def render_template(value: Any, ctx: JobContext) -> Any:
    if isinstance(value, dict):
        return {k: render_template(v, ctx) for k, v in value.items()}
    if isinstance(value, list):
        return [render_template(v, ctx) for v in value]
    if not isinstance(value, str):
        return value
    whole = _EXPR.fullmatch(value)
    if whole:
        return _lookup(whole.group(1), ctx)
    return _EXPR.sub(lambda m: str(_lookup(m.group(1), ctx)), value)


def evaluate_when(expr: str | None, ctx: JobContext) -> bool:
    if expr is None:
        return True
    value = render_template(expr, ctx)
    if isinstance(value, str):
        return value.strip().lower() not in _FALSE
    return bool(value)


def _finish(ctx: JobContext, step_id: str, state: StationState, on_progress: ProgressFn | None) -> None:
    ctx.stations[step_id] = state
    ctx.save()
    if on_progress:
        on_progress(step_id, state)


def run_recipe(recipe: Recipe, ctx: JobContext, on_progress: ProgressFn | None = None) -> JobContext:
    """Chạy công thức; giữ khóa job suốt lúc chạy (bộ chạy thứ hai bị từ chối)."""
    load_builtin_stations()  # CLI và API gọi thẳng: bảo đảm các trạm đã đăng ký
    with job_lock(ctx.job_dir):
        return _run_steps(recipe, ctx, on_progress)


def _run_steps(recipe: Recipe, ctx: JobContext, on_progress: ProgressFn | None) -> JobContext:
    for step in recipe.steps:
        step_id = step.id or step.use
        log = logger.bind(job_id=ctx.job_id, station=step_id)
        if (ctx.job_dir / CANCEL_FILE).exists():
            log.info("dừng: khách đã hủy job")
            raise JobCancelled(ctx.job_id)
        previous = ctx.stations.get(step_id)
        if previous and previous.status in ("done", "skipped"):
            log.info("bỏ qua: đã {} ở lần chạy trước", previous.status)
            continue
        state = StationState(status="running", started_at=_now())
        try:
            if not evaluate_when(step.when, ctx):
                _finish(ctx, step_id, StationState(status="skipped", ended_at=_now()), on_progress)
                log.info("bỏ qua: điều kiện 'when' sai")
                continue
            params = render_template(step.with_, ctx)
            try:
                func = get_station(step.use)
            except KeyError:
                raise StationError(f"Không có trạm «{step.use}»") from None
            _finish(ctx, step_id, state, on_progress)
            log.info("bắt đầu")
            result = func(ctx, params)
        except StationPaused as pause:
            state.status, state.notes = "pending", [pause.message_vi]
            _finish(ctx, step_id, state, on_progress)
            log.info("dừng chờ người: {}", pause.message_vi)
            return ctx
        except StationError as err:
            state.status, state.ended_at, state.error = "failed", _now(), err.message_vi
            _finish(ctx, step_id, state, on_progress)
            log.warning("lỗi: {}", err.message_vi)
            raise
        except Exception:
            state.status, state.ended_at = "failed", _now()
            state.error = f"Lỗi hệ thống ở trạm {step_id}"
            _finish(ctx, step_id, state, on_progress)
            log.exception("lỗi không lường trước")
            raise
        state.status, state.ended_at = "done", _now()
        state.fallback, state.notes = result.fallback, list(result.notes)
        _finish(ctx, step_id, state, on_progress)
        log.info("xong{}", f" (dự phòng: {result.fallback})" if result.fallback else "")
    return ctx


def start_job(
    recipe_id: str,
    raw_inputs: dict,
    root: Path,
    recipes_dir: Path = RECIPES_DIR,
    on_progress: ProgressFn | None = None,
) -> JobContext:
    """Chạy công thức cho người gọi tin cậy (CLI, test): file trên máy được chép vào
    `uploads/` của job, vì trạm ingest chỉ đọc file nằm trong job."""
    recipe = load_recipe(recipe_id, recipes_dir)
    inputs = validate_inputs(recipe, raw_inputs)
    job_id = str(uuid.uuid4())
    uploads = Path(root) / job_id / "uploads"
    count = 0
    for field in (i for i in recipe.inputs if i.type == "files"):
        local = []
        for path in inputs.get(field.key) or []:
            count += 1
            src = Path(path)
            uploads.mkdir(parents=True, exist_ok=True)
            dst = uploads / f"up_{count:02d}{src.suffix.lower()}"
            if src.is_file():
                shutil.copyfile(src, dst)
            local.append(dst.relative_to(uploads.parent).as_posix())
        inputs[field.key] = local
    ctx = JobContext.create(Path(root), inputs, job_id=job_id, recipe_id=recipe.id)
    return run_recipe(recipe, ctx, on_progress)


def resume_job(
    job_dir: Path, recipes_dir: Path = RECIPES_DIR, on_progress: ProgressFn | None = None
) -> JobContext:
    with job_lock(Path(job_dir)):  # từ chối sớm, trước khi đọc job.json đang bị ghi
        pass
    ctx = JobContext.load(Path(job_dir))
    if not ctx.recipe_id:
        raise StationError("Job không ghi công thức nên không chạy lại được")
    recipe = load_recipe(ctx.recipe_id, recipes_dir)
    return run_recipe(recipe, ctx, on_progress)
