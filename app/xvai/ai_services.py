"""Client gọi dịch vụ AI cắm ngoài (Kế hoạch 3, mục 2).

Model nặng (tách nền, chuyển động, nhép môi, tách nhạc, xóa phụ đề cứng) chạy trên
máy GPU riêng sau một hợp đồng HTTP chung: POST multipart `file`, `file2`, `params`
(JSON) → 200 kèm nội dung file kết quả, hoặc 202 `{"job": id}` rồi `GET ?job=<id>` tới khi
xong (cổng proxy của RunPod cắt kết nối quá 100 giây). Máy chủ: `gpu_server/`. Chưa đặt URL hoặc gọi lỗi thì ném
`ServiceUnavailable`, để trạm dùng phương án dự phòng.
"""

from __future__ import annotations

import contextlib
import json
import os
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import requests
import yaml

from app.xvai import gpu_pod

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "xvai" / "dich_vu_ai.yaml"
POLL_SECONDS = 5.0
SERVICES = ("cutout", "motion", "lipsync", "separate", "desub")


class ServiceUnavailable(RuntimeError):
    """Dịch vụ chưa cấu hình hoặc gọi lỗi; trạm nên lùi về dự phòng."""


@dataclass
class ServiceResult:
    path: Path
    cost_usd: float | None = None
    gpu_seconds: float | None = None


@lru_cache(maxsize=1)
def load_config() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def _conf(name: str) -> dict:
    if name not in SERVICES:
        raise ValueError(f"Không có dịch vụ AI {name!r}")
    return dict((load_config().get("services") or {}).get(name) or {})


def service_url(name: str) -> str | None:
    url = os.environ.get(f"XVAI_SVC_{name.upper()}_URL") or _conf(name).get("url") or ""
    url = url.strip()
    if url and not url.startswith(("http://", "https://")):
        raise ValueError(f"URL dịch vụ {name} phải bắt đầu bằng http:// hoặc https://")
    return url or None


def _float(value: str | None) -> float | None:
    try:
        return float(value) if value is not None else None
    except ValueError:
        return None


def call(name: str, src: str | Path, dst: str | Path, params: dict | None = None,
         src2: str | Path | None = None) -> ServiceResult:
    """Gọi dịch vụ; có cấu hình pod GPU tự bật/tắt thì bật pod trước."""
    url = service_url(name)
    if url is None:
        raise ServiceUnavailable(f"chưa cấu hình dịch vụ {name}")
    try:
        with gpu_pod.using_pod(url):
            return _post(name, url, src, dst, params, src2)
    except gpu_pod.PodError as err:
        raise ServiceUnavailable(str(err)) from None


def _post(name: str, url: str, src: str | Path, dst: str | Path, params: dict | None,
          src2: str | Path | None) -> ServiceResult:
    deadline = time.monotonic() + float(_conf(name).get("timeout") or 600)
    token = os.environ.get("XVAI_AI_TOKEN", "").strip()
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    dst = Path(dst)
    tmp = dst.with_name(dst.name + ".part")
    try:
        with contextlib.ExitStack() as files:
            parts = {"file": (Path(src).name, files.enter_context(open(src, "rb")))}
            if src2:
                parts["file2"] = (Path(src2).name, files.enter_context(open(src2, "rb")))
            resp = requests.post(url, files=parts, data={"params": json.dumps(params or {}, ensure_ascii=False)},
                                 headers=headers, timeout=_left(deadline, name), stream=True)
        if resp.status_code == 202:  # dịch vụ nhận việc, hỏi lại tới khi xong
            resp = _wait(name, url, _job_id(name, resp), headers, deadline)
        with resp:
            if resp.status_code != 200:
                raise ServiceUnavailable(f"dịch vụ {name} trả mã {resp.status_code}")
            with open(tmp, "wb") as out:
                for chunk in resp.iter_content(1 << 20):
                    out.write(chunk)
            cost_usd, gpu_seconds = _float(resp.headers.get("X-Cost-USD")), _float(resp.headers.get("X-GPU-Seconds"))
        if tmp.stat().st_size == 0:
            raise ServiceUnavailable(f"dịch vụ {name} trả file rỗng")
    except requests.RequestException as err:
        tmp.unlink(missing_ok=True)
        # Chỉ ghi loại lỗi: ghi chú này hiện cho khách, không để lộ địa chỉ máy chủ GPU.
        raise ServiceUnavailable(f"không gọi được dịch vụ {name}: {type(err).__name__}") from None
    except ServiceUnavailable:
        tmp.unlink(missing_ok=True)
        raise
    os.replace(tmp, dst)
    return ServiceResult(dst, cost_usd, gpu_seconds)


def _left(deadline: float, name: str) -> float:
    left = deadline - time.monotonic()
    if left <= 0:
        raise ServiceUnavailable(f"dịch vụ {name} quá giờ")
    return left


def _job_id(name: str, resp: requests.Response) -> str:
    with resp:
        try:
            return str(resp.json()["job"])
        except (ValueError, KeyError, TypeError):
            raise ServiceUnavailable(f"dịch vụ {name} trả lời sai dạng") from None


def _wait(name: str, url: str, job: str, headers: dict, deadline: float) -> requests.Response:
    """Hỏi kết quả mỗi POLL_SECONDS; bỏ qua vài lần mất mạng liên tiếp."""
    misses = 0
    while True:
        time.sleep(min(POLL_SECONDS, _left(deadline, name)))
        try:
            resp = requests.get(url, params={"job": job}, headers=headers, timeout=min(60, _left(deadline, name)),
                                stream=True)
        except requests.RequestException:
            misses += 1
            if misses >= 5:
                raise
            continue
        if resp.status_code == 202 or (resp.status_code in (502, 503, 504, 524) and misses < 5):
            misses = 0 if resp.status_code == 202 else misses + 1
            resp.close()
            continue
        return resp
