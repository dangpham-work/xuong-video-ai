"""Các trạm bản địa hóa video (M10): `translate`, `dub`, `separate_audio`, `desub`, `plan_localize`.

Theo quyết định 05/12/2026: chỉ dùng cho video người dùng có quyền dùng (ô xác nhận bắt
buộc trong công thức), không có remix chống trùng lặp, không xóa watermark hay logo.
`desub` chỉ xóa phụ đề cứng ở vùng đáy khung.
"""

from __future__ import annotations

import subprocess
import wave
from functools import lru_cache
from pathlib import Path
from string import Template

import yaml
from loguru import logger

from app.xvai import ai_services, cost, voice_clone
from app.xvai.ai_flags import ai_label_on
from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.media import current_media
from app.xvai.pipeline.station import StationError, StationResult, station
from app.xvai.pipeline.timeline import TimelineError, dump_timeline, load_timeline
from app.xvai.render.probe import ProbeError, probe_streams
from app.xvai.stations import ingest, script
from app.xvai.stations import tts as tts_station
from app.xvai.stations.caption import lines_for_sentence
from app.xvai.tts_bridge import tts_text_for
from app.xvai.vi_text import to_nfc

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "ban_dia_hoa.yaml"
RATE = 48000


@lru_cache(maxsize=1)
def load_config() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def _video(ctx: JobContext) -> dict:
    item = next((m for m in current_media(ctx) if m["kind"] == "video"), None)
    if item is None:
        raise StationError("Cần một video để bản địa hóa")
    return item


def _translate_batch(ctx: JobContext, batch: list[dict]) -> list[str]:
    cps = load_config()["chars_per_second"]
    listing = "\n".join(f"{i}. [{max(8, round((s['end'] - s['start']) * cps))}] {s['text']}"
                        for i, s in enumerate(batch, 1))
    prompt = Template(script.load_prompts()["translate_user"]).safe_substitute(lines=listing, count=len(batch))
    error = None
    for _ in range(2):
        raw = script.call_llm(ctx, prompt)
        cost.record(ctx, "translate", "llm", usd=script.llm_usd(ctx))
        try:
            data = script._loads_lenient(raw)
            lines = [to_nfc(str(x)).strip() for x in data["lines"]]
            if len(lines) == len(batch) and all(lines):
                return lines
            error = f"trả {len(lines)} câu, cần {len(batch)}"
        except (script.ScriptInvalid, KeyError, TypeError) as err:
            error = str(err)[:150]
    raise ValueError(error)


def run_translate(ctx: JobContext, params: dict) -> StationResult:
    if params.get("rights") is not True:
        raise StationError("Cần xác nhận bạn có quyền dùng video này")
    conf = load_config()
    item = _video(ctx)
    if item["duration"] > conf["max_video_seconds"]:
        raise StationError(f"Video dài quá {conf['max_video_seconds'] // 60} phút, hãy cắt ngắn trước")
    block = ctx.data.get("transcribe") or {}
    segments = [s for s in block.get("segments", []) if s["src"] == item["path"]]
    if not segments:
        raise StationError("Không nghe được lời nói trong video (video không có lời, hoặc máy chủ chưa có model chép lời)")
    if block.get("language") == "vi":
        texts = [s["text"] for s in segments]  # lời gốc đã là tiếng Việt: chỉ lồng giọng mới
    else:
        if not script.llm_ready(ctx):
            raise StationError("Máy chủ chưa cấu hình LLM nên chưa dịch được")
        texts, size = [], conf["batch_size"]
        try:
            for i in range(0, len(segments), size):
                texts += _translate_batch(ctx, segments[i : i + size])
        except Exception as err:
            logger.bind(job_id=ctx.job_id, station="translate").warning("dịch lỗi: {}", str(err)[:300])
            if type(err).__name__ == "ShopKeyError":  # T4.5: báo shop sửa khóa, không dùng khóa của Xưởng
                raise StationError(str(err)) from None
            raise StationError("Dịch lời video lỗi, hãy thử chạy lại job") from None
    ctx.data["translate"] = {"lines": [{"start": s["start"], "end": s["end"], "source": s["text"], "text": t}
                                       for s, t in zip(segments, texts)]}
    return StationResult()


