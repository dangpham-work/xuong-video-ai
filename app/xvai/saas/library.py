"""Thư viện video (T6.4, Figma khung 03 và 09): một dòng cho mỗi job, đọc thêm từ `job.json`.

Tên hiển thị là tên sản phẩm khách gõ; hạn lưu theo `luu_tru.yaml` (giống bước dọn file).
"""

from __future__ import annotations

import math
import shutil
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path

from app.xvai.pipeline.context import CANCEL_FILE, JOB_FILE, JobContext
from app.xvai.pipeline.recipe import RECIPES_DIR, RecipeError, load_recipe
from app.xvai.saas import cleanup
from app.xvai.saas.models import Job, Workspace
from app.xvai.vi_text import to_nfc

EXPIRING_DAYS = 3  # "Sắp hết hạn": còn từ chừng này ngày trở xuống


@lru_cache(maxsize=64)
def _recipe(recipe_id: str) -> tuple[str, tuple[str, ...]]:
    try:
        r = load_recipe(recipe_id, RECIPES_DIR)
    except RecipeError:
        return recipe_id, ()
    return r.title, tuple(s.id or s.use for s in r.steps)


def keep_days(ws: Workspace) -> int:
    days = cleanup.settings()["output_days"]
    return int(days.get(ws.plan, days["le"]))


def row(job: Job, ws: Workspace, job_dir: Path, now: datetime | None = None) -> dict:
    now = now or datetime.now(UTC)
    title, steps = _recipe(job.recipe_id)
    ctx = JobContext.load(job_dir) if (job_dir / JOB_FILE).is_file() else None
    inputs = ctx.inputs if ctx else {}
    states = {k: s.status for k, s in ctx.stations.items()} if ctx else {}
    done = sum(1 for s in steps if states.get(s) in ("done", "skipped"))
    current = next((s for s in steps if states.get(s) not in ("done", "skipped")), None)
    files = (ctx.data.get("export") or {}).get("files", []) if ctx else []
    files = [f for f in files if (job_dir / "output" / f).is_file()]
    videos = sorted(f for f in files if f.startswith("v") and f.endswith(".mp4"))
    expires = job.created_at + timedelta(days=keep_days(ws))
    status = "cancelled" if (job_dir / CANCEL_FILE).exists() and job.status != "done" else job.status
    return {
        "id": str(job.id), "recipe_id": job.recipe_id, "recipe_title": title, "status": status,
        "created_at": job.created_at.isoformat(), "finished_at": job.finished_at.isoformat() if job.finished_at else None,
        "title": str(inputs.get("product_name") or "").strip() or title,
        "price": str(inputs.get("price") or "").strip() or None,
        "progress": {"done": done, "total": len(steps), "current": current},
        "videos": len(videos), "poster": "v1.jpg" if "v1.jpg" in files else None,
        "expires_at": expires.isoformat(), "days_left": max(0, math.ceil((expires - now).total_seconds() / 86400)),
    }


def matches(r: dict, q: str, recipe: str, expiring: bool) -> bool:
    if q and to_nfc(q).casefold() not in to_nfc(r["title"]).casefold():
        return False
    if recipe and r["recipe_id"] != recipe:
        return False
    if expiring and not (r["videos"] and r["days_left"] <= EXPIRING_DAYS):
        return False
    return True


def remove_files(job_dir: Path) -> None:
    shutil.rmtree(job_dir, ignore_errors=True)


# Tải cả bộ (T6.5): file khách dùng được; bỏ file nội bộ của bộ dựng (timeline, metadata).
ARCHIVE_SKIP = ("timeline_", "metadata.json")


def archive_files(ctx: JobContext) -> list[Path]:
    out = ctx.job_dir / "output"
    if not out.is_dir():
        return []
    return sorted(p for p in out.iterdir() if p.is_file() and not p.name.startswith(".")
                  and not p.name.startswith(ARCHIVE_SKIP))


def build_archive(ctx: JobContext) -> Path | None:
    """Zip ra file tạm (không nén lại MP4 vì đã nén sẵn). Không có file thì None."""
    import tempfile
    import zipfile

    files = archive_files(ctx)
    if not any(p.suffix == ".mp4" for p in files):
        return None
    fd, tmp = tempfile.mkstemp(suffix=".zip")
    with open(fd, "wb") as fh, zipfile.ZipFile(fh, "w", zipfile.ZIP_STORED) as zf:
        for p in files:
            zf.write(p, arcname=p.name)
    return Path(tmp)


def archive_name(ctx: JobContext) -> str:
    """Tên file chỉ chữ ASCII (tên sản phẩm bỏ dấu), để mọi trình duyệt và máy giải nén đọc đúng."""
    import re
    import unicodedata

    title = str(ctx.inputs.get("product_name") or "video").replace("đ", "d").replace("Đ", "D")
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:60] or "video"
    return f"xuong-video-{slug}.zip"
