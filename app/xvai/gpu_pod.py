"""Tự bật và tắt pod GPU RunPod theo nhu cầu (T3.7).

Chỉ hoạt động khi có cả `RUNPOD_API_KEY` và `XVAI_RUNPOD_POD_ID`; thiếu thì không làm gì.
- `using_pod()`: bọc mỗi lần gọi dịch vụ AI; pod đang tắt thì bật và chờ dịch vụ trả lời.
- `stop_if_idle()`: worker gọi khi hàng đợi trống; rảnh quá `gpu_idle_stop_minutes` thì Stop.
Chỉ Stop, không bao giờ Terminate (xóa ổ đĩa là việc của Đăng). Khóa file `flock` bảo đảm
không Stop khi một worker khác trên cùng máy đang dùng GPU.
API: RunPod v2, `POST /v2/pods/{id}/action` (docs.runpod.io, kiểm 10/12/2026).
"""

from __future__ import annotations

import contextlib
import fcntl
import os
import re
import time
from pathlib import Path

import requests
from loguru import logger

from app.utils import utils
from app.xvai.cost import load_prices

BASE = "https://api.runpod.io/v2"
_POD_ID = re.compile(r"^[A-Za-z0-9_-]+$")


class PodError(RuntimeError):
    """Không bật được pod GPU."""


def _settings() -> tuple[str, str] | None:
    key, pod = os.environ.get("RUNPOD_API_KEY", "").strip(), os.environ.get("XVAI_RUNPOD_POD_ID", "").strip()
    return (key, pod) if key and _POD_ID.match(pod) else None


def _request(method: str, path: str = "", body: dict | None = None) -> dict:
    key, pod = _settings()
    resp = requests.request(method, f"{BASE}/pods/{pod}{path}", json=body, timeout=30,
                            headers={"Authorization": f"Bearer {key}"})
    if resp.status_code >= 400:
        raise PodError(f"RunPod trả mã {resp.status_code}")
    return resp.json()


def _status() -> str:
    return str(_request("GET").get("status") or "").upper()


def _lock_path() -> Path:
    return Path(utils.storage_dir("", create=True)) / "xvai_gpu.lock"


def _alive(url: str) -> bool:
    """Đúng máy chủ `gpu_server/` trả lời. Pod tắt thì proxy của RunPod vẫn trả trang lỗi,
    nên phải xem đầu đề riêng chứ không chỉ xem mã trả lời."""
    try:
        return requests.get(url, timeout=5).headers.get("X-XVAI-GPU") == "1"
    except requests.RequestException:
        return False


def _ensure_running(url: str) -> None:
    if _alive(url):
        return
    if _status() not in ("RUNNING", "STARTING", "PROVISIONING"):
        logger.info("bật pod GPU")
        _request("POST", "/action", {"action": "start"})
    deadline = time.monotonic() + float(load_prices()["gpu_start_timeout"])
    while time.monotonic() < deadline:
        time.sleep(5)
        if _alive(url):
            return
    raise PodError("pod GPU bật quá lâu")


@contextlib.contextmanager
def using_pod(url: str):
    if _settings() is None:
        yield
        return
    with open(_lock_path(), "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_SH)
        try:
            _ensure_running(url)
            yield
        except requests.RequestException as err:
            raise PodError(f"không gọi được RunPod: {type(err).__name__}") from None
        finally:
            os.utime(_lock_path())  # mốc dùng gần nhất


def stop_if_idle(now: float | None = None) -> bool:
    """Stop pod nếu rảnh đủ lâu. Trả True khi đã gửi lệnh Stop."""
    path = _lock_path()
    if _settings() is None or not path.exists():
        return False
    idle = (now or time.time()) - path.stat().st_mtime
    if idle < float(load_prices()["gpu_idle_stop_minutes"]) * 60:
        return False
    with open(path, "a") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        try:
            stopped = _status() in ("RUNNING", "STARTING", "PROVISIONING")
            if stopped:
                _request("POST", "/action", {"action": "stop"})
                logger.info("tắt pod GPU sau {:.0f} phút rảnh", idle / 60)
        except (PodError, requests.RequestException) as err:
            logger.error("không tắt được pod GPU, hãy kiểm tay trên RunPod: {}", type(err).__name__)
            os.utime(path)  # thử lại sau một khoảng rảnh nữa, không gọi API mỗi 5 giây
            return False
        path.unlink(missing_ok=True)  # chưa dùng lại thì không hỏi RunPod nữa
        return stopped


def status_view() -> dict:
    """Trạng thái pod cho trang quản trị (T6.11). Không có cấu hình thì chỉ báo chưa cấu hình."""
    if _settings() is None:
        return {"configured": False}
    path = _lock_path()
    idle = round((time.time() - path.stat().st_mtime) / 60) if path.exists() else None
    try:
        info = _request("GET")
    except (PodError, requests.RequestException) as err:
        return {"configured": True, "status": "UNKNOWN", "error": type(err).__name__, "idle_minutes": idle}
    return {"configured": True, "status": str(info.get("status") or info.get("desiredStatus") or "").upper(),
            "cost_per_hour_usd": info.get("costPerHr"), "idle_minutes": idle,
            "idle_stop_minutes": load_prices()["gpu_idle_stop_minutes"]}


def stop_now() -> None:
    """Quản trị viên bấm tắt máy. Có job đang dùng GPU (giữ khóa chung) thì từ chối, không cắt ngang job."""
    if _settings() is None:
        raise PodError("Chưa cấu hình máy GPU")
    path = _lock_path()
    with open(path, "a") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise PodError("Đang có video dùng máy GPU, chờ xong rồi tắt") from None
        try:
            _request("POST", "/action", {"action": "stop"})
        except requests.RequestException as err:
            raise PodError(f"không gọi được RunPod: {type(err).__name__}") from None
        logger.info("quản trị viên tắt pod GPU")
        path.unlink(missing_ok=True)