def _read_wav(path: Path):
    import numpy as np

    with wave.open(str(path), "rb") as fh:
        return np.frombuffer(fh.readframes(fh.getnframes()), dtype=np.int16).reshape(-1, 2)


def run_dub(ctx: JobContext, params: dict) -> StationResult:
    import numpy as np

    lines = (ctx.data.get("translate") or {}).get("lines") or []
    if not lines:
        raise StationError("Chưa có lời dịch (trạm translate phải chạy trước)")
    limit = float(load_config()["max_speedup"])
    voice_name = voice_clone.resolve(ctx, str(params.get("voice") or tts_station.DEFAULT_VOICE))
    duration = float(_video(ctx)["duration"])
    work = ctx.temp_dir("dub")
    track = np.zeros((round(duration * RATE), 2), dtype=np.int16)
    placed, dead, long_lines, cursor, used_fallback = [], set(), [], 0.0, False
    for i, line in enumerate(lines):
        raw, wav = work / f"cau_{i:03d}.raw.mp3", work / f"cau_{i:03d}.wav"
        used = tts_station._synthesize(tts_text_for(line["text"], voice_name), voice_name, 1.0, raw, dead)
        if used is None:
            raise StationError("Không có giọng đọc nào dùng được để lồng tiếng")
        used_fallback |= used != voice_name
        tts_station._to_wav(raw, wav)
        raw.unlink(missing_ok=True)
        length = tts_station.measure_duration(wav)
        start = max(line["start"], cursor)
        stop = lines[i + 1]["start"] if i + 1 < len(lines) else duration
        room = max(0.2, stop - start)
        if length > room:
            tempo = min(limit, length / room)
            fast = work / f"cau_{i:03d}.nhanh.wav"
            tts_station._ffmpeg(["-i", str(wav), "-af", f"atempo={tempo:.4f}", *tts_station._AUDIO, str(fast)])
            wav = fast
            length = tts_station.measure_duration(wav)
            if length > room + 0.1:
                long_lines.append(i + 1)
        data = _read_wav(wav)
        at = round(start * RATE)
        data = data[: max(0, len(track) - at)]
        track[at : at + len(data)] = data
        cursor = start + length
        if start < duration - 0.05:
            placed.append({"text": line["text"], "start": round(start, 3), "end": round(min(cursor, duration), 3)})
    out = work / "long_tieng.wav"
    with wave.open(str(out), "wb") as fh:
        fh.setnchannels(2)
        fh.setsampwidth(2)
        fh.setframerate(RATE)
        fh.writeframes(track.tobytes())
    ctx.data["dub"] = {"voice": ctx.relpath(out), "lines": placed, "long_lines": long_lines}
    notes = []
    if long_lines:
        notes.append(f"Câu {', '.join(map(str, long_lines))} vẫn dài hơn cảnh gốc sau khi tăng tốc "
                     f"{limit:g} lần; nên nghe lại".replace(".", ",", 1))
    if cursor > duration + 0.1:
        notes.append("Lời lồng tiếng dài hơn video, phần cuối bị cắt")
    if used_fallback:
        notes.append("Giọng đã chọn lỗi, đã dùng giọng dự phòng cho một số câu")
    return StationResult(fallback="cau_dai" if long_lines else ("giong_du_phong" if used_fallback else None), notes=notes)


def run_separate_audio(ctx: JobContext, params: dict) -> StationResult:
    item = _video(ctx)
    work = ctx.temp_dir("separate_audio")
    ctx.data["separate_audio"] = {"background": None}
    audio, raw, out = work / "goc.wav", work / "nen.raw", work / "nen.wav"
    try:
        tts_station._to_wav(ctx.resolve(item["path"]), audio)
        res = ai_services.call("separate", audio, raw, {"stem": "no_vocals"})
        cost.record(ctx, "separate_audio", "separate", res.cost_usd, res.gpu_seconds)
        tts_station._to_wav(raw, out)
    except (ai_services.ServiceUnavailable, StationError) as err:
        return StationResult(fallback="tieng_goc_nho",
                             notes=[f"Không tách được nhạc nền ({str(err)[:150]}), giữ tiếng gốc ở mức nhỏ"])
    ctx.data["separate_audio"]["background"] = ctx.relpath(out)
    return StationResult()


