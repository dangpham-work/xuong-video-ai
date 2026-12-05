"""Giọng FPT.AI TTS v5 (dịch vụ trả phí).

Tài liệu: https://docs.fpt.ai/docs/en/speech/api/text-to-speech (đọc ngày 05/12/2026)
- POST https://api.fpt.ai/hmi/tts/v5, header `api_key`, `voice`, `speed` (-3..+3), `format`.
- Thân request là chữ thuần, 3–5.000 ký tự.
- Trả JSON {"error": 0, "async": <link mp3>, ...}; file có sau 5 giây đến 2 phút, nên hỏi lại
  link cho tới khi tải được.
- Giọng: banmai, thuminh, leminh (Bắc); myan, giahuy (Trung); lannhi, linhsan (Nam).

Khóa: biến môi trường FPTAI_API_KEY, hoặc [fptai] api_key trong config.toml (đã gitignore).
Không ghi khóa vào log.
"""

import os
import tempfile
import time

import requests
from edge_tts import SubMaker
from loguru import logger

from app.config import config

PREFIX = "fptai:"
API_URL = "https://api.fpt.ai/hmi/tts/v5"
MIN_CHARS, MAX_CHARS = 3, 5000
POLL_INTERVAL_SECONDS = 2
POLL_TIMEOUT_SECONDS = 150
REQUEST_TIMEOUT = 60


def is_fptai_voice(voice_name: str | None) -> bool:
    return (voice_name or "").strip().lower().startswith(PREFIX)


def parse_voice(voice_name: str) -> str:
    name = (voice_name or "").strip()[len(PREFIX):].strip()
    for suffix in ("-Female", "-Male"):
        name = name.removesuffix(suffix)
    return name.strip()


def map_speed(voice_rate: float | None) -> str:
    """Tốc độ của repo gốc lấy 1.0 làm chuẩn; FPT.AI dùng -3..+3 (±0,5 ứng với ±3)."""
    rate = float(voice_rate or 1.0)
    return str(max(-3, min(3, round((rate - 1.0) * 6))))


def _api_key() -> str:
    cfg = config._cfg.get("fptai", {}) or {}
    return (os.getenv("FPTAI_API_KEY") or str(cfg.get("api_key") or "")).strip()


def _wait_for_file(url: str) -> bytes | None:
    deadline = time.monotonic() + POLL_TIMEOUT_SECONDS
    waited = 0.0
    while True:
        try:
            response = requests.get(url, timeout=REQUEST_TIMEOUT)
            if response.status_code == 200 and response.content:
                return response.content
        except requests.RequestException as exc:
            logger.info(f"fptai: chưa tải được file ({exc}), thử lại")
        if time.monotonic() >= deadline or waited >= POLL_TIMEOUT_SECONDS:
            return None
        time.sleep(POLL_INTERVAL_SECONDS)
        waited += POLL_INTERVAL_SECONDS


def synthesize(text: str, voice_name: str, voice_rate: float, voice_file: str) -> SubMaker | None:
    from app.services import voice as voice_service  # tránh import vòng

    key = _api_key()
    if not key:
        logger.error("fptai: chưa có khóa (đặt FPTAI_API_KEY trong .env hoặc [fptai] api_key)")
        return None
    text = (text or "").strip()
    if not MIN_CHARS <= len(text) <= MAX_CHARS:
        logger.error(f"fptai: kịch bản dài {len(text)} ký tự, FPT.AI nhận {MIN_CHARS}–{MAX_CHARS}")
        return None
    voice = parse_voice(voice_name)
    headers = {"api_key": key, "voice": voice, "speed": map_speed(voice_rate), "format": "mp3"}
    try:
        response = requests.post(API_URL, data=text.encode("utf-8"), headers=headers, timeout=REQUEST_TIMEOUT)
        result = response.json()
    except (requests.RequestException, ValueError) as exc:
        logger.error(f"fptai: gọi API lỗi: {type(exc).__name__}")
        return None
    if result.get("error") != 0 or not result.get("async"):
        logger.error(f"fptai: API báo lỗi {result.get('error')}: {result.get('message')}")
        return None

    logger.info(f"fptai: chờ file giọng {voice!r} (request {result.get('request_id', '')})")
    audio = _wait_for_file(result["async"])
    if audio is None:
        logger.error(f"fptai: file chưa sẵn sàng sau {POLL_TIMEOUT_SECONDS} giây")
        return None

    folder = os.path.dirname(os.path.abspath(voice_file))
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(suffix=".mp3", dir=folder)
    with os.fdopen(fd, "wb") as fh:
        fh.write(audio)
    os.replace(tmp, voice_file)

    duration = voice_service.get_audio_duration(voice_file)
    if duration <= 0:
        logger.error("fptai: file tải về không đọc được")
        return None
    # FPT.AI không trả mốc từng câu: chia mốc theo độ dài chữ như các giọng khác của repo gốc.
    sub_maker = voice_service.ensure_legacy_submaker_fields(SubMaker())
    return voice_service.populate_legacy_submaker_with_full_text(sub_maker, text, duration)
