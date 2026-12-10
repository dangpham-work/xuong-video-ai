"""Worker chạy job công thức ở tiến trình riêng: `python -m app.xvai.worker` (T2.8).

Bật bằng `XVAI_WORKER=external` cho API (API chỉ đẩy job vào hàng đợi Redis).
Chỉ nhận đường dẫn nằm trong `JOBS_ROOT`, để dữ liệu sai trong Redis không trỏ được ra ngoài.
"""

from __future__ import annotations

import signal
import sys
from pathlib import Path

from loguru import logger

from app.xvai import api as xvai_api
from app.xvai import gpu_pod
from app.xvai.api import run_xvai_job
from app.xvai.queue import JobQueue, default_queue

_stop = False


def _safe_job_dir(item: str) -> Path | None:
    root = Path(xvai_api.JOBS_ROOT).resolve()
    path = Path(item).resolve()
    if path == root or not path.is_relative_to(root) or not path.is_dir():
        return None
    return path


def run_once(q: JobQueue, timeout: float = 5) -> bool:
    """Lấy và chạy một job. Trả False nếu hàng đợi trống trong `timeout` giây."""
    item = q.pop(timeout=timeout)
    if item is None:
        return False
    try:
        job_dir = _safe_job_dir(item)
        if job_dir is None:
            logger.warning("bỏ job có đường dẫn không hợp lệ trong hàng đợi")
            return True
        run_xvai_job(str(job_dir))
    finally:
        q.ack(item)
    return True


def main() -> int:
    def _handle(signum, _frame):
        global _stop
        _stop = True
        logger.info("worker nhận tín hiệu {}, dừng sau job hiện tại", signum)

    signal.signal(signal.SIGTERM, _handle)
    signal.signal(signal.SIGINT, _handle)
    q = default_queue()
    moved = q.recover()
    logger.info("worker Xưởng bắt đầu; đưa {} job dở dang về hàng đợi", moved)
    while not _stop:
        if not run_once(q, timeout=5):
            gpu_pod.stop_if_idle()
    return 0


if __name__ == "__main__":
    sys.exit(main())
