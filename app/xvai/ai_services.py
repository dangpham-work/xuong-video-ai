"""Client gọi dịch vụ AI cắm ngoài (Kế hoạch 3, mục 2).

Model nặng (tách nền, chuyển động, nhép môi, tách nhạc, xóa phụ đề cứng) chạy trên
máy GPU riêng sau một hợp đồng HTTP chung: POST multipart `file`, `file2`, `params`
(JSON) → 200 kèm nội dung file kết quả. Chưa đặt URL hoặc gọi lỗi thì ném
`ServiceUnavailable`, để trạm dùng phương án dự phòng.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import requests
import yaml

from app.xvai import gpu_pod

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "xvai" / "dich_vu_ai.yaml"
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
    timeout = float(_conf(name).get("timeout") or 600)
    headers = {}
    token = os.environ.get("XVAI_AI_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    dst = Path(dst)
    tmp = dst.with_name(dst.name + ".part")
    try:
        with open(src, "rb") as f1, (open(src2, "rb") if src2 else open(os.devnull, "rb")) as f2:
            files = {"file": (Path(src).name, f1)}
            if src2:
                files["file2"] = (Path(src2).name, f2)
            data = {"params": json.dumps(params or {}, ensure_ascii=False)}
            with requests.post(url, files=files, data=data, headers=headers, timeout=timeout, stream=True) as resp:
                if resp.status_code != 200:
                    raise ServiceUnavailable(f"dịch vụ {name} trả mã {resp.status_code}")
                with open(tmp, "wb") as out:
                    for chunk in resp.iter_content(1 << 20):
                        out.write(chunk)
                cost_usd = _float(resp.headers.get("X-Cost-USD"))
                gpu_seconds = _float(resp.headers.get("X-GPU-Seconds"))
    except requests.RequestException as err:
        tmp.unlink(missing_ok=True)
        raise ServiceUnavailable(f"không gọi được dịch vụ {name}: {str(err)[:200]}") from None
    except ServiceUnavailable:
        tmp.unlink(missing_ok=True)
        raise
    if tmp.stat().st_size == 0:
        tmp.unlink(missing_ok=True)
        raise ServiceUnavailable(f"dịch vụ {name} trả file rỗng")
    os.replace(tmp, dst)
    return ServiceResult(dst, cost_usd, gpu_seconds)
