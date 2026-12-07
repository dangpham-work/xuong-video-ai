"""Trạm `scenes` (M2): chia mỗi video thành các cảnh ngắn.

Thứ tự thử: PySceneDetect (`ContentDetector`, nếu máy có gói `scenedetect`) →
bộ lọc `scdet` của FFmpeg → chia đều. Cảnh dài hơn `max_shot` được chia đều,
cảnh ngắn hơn `min_shot` gộp vào cảnh trước. Ảnh là một cảnh. `crop_x` mặc
định 0,5 (giữa khung) cho tới khi có bước dò chủ thể.
"""

from __future__ import annotations

import math
import re
import subprocess
from functools import lru_cache
from pathlib import Path

import yaml
from loguru import logger

from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.media import current_media
from app.xvai.pipeline.station import StationError, StationResult, station

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "scenes.yaml"
_SCDET = re.compile(r"lavfi\.scd\.score:\s*([\d.]+),\s*lavfi\.scd\.time:\s*([\d.]+)")


@lru_cache(maxsize=1)
def load_config() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def split_long(
    ranges: list[tuple[float, float]], max_shot: float, min_shot: float = 0.8
) -> list[tuple[float, float]]:
    merged: list[list[float]] = []
    carry = None  # cảnh đầu quá ngắn: dồn vào cảnh sau
    for a, b in ranges:
        if carry is not None:
            a, carry = carry, None
        if b - a < min_shot:
            if merged:
                merged[-1][1] = b
            else:
                carry = a
            continue
        merged.append([a, b])
    if carry is not None:
        if merged:
            merged[-1][1] = ranges[-1][1]
        else:
            merged.append([carry, ranges[-1][1]])
    result: list[tuple[float, float]] = []
    for a, b in merged:
        parts = max(1, math.ceil((b - a) / max_shot - 1e-9))
        step = (b - a) / parts
        result += [(a + k * step, a + (k + 1) * step if k < parts - 1 else b) for k in range(parts)]
    return result


def _scdet(path: Path, threshold: float, timeout: int) -> list[tuple[float, float]]:
    """(mốc, điểm) các chỗ đổi cảnh theo scdet. Lỗi thì RuntimeError."""
    args = ["ffmpeg", "-hide_banner", "-nostdin", "-i", str(path), "-an",
            "-vf", f"scdet=threshold={threshold:g}", "-f", "null", "-"]
    proc = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip()[-300:])
    return [(float(m.group(2)), float(m.group(1))) for m in _SCDET.finditer(proc.stderr)]


def _detect(path: Path, conf: dict) -> tuple[list[float], dict[float, float], str]:
    try:
        from scenedetect import ContentDetector, detect

        scene_list = detect(str(path), ContentDetector(threshold=conf["content_threshold"]))
        return [s[0].get_seconds() for s in scene_list[1:]], {}, "pyscenedetect"
    except ImportError:
        pass
    except Exception as err:  # PySceneDetect hỏng với file này: thử scdet
        logger.warning("PySceneDetect lỗi với {}: {}", path.name, err)
    try:
        found = _scdet(path, conf["scdet_threshold"], conf["timeout"])
        return [t for t, _ in found], dict(found), "scdet"
    except (RuntimeError, subprocess.TimeoutExpired, OSError) as err:
        logger.warning("scdet lỗi với {}: {}", path.name, err)
        return [], {}, "chia_deu"


def detect_cuts(path: Path) -> tuple[list[float], str]:
    cuts, _, method = _detect(Path(path), load_config())
    return cuts, method


_RANK = {"pyscenedetect": 0, "scdet": 1, "chia_deu": 2}


def run_scenes(ctx: JobContext, params: dict) -> StationResult:
    conf = load_config() | {k: v for k, v in params.items() if k in ("max_shot", "min_shot")}
    shots: list[dict] = []
    worst = "pyscenedetect"
    for item in current_media(ctx):
        if item["kind"] == "image":
            shots.append({"src": item["path"], "in": 0.0, "out": float(conf["image_shot"]),
                          "kind": "image", "crop_x": 0.5, "score": 0.0})
            continue
        duration = float(item["duration"])
        cuts, scores, method = _detect(ctx.resolve(item["path"]), conf)
        if _RANK[method] > _RANK[worst]:
            worst = method
        bounds = [0.0, *sorted(c for c in cuts if 0 < c < duration), duration]
        for a, b in split_long(list(zip(bounds, bounds[1:])), conf["max_shot"], conf["min_shot"]):
            score = next((v for t, v in scores.items() if abs(t - a) < 0.05), 0.0)
            shots.append({"src": item["path"], "in": round(a, 3), "out": round(b, 3),
                          "kind": "video", "crop_x": 0.5, "score": score})
    if not shots:
        raise StationError("Không có clip hay ảnh nào để chia cảnh")
    ctx.data["scenes"] = {"shots": shots, "method": worst}
    logger.bind(job_id=ctx.job_id, station="scenes").info("{} cảnh ({})", len(shots), worst)
    return StationResult(fallback=None if worst == "pyscenedetect" else worst)


station("scenes")(run_scenes)
