"""Trạm `reframe` (M5, M9): dò mặt người nói để khung dọc 9:16 bám theo.

Lấy mẫu một khung mỗi `step` giây (tối đa `max_samples`), dò mặt lớn nhất bằng
YuNet của OpenCV (model MIT, 230 KB, ở `resource/xvai/`), đổi tâm mặt thành
`crop_x`. Không thấy mặt thì giữ giữa khung (0,5). Ghi `samples[src] = [[t, crop_x]…]`;
nếu đã có trạm `scenes` thì cập nhật luôn `crop_x` của từng cảnh.
"""

from __future__ import annotations

import math
from pathlib import Path

from loguru import logger

from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.media import current_media
from app.xvai.pipeline.station import StationResult, station
from app.xvai.source_plan import crop_at, crop_for_face

MODEL_PATH = Path(__file__).resolve().parents[3] / "resource" / "xvai" / "face_detection_yunet_2023mar.onnx"


def detect_faces(path: str, step: float, max_samples: int,
                 ranges: list[tuple[float, float]] | None = None) -> list[tuple[float, float]]:
    """[(giây, tâm mặt lớn nhất theo tỉ lệ chiều ngang)]; không dò được thì []."""
    try:
        import cv2

        detector = cv2.FaceDetectorYN.create(str(MODEL_PATH), "", (320, 320), 0.7)
    except Exception as err:  # thiếu OpenCV hoặc model: giữ khung giữa
        logger.warning("không dò được mặt: {}", str(err)[:200])
        return []
    cap = cv2.VideoCapture(path)
    found: list[tuple[float, float]] = []
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        duration = (cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0) / fps
        spans = ranges or [(0.0, duration)]
        times = [a + k * step for a, b in spans for k in range(int((b - a) / step) + 1)]
        if len(times) > max_samples:  # thưa ra đều để không vượt trần
            times = times[:: math.ceil(len(times) / max_samples)]
        for t in times:
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
            ok, frame = cap.read()
            if not ok:
                continue
            h, w = frame.shape[:2]
            scale = min(1.0, 640 / max(h, w))
            size = (max(1, round(w * scale)), max(1, round(h * scale)))
            detector.setInputSize(size)
            _, faces = detector.detect(cv2.resize(frame, size))
            if faces is not None and len(faces):
                x, _y, fw, _fh = max(faces, key=lambda f: f[2] * f[3])[:4]
                found.append((round(t, 3), float(min(1.0, max(0.0, (x + fw / 2) / size[0])))))
    finally:
        cap.release()
    return found


def run_reframe(ctx: JobContext, params: dict) -> StationResult:
    step = float(params.get("step", 1.0))
    max_samples = int(params.get("max_samples", 600))
    canvas = params.get("canvas") or {}
    out_w, out_h = int(canvas.get("width", 1080)), int(canvas.get("height", 1920))
    samples: dict[str, list[list[float]]] = {}
    faces_seen = 0
    for item in current_media(ctx):
        if item.get("kind") != "video":
            continue
        picked = [(h["start"], h["end"]) for h in (ctx.data.get("highlights") or {}).get("segments", [])
                  if h["src"] == item["path"]]
        found = detect_faces(str(ctx.resolve(item["path"])), step, max_samples, picked or None)
        faces_seen += len(found)
        samples[item["path"]] = [[t, crop_for_face(cx, item["width"], item["height"], out_w, out_h)]
                                 for t, cx in found]
    ctx.data["reframe"] = {"samples": samples, "method": "yunet" if faces_seen else "giua_khung"}
    scenes = ctx.data.get("scenes")
    if scenes:
        for shot in scenes.get("shots", []):
            if shot.get("kind") == "video":
                shot["crop_x"] = crop_at(ctx, shot["src"], shot["in"], shot["out"])
    logger.bind(job_id=ctx.job_id, station="reframe").info("{} mẫu có mặt", faces_seen)
    if not faces_seen:
        return StationResult(fallback="giua_khung", notes=["Không thấy mặt người, giữ khung giữa"])
    return StationResult()


station("reframe")(run_reframe)
