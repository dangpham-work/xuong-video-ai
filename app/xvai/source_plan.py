"""Hàm dùng chung cho các trạm lập kế hoạch dựng từ video nguồn (Kế hoạch 3).

- `crop_for_face`: đổi vị trí mặt trong khung nguồn thành `crop_x` của Timeline;
- `crop_at`: `crop_x` cho một đoạn nguồn, theo mẫu dò mặt của trạm `reframe`;
- `captions_for_ranges`: phụ đề karaoke từ lời chép (`transcribe`) cho các đoạn nguồn
  ghép nối tiếp, đổi mốc nguồn sang mốc video ra;
- `beat_clips`: chia một đoạn nguồn thành các clip ngắn, zoom xen kẽ (punch-in).
"""

from __future__ import annotations

from statistics import median

from app.xvai.pipeline.context import JobContext
from app.xvai.subtitle_wrap import wrap_line


def crop_for_face(face_cx: float, src_w: int, src_h: int, out_w: int = 1080, out_h: int = 1920) -> float:
    """`face_cx`: tâm mặt theo tỉ lệ chiều ngang nguồn (0–1). Trả `crop_x` (0–1)."""
    scale = max(out_w / src_w, out_h / src_h)
    width = src_w * scale
    if width - out_w < 1:
        return 0.5
    x = face_cx * width - out_w / 2
    return round(min(1.0, max(0.0, x / (width - out_w))), 4)


def crop_at(ctx: JobContext, src: str, start: float, end: float) -> float:
    samples = ((ctx.data.get("reframe") or {}).get("samples") or {}).get(src) or []
    inside = [c for t, c in samples if start - 0.5 <= t <= end + 0.5]
    if inside:
        return round(median(inside), 4)
    if samples:  # không có mẫu trong đoạn: lấy mẫu gần nhất
        mid = (start + end) / 2
        return min(samples, key=lambda s: abs(s[0] - mid))[1]
    return 0.5


def captions_for_ranges(ctx: JobContext, src: str, ranges: list[tuple[float, float]]) -> list[dict]:
    """Dòng phụ đề (style caption, có `words`) cho các đoạn nguồn ghép liền nhau."""
    segments = [s for s in (ctx.data.get("transcribe") or {}).get("segments", []) if s.get("src") == src]
    lines: list[dict] = []
    offset = 0.0
    for a, b in ranges:
        for seg in segments:
            # Từ thuộc đoạn chứa điểm giữa của nó; mốc kẹp trong đoạn (từ bị vết cắt chạm mép).
            words = [w | {"start": max(a, w["start"]), "end": min(b, w["end"])}
                     for w in seg.get("words") or [] if a <= (w["start"] + w["end"]) / 2 < b]
            if not words:
                continue
            mapped = [{"w": w["w"], "start": round(w["start"] - a + offset, 3),
                       "end": round(max(w["end"], min(b, w["start"] + 0.01)) - a + offset, 3)} for w in words]
            k = 0
            for text in wrap_line(" ".join(w["w"] for w in mapped)):
                n = len(text.split())
                chunk = mapped[k : k + n]
                k += n
                if chunk:
                    lines.append({"text": text, "start": chunk[0]["start"], "end": chunk[-1]["end"],
                                  "style": "caption", "words": chunk})
        offset += b - a
    return [ln for ln in lines if ln["end"] > ln["start"]]


def beat_clips(src: str, a: float, b: float, crop_x: float, beat: float = 3.5, punch: float = 0.08,
               start_index: int = 0, fit: str = "cover") -> list[dict]:
    """Chia [a, b] thành clip dài ~`beat` giây; clip lẻ zoom vào `punch` (nhịp punch-in)."""
    clips, t, i = [], a, start_index
    while b - t > 1e-6:
        end = min(b, t + beat)
        if b - end < 1.0:  # phần dư quá ngắn: gộp vào clip này
            end = b
        clips.append({"src": src, "in": round(t, 3), "out": round(end, 3), "fit": fit, "crop_x": crop_x,
                      "zoom": punch if i % 2 else 0.0, "transition": "none"})
        t, i = end, i + 1
    return clips
