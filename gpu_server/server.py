"""Máy chủ GPU của Xưởng: một cổng HTTP cho 5 dịch vụ AI (Kế hoạch 3, mục 2).

    POST /<dịch vụ>            multipart: file, file2 (tùy chọn), params (JSON) → 202 {"job": id}
    GET  /<dịch vụ>?job=<id>   202 chưa xong · 200 kèm file kết quả · 500 lỗi · 404 không có job

Gửi việc rồi hỏi lại vì cổng proxy của RunPod cắt kết nối quá 100 giây. Việc chạy lần lượt
từng cái một để không tràn VRAM. Bắt buộc có `XVAI_AI_TOKEN`: cổng này nằm trên Internet.
Chạy: `uvicorn server:app --host 0.0.0.0 --port 8000` (xem README.md).
"""

from __future__ import annotations

import hmac
import json
import logging
import os
import shutil
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import backends
from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse

log = logging.getLogger("xvai.gpu")
MAX_BYTES = int(os.environ.get("XVAI_GPU_MAX_MB", "500")) * 1024 * 1024
KEEP_SECONDS = 3600   # xóa file khách sau một giờ, kể cả khi không ai lấy kết quả
MAX_WAITING = 20
EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".mp4", ".wav"}


@dataclass
class Task:
    work: Path
    status: str = "waiting"
    output: Path | None = None
    seconds: float = 0.0
    finished: float = 0.0
    service: str = ""
    inputs: list[Path] = field(default_factory=list)


tasks: dict[str, Task] = {}
_lock = threading.Lock()
_pool = ThreadPoolExecutor(max_workers=1)
app = FastAPI(title="Xưởng Video AI: máy chủ GPU", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def mark(request: Request, call_next):
    """Đầu đề để bộ bật/tắt pod phân biệt máy chủ này với trang lỗi của proxy."""
    response = await call_next(request)
    response.headers["X-XVAI-GPU"] = "1"
    return response


def _check(service: str, authorization: str | None) -> None:
    token = os.environ.get("XVAI_AI_TOKEN", "").strip()
    if not token:
        raise HTTPException(503, "Máy chủ chưa đặt XVAI_AI_TOKEN")
    if not hmac.compare_digest((authorization or "").encode(), f"Bearer {token}".encode()):
        raise HTTPException(401, "Sai khóa")
    if service not in backends.BACKENDS:
        raise HTTPException(404, "Không có dịch vụ này")


def _save(upload: UploadFile, work: Path, stem: str) -> Path:
    """Tên file tự đặt: tên gốc của khách không bao giờ tới dòng lệnh của model."""
    ext = Path(upload.filename or "").suffix.lower()
    if ext not in EXTENSIONS:
        raise HTTPException(415, "Không nhận loại file này")
    path, size = work / f"{stem}{ext}", 0
    with open(path, "wb") as out:
        while chunk := upload.file.read(1 << 20):
            size += len(chunk)
            if size > MAX_BYTES:
                raise HTTPException(413, "File quá lớn")
            out.write(chunk)
    return path


def _sweep() -> None:
    now = time.time()
    with _lock:
        old = [k for k, t in tasks.items() if t.finished and now - t.finished > KEEP_SECONDS]
        removed = [tasks.pop(k) for k in old]
    for task in removed:
        shutil.rmtree(task.work, ignore_errors=True)


def _run(task: Task, params: dict) -> None:
    started = time.monotonic()
    task.status = "running"
    try:
        out = Path(backends.BACKENDS[task.service](task.inputs, params, task.work))
        if not out.is_file() or out.stat().st_size == 0:
            raise RuntimeError("model không tạo ra file")
        task.output, task.status = out, "done"
    except Exception:
        log.exception("dịch vụ %s lỗi", task.service)
        task.status = "failed"
    finally:
        task.seconds, task.finished = time.monotonic() - started, time.time()


@app.post("/{service}")
def submit(service: str, file: UploadFile = File(...), file2: UploadFile | None = File(None),
           params: str = Form("{}"), authorization: str | None = Header(None)):
    _check(service, authorization)
    _sweep()
    try:
        options = json.loads(params)
        if not isinstance(options, dict):
            raise ValueError
    except ValueError:
        raise HTTPException(422, "params phải là đối tượng JSON") from None
    if sum(t.finished == 0 for t in tasks.values()) >= MAX_WAITING:
        raise HTTPException(429, "Máy chủ đang quá tải")
    work = Path(tempfile.mkdtemp(prefix="xvai_"))
    try:
        inputs = [_save(file, work, "vao")] + ([_save(file2, work, "tieng")] if file2 else [])
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)
        raise
    job, task = uuid.uuid4().hex, Task(work, service=service, inputs=inputs)
    with _lock:
        tasks[job] = task
    _pool.submit(_run, task, options)
    return JSONResponse({"job": job}, status_code=202)


@app.get("/{service}")
def result(service: str, job: str = "", authorization: str | None = Header(None)):
    _check(service, authorization)
    task = tasks.get(job)
    if task is None or task.service != service:
        raise HTTPException(404, "Không có job này")
    if task.status == "failed":
        raise HTTPException(500, "Model lỗi, xem log trên máy chủ GPU")
    if task.status != "done":
        return JSONResponse({"status": task.status}, status_code=202)
    return FileResponse(task.output, headers={"X-GPU-Seconds": f"{task.seconds:.2f}"})
