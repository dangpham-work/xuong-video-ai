"""Dọn file và hoàn credit job lỗi quá hạn (T2.8). Chạy một lần: `python -m app.xvai.saas.cleanup`;
lặp mỗi N giây: thêm `--every N` (dịch vụ `cleanup` trong compose.staging.yaml).

- `workspace_temp/` và `uploads/` (clip gốc của khách) của job quá `temp_days` ngày: xóa.
- `output/` quá thời hạn lưu theo gói của workspace (`output_days`): xóa.
- Job lỗi quá `failed_refund_hours` giờ chưa chạy tiếp: hủy và hoàn 100% credit (T2.4).
Thông số ở `config/xvai/luu_tru.yaml`. Tuổi job tính từ `jobs.created_at`.
"""

from __future__ import annotations

import shutil
import sys
import time
import uuid
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path

import yaml
from loguru import logger
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.xvai.saas import api_keys, credit, idempotency
from app.xvai.saas.models import ApiCallLog, Job, Workspace

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "luu_tru.yaml"


@lru_cache(maxsize=1)
def settings() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def _uuid(name: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(name)
    except ValueError:
        return None


def run(db: Session, root: Path, now: datetime | None = None) -> dict:
    conf = settings()
    now = now or datetime.now(UTC)
    report = {"temp_removed": 0, "output_removed": 0, "refunded": 0}
    for ws_dir in sorted(p for p in Path(root).iterdir() if p.is_dir()) if Path(root).is_dir() else []:
        ws_id = _uuid(ws_dir.name)
        ws = db.get(Workspace, ws_id) if ws_id else None
        if ws is None:
            continue
        keep_output = timedelta(days=int(conf["output_days"].get(ws.plan, conf["output_days"]["le"])))
        for job_dir in (p for p in ws_dir.iterdir() if p.is_dir()):
            job_id = _uuid(job_dir.name)
            job = db.scalar(select(Job).where(Job.id == job_id, Job.workspace_id == ws.id)) if job_id else None
            if job is None:
                continue
            age = now - job.created_at
            # uploads/ là clip gốc của khách: xóa cùng hạn file trung gian (trang Chính sách bảo mật).
            stale = [job_dir / d for d in ("workspace_temp", "uploads") if (job_dir / d).exists()]
            if age > timedelta(days=int(conf["temp_days"])) and stale:
                for path in stale:
                    shutil.rmtree(path, ignore_errors=True)
                report["temp_removed"] += 1
            if age > keep_output and (job_dir / "output").exists():
                shutil.rmtree(job_dir / "output", ignore_errors=True)
                report["output_removed"] += 1
    deadline = now - timedelta(hours=int(conf["failed_refund_hours"]))
    for job in db.scalars(select(Job).where(Job.status.in_(("failed", "review")), Job.failure_kind.is_(None),
                                            Job.created_at < deadline)).all():
        credit.settle_job(db, job.id, "system_error", 0)
        report["refunded"] += 1
    # Nhật ký gọi API đối tác (T5.2): chỉ giữ số ngày ghi trong api_doi_tac.yaml.
    keep_calls = now - timedelta(days=int(api_keys.settings()["call_log_days"]))
    report["api_calls_removed"] = db.execute(delete(ApiCallLog).where(ApiCallLog.created_at < keep_calls)).rowcount
    report["idempotency_removed"] = idempotency.purge(db, now)
    db.flush()
    return report


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] != ["--every"]:
        return _once()
    while True:  # lỗi một lượt (Postgres khởi động lại) không làm dừng các lượt sau
        try:
            _once()
        except Exception as err:
            logger.error("dọn dẹp lỗi, sẽ thử lại: {}", str(err)[:300])
        time.sleep(max(60, int(argv[1])))


def _once() -> int:
    from app.xvai import api as xvai_api
    from app.xvai.saas.db import session_scope

    with session_scope() as db:
        report = run(db, xvai_api.JOBS_ROOT)
    logger.info("dọn dẹp xong: {}", report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
