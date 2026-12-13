"""Tiến độ từng trạm theo thời gian thực bằng Server-Sent Events (T2.8).

Đọc `job.json` (bộ chạy công thức ghi sau mỗi trạm); gửi một sự kiện mỗi khi file đổi,
đóng khi job xong hoặc lỗi, hoặc sau `MAX_SECONDS` (trình duyệt tự nối lại).
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict
from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.xvai.pipeline.context import JOB_FILE, JobContext
from app.xvai.saas.jobs_sync import outcome_of
from app.xvai.saas.scope import WorkspaceScope, require_member

router = APIRouter(prefix="/api/app", tags=["Xưởng: workspace và job"])
POLL_SECONDS = 1.0
MAX_SECONDS = 3600.0


def _stream(job_dir: Path):
    started, last = time.monotonic(), None
    while True:
        try:
            mtime = (job_dir / JOB_FILE).stat().st_mtime_ns
        except FileNotFoundError:
            return
        outcome = None
        if mtime != last:
            last = mtime
            ctx = JobContext.load(job_dir)
            outcome = outcome_of(ctx)
            data = {"outcome": outcome, "stations": {k: asdict(v) for k, v in ctx.stations.items()},
                    "review": bool((ctx.data.get("review") or {}).get("waiting"))}
            yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
        if outcome is not None or time.monotonic() - started > MAX_SECONDS:
            return
        time.sleep(POLL_SECONDS)


@router.get("/w/{wid}/jobs/{job_id}/events", summary="Tiến độ từng trạm (Server-Sent Events)")
def job_events(job_id: str, scope: WorkspaceScope = Depends(require_member)):
    ctx = scope.load_context(scope.get_job(job_id))
    return StreamingResponse(_stream(ctx.job_dir), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"})