def run_desub(ctx: JobContext, params: dict) -> StationResult:
    item = _video(ctx)
    work = ctx.temp_dir("desub")
    raw, norm, out = work / "raw.mp4", work / "norm.mp4", work / "sach_chu.mp4"
    conf = ingest.load_config()
    try:
        res = ai_services.call("desub", ctx.resolve(item["path"]), raw, {"target": "subtitle", "region": "bottom"})
        cost.record(ctx, "desub", "desub", res.cost_usd, res.gpu_seconds)
        ingest.normalize_video(raw, norm, conf["target_fps"], conf["normalize_timeout"])
        info = probe_streams(norm)
        if abs(info["duration"] - item["duration"]) > 0.5:
            raise ai_services.ServiceUnavailable("video trả về lệch độ dài")
        # Giữ tiếng gốc: dịch vụ có thể trả video không tiếng.
        tts_station._ffmpeg(["-i", str(norm), "-i", str(ctx.resolve(item["path"])), "-map", "0:v:0", "-map", "1:a:0?",
                             "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", str(out)])
        info = probe_streams(out)
    except (ai_services.ServiceUnavailable, StationError, ProbeError, subprocess.TimeoutExpired) as err:
        return StationResult(fallback="giu_chu_cu", notes=[f"Không xóa được phụ đề cứng ({str(err)[:150]}), giữ hình gốc"])
    ctx.data["desub"] = {"src": ctx.relpath(out), "width": info["width"], "height": info["height"]}
    return StationResult()


def run_plan_localize(ctx: JobContext, params: dict) -> StationResult:
    conf, item, dub = load_config(), _video(ctx), ctx.data.get("dub")
    if not dub:
        raise StationError("Chưa có giọng lồng tiếng (trạm dub phải chạy trước)")
    clean = ctx.data.get("desub") or {}
    background = (ctx.data.get("separate_audio") or {}).get("background")
    total = round(float(item["duration"]), 3)
    vertical = item["width"] / max(1, item["height"]) <= 0.65
    texts = []
    for line in dub["lines"]:
        if line["end"] - line["start"] >= 0.05:
            texts += [ln | {"style": "caption"} for ln in lines_for_sentence(line["text"], line["start"], line["end"])
                      if ln["end"] > ln["start"]]
    metadata = {"template": "ban_dia_hoa_video", "variant": 1, "source": "plan_localize"}
    if ai_label_on(ctx, params.get("ai_label", True)):
        from app.xvai.stations.plan_sales import ai_label_text, ai_metadata

        texts.append({"text": ai_label_text(), "start": 0.0, "end": total, "style": "label"})
        metadata["ai_disclosure"] = ai_metadata()
    data = {"version": 1, "canvas": {"width": 1080, "height": 1920, "fps": 30},
            "clips": [{"src": clean.get("src") or item["path"], "in": 0.0, "out": total,
                       "fit": "cover" if vertical else "blur", "transition": "none"}],
            "audio": {"voice": dub["voice"], "music": background, "auto_ducking": False,
                      "music_volume": conf["background_volume"],
                      "source_volume": 0.0 if background else conf["source_bed_volume"]},
            "texts": texts, "metadata": metadata}
    try:
        timeline = load_timeline(data)
    except TimelineError as err:
        raise StationError(f"Lập Timeline lỗi: {err}") from None
    path = ctx.job_dir / "output" / "timeline_v1.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    dump_timeline(timeline, path)
    ctx.data["plan_localize"] = {
        "timelines": [ctx.relpath(path)], "template": "ban_dia_hoa_video",
        "report": [f"Đã lồng tiếng {len(dub['lines'])} câu, {len(dub['long_lines'])} câu cần nghe lại"]}
    return StationResult()


station("translate")(run_translate)
station("dub")(run_dub)
station("separate_audio")(run_separate_audio)
station("desub")(run_desub)
station("plan_localize")(run_plan_localize)
