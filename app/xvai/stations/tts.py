"""Trạm `tts` (M5): đọc từng câu kịch bản thành file riêng rồi ghép theo phiên bản.

Mỗi hook, mỗi câu thân bài và CTA đọc một lần; thân bài và CTA dùng lại cho mọi
phiên bản hook. Chữ gửi giọng đọc được chuẩn hóa (số, ký hiệu → chữ) bằng
`tts_bridge.tts_text_for`; chữ gốc giữ cho phụ đề. Giọng lỗi thì thử chuỗi dự
phòng (`xvai_tts_fallback`); lỗi hết thì chèn khoảng lặng dài len(text)/15 giây.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from loguru import logger

from app.services import voice
from app.xvai import voice_clone
from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.station import StationError, StationResult, station
from app.xvai.tts_bridge import fallback_voices, tts_text_for

DEFAULT_VOICE = "vieneu:Trúc Ly"
CHARS_PER_SECOND = 15
_AUDIO = ["-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le"]


def measure_duration(path: Path) -> float:
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, timeout=60, check=False,
    )
    try:
        return float(proc.stdout.strip())
    except ValueError:
        raise StationError(f"Không đo được độ dài âm thanh {Path(path).name}") from None


def _ffmpeg(args: list[str]) -> None:
    proc = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y", *args],
                          capture_output=True, text=True, timeout=300, check=False)
    if proc.returncode != 0:
        raise StationError(f"FFmpeg lỗi khi xử lý giọng đọc: {proc.stderr.strip()[-300:]}")


def _to_wav(src: Path, dst: Path) -> None:
    _ffmpeg(["-i", str(src), "-vn", *_AUDIO, str(dst)])


def _silence(dst: Path, seconds: float) -> None:
    _ffmpeg(["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{seconds:.3f}", *_AUDIO, str(dst)])


def _synthesize(text: str, voice_name: str, rate: float, raw: Path, dead: set[str]) -> str | None:
    """Thử giọng đã chọn rồi các giọng dự phòng; trả tên giọng dùng được hoặc None.

    `dead`: giọng đã lỗi trong job này, không thử lại cho các câu sau (dịch vụ tắt
    thì mỗi lần thử mất trọn thời gian chờ)."""
    for candidate in [voice_name, *fallback_voices(voice_name)]:
        if str(candidate).strip().lower() == "none":
            return None
        if candidate in dead:
            continue
        try:
            made = voice.tts(text=text, voice_name=voice.parse_voice_name(candidate),
                             voice_rate=rate, voice_file=str(raw))
        except Exception as err:  # dịch vụ giọng lỗi: thử giọng sau
            logger.warning("giọng {} lỗi: {}", candidate, str(err)[:200])
            made = None
        if made is not None and raw.is_file() and raw.stat().st_size > 0:
            return candidate
        dead.add(candidate)
    return None


def _sentences(script: dict) -> list[tuple[str, str]]:
    items = [(f"hook_{k}", h) for k, h in enumerate(script["hooks"], 1)]
    items += [(f"body_{k}", b) for k, b in enumerate(script["body"], 1)]
    items.append(("cta", script["cta"]))
    return items


def _concat(parts: list[Path], gap: float, dst: Path) -> None:
    args: list[str] = []
    graph = []
    for k, p in enumerate(parts):
        args += ["-i", str(p)]
        pad = f",apad=pad_dur={gap:.3f}" if k < len(parts) - 1 and gap > 0 else ""
        graph.append(f"[{k}:a]aresample=48000{pad}[p{k}]")
    graph.append("".join(f"[p{k}]" for k in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1[a]")
    _ffmpeg([*args, "-filter_complex", ";".join(graph), "-map", "[a]", *_AUDIO, str(dst)])


def run_tts(ctx: JobContext, params: dict) -> StationResult:
    script = ctx.data.get("script")
    if not script or not script.get("hooks"):
        raise StationError("Chưa có kịch bản (trạm script phải chạy trước)")
    voice_name = voice_clone.resolve(ctx, str(params.get("voice") or DEFAULT_VOICE))
    try:
        rate = float(params.get("rate", 1.0))
        gap = float(params.get("gap", 0.15))
    except (TypeError, ValueError):
        raise StationError("Tốc độ đọc và khoảng nghỉ phải là số") from None
    if not 0.8 <= rate <= 1.3:
        raise StationError("Tốc độ đọc phải từ 0,8 đến 1,3")
    if not 0 <= gap <= 1:
        raise StationError("Khoảng nghỉ giữa câu phải từ 0 đến 1 giây")

    work = ctx.temp_dir("tts")
    log = logger.bind(job_id=ctx.job_id, station="tts")
    sentences: list[dict] = []
    notes: list[str] = []
    used_fallback = silent = False
    dead: set[str] = set()
    for sid, text in _sentences(script):
        tts_text = tts_text_for(text, voice_name)
        raw, wav = work / f"{sid}.raw.mp3", work / f"{sid}.wav"
        used = _synthesize(tts_text, voice_name, rate, raw, dead)
        if used is None:
            silent = True
            notes.append(f"Không đọc được câu «{sid}» bằng mọi giọng, chèn khoảng lặng")
            _silence(wav, len(text) / CHARS_PER_SECOND)
            used = "none"
        else:
            used_fallback |= used != voice_name
            _to_wav(raw, wav)
        raw.unlink(missing_ok=True)
        sentences.append({"id": sid, "text": text, "tts_text": tts_text, "audio": ctx.relpath(wav),
                          "duration": round(measure_duration(wav), 3), "voice_used": used})

    by_id = {s["id"]: s for s in sentences}
    rest = [s["id"] for s in sentences if not s["id"].startswith("hook_")]
    variants = []
    for k in range(1, len(script["hooks"]) + 1):
        order = [f"hook_{k}", *rest]
        out = work / f"voice_v{k}.wav"
        _concat([ctx.resolve(by_id[i]["audio"]) for i in order], gap, out)
        timeline, pos = [], 0.0
        for n, sid in enumerate(order):
            end = pos + by_id[sid]["duration"]
            timeline.append({"id": sid, "start": round(pos, 3), "end": round(end, 3)})
            pos = end + (gap if n < len(order) - 1 else 0)
        variants.append({"variant": k, "voice": ctx.relpath(out),
                         "duration": round(measure_duration(out), 3), "timeline": timeline})

    ctx.data["tts"] = {"sentences": sentences, "variants": variants}
    if used_fallback:
        notes.append("Giọng đã chọn lỗi, đã dùng giọng dự phòng cho một số câu")
    log.info("đọc {} câu, {} phiên bản", len(sentences), len(variants))
    fallback = "khong_giong" if silent else ("giong_du_phong" if used_fallback else None)
    return StationResult(fallback=fallback, notes=notes)


station("tts")(run_tts)
