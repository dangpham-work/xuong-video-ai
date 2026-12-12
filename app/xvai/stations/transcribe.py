"""Trạm `transcribe` (M3): chép lời clip có tiếng nói, kèm mốc từng từ.

Dùng faster-whisper (`language="vi"`, `word_timestamps=True`, `initial_prompt`
từ YAML). Model chọn theo máy: `model_cpu` hoặc `model_gpu` khi có CUDA. Mặc
định chỉ dùng model đặt sẵn ở `models/whisper-<tên>/`; không có model hoặc lỗi
thì bỏ qua kèm ghi chú (công thức bán hàng không bắt buộc có lời gốc).
"""

from __future__ import annotations

import subprocess
import wave
from functools import lru_cache
from pathlib import Path

import yaml
from loguru import logger

from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.media import current_media
from app.xvai.pipeline.station import StationResult, station
from app.xvai.vi_text import to_nfc

ROOT = Path(__file__).resolve().parents[3]
CONFIG_PATH = ROOT / "config" / "xvai" / "transcribe.yaml"
MODELS_DIR = ROOT / "models"


class ModelMissingError(RuntimeError):
    """Không nạp được model chép lời."""


@lru_cache(maxsize=1)
def load_config() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def _cuda_devices() -> int:
    try:
        import ctranslate2

        return ctranslate2.get_cuda_device_count()
    except Exception:
        return 0


def choose_model(conf: dict) -> tuple[str, str, str]:
    if _cuda_devices() > 0:
        return conf["model_gpu"], "cuda", conf["compute_gpu"]
    return conf["model_cpu"], "cpu", conf["compute_cpu"]


@lru_cache(maxsize=2)
def load_model(name: str, device: str, compute: str, allow_download: bool = False):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise ModelMissingError("Máy chủ chưa cài faster-whisper") from None
    local = MODELS_DIR / f"whisper-{name}"
    if (local / "model.bin").is_file():
        path = str(local)
    elif allow_download:
        path = name
    else:
        raise ModelMissingError(f"Chưa có model, hãy đặt model vào models/whisper-{name}/")
    logger.info("nạp model chép lời {} ({}, {})", path, device, compute)
    try:
        return WhisperModel(path, device=device, compute_type=compute)
    except Exception as err:
        raise ModelMissingError(f"Không nạp được model {name}: {str(err)[:200]}") from None


def _words(seg, offset: float = 0.0) -> list[dict]:
    words = []
    for w in seg.words or []:
        text = to_nfc(w.word).strip()
        if text:
            words.append({"w": text, "start": round(float(w.start) + offset, 3),
                          "end": round(float(w.end) + offset, 3)})
    return words


RATE = 16_000
CUT_WINDOW = 20  # tìm chỗ im nhất trong 20 giây cuối của khúc để không cắt ngang câu


def _chunks(path: Path, work: Path, seconds: float):
    """Từng khúc (mốc bắt đầu, mẫu float32 16 kHz) của file dài; mỗi lúc chỉ giữ một khúc trong RAM."""
    import numpy as np

    wav = work / "chep_loi.wav"
    try:
        proc = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y", "-i", str(path), "-vn",
                               "-ar", str(RATE), "-ac", "1", "-c:a", "pcm_s16le", str(wav)],
                              capture_output=True, text=True, timeout=1800, check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg không tách được tiếng: {proc.stderr.strip()[-200:]}")
        with wave.open(str(wav), "rb") as fh:
            total, size, pos = fh.getnframes(), int(seconds * RATE), 0
            while pos < total:
                fh.setpos(pos)
                data = np.frombuffer(fh.readframes(min(size, total - pos)), dtype=np.int16)
                if pos + len(data) < total:
                    step = RATE // 4
                    tail = data[-min(len(data) // 2, CUT_WINDOW * RATE):]
                    blocks = tail[: len(tail) // step * step].reshape(-1, step).astype(np.float32)
                    quiet = int(np.argmin((blocks ** 2).mean(axis=1)))
                    data = data[: len(data) - len(tail) + quiet * step + step // 2]
                yield pos / RATE, data.astype(np.float32) / 32768
                pos += len(data)
    finally:
        wav.unlink(missing_ok=True)


def run_transcribe(ctx: JobContext, params: dict) -> StationResult:
    conf = load_config()
    log = logger.bind(job_id=ctx.job_id, station="transcribe")
    targets = [m for m in current_media(ctx) if m.get("kind") == "video" and m.get("has_audio")]
    segments: list[dict] = []
    notes: list[str] = []
    detected: list[str] = []
    ctx.data["transcribe"] = {"segments": segments}
    if not targets:
        return StationResult()

    # language: "vi" (mặc định trong YAML), mã khác, hoặc "auto" để Whisper tự nhận (bản địa hóa M10).
    language = str(params.get("language") or conf["language"])
    language = None if language == "auto" else language
    name, device, compute = choose_model(conf)
    try:
        model = load_model(name, device, compute, allow_download=bool(conf.get("allow_download")))
    except ModelMissingError as err:
        log.warning("bỏ qua chép lời: {}", err)
        return StationResult(fallback="khong_chep_loi", notes=[f"Bỏ qua chép lời: {err}"])

    for item in targets:
        try:
            path, limit = ctx.resolve(item["path"]), float(conf.get("chunk_seconds") or 600)
            long = float(item.get("duration") or 0) > limit
            for offset, audio in _chunks(path, ctx.temp_dir("transcribe"), limit) if long else [(0.0, str(path))]:
                result, info = model.transcribe(
                    audio,
                    language=language,
                    word_timestamps=True,
                    initial_prompt=conf.get("initial_prompt") or None,
                    vad_filter=bool(conf.get("vad_filter", True)),
                    beam_size=int(conf.get("beam_size", 5)),
                )
                detected.append(getattr(info, "language", None) or "")
                for seg in result:
                    text = to_nfc(seg.text).strip()
                    if text:
                        segments.append({"src": item["path"], "start": round(float(seg.start) + offset, 3),
                                         "end": round(float(seg.end) + offset, 3), "text": text,
                                         "words": _words(seg, offset)})
        except Exception as err:  # một clip lỗi không làm hỏng cả job
            notes.append(f"Không chép lời được «{item['original_name']}»: {str(err)[:200]}")
    ctx.data["transcribe"]["language"] = language or (max(set(detected), key=detected.count) if detected else None)
    log.info("chép lời {} đoạn từ {} clip", len(segments), len(targets))
    return StationResult(notes=notes)


station("transcribe")(run_transcribe)
