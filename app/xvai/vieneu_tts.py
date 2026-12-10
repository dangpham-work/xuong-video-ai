"""Giọng VieNeu-TTS v3 Turbo qua server chuẩn OpenAI của VieNeu (`apps/openai_speech.py`).

- Tên giọng: `vieneu:<tên giọng>`, ví dụ `vieneu:Ngọc Linh` (danh sách: GET /v1/voices).
- Đọc từng câu (cắt câu giống bộ ghép phụ đề), nên biết được thời lượng thật của từng câu và
  ghi vào SubMaker kiểu cũ (`subs`/`offset`): phụ đề khớp theo câu dù VieNeu không trả mốc từ.
- Server chỉ nhận `pcm` hoặc `wav`; nhận `pcm` 48 kHz rồi dùng FFmpeg ghi ra mp3.
- Server CPU chỉ chạy 1 luồng: gặp 429 thì chờ theo Retry-After rồi thử lại.
- `speed` bị server bỏ qua nên không gửi.

Cấu hình trong config.toml:
    [vieneu]
    base_url = "http://127.0.0.1:8000"
    model = "vieneu-v3-turbo"
    api_key = ""
Biến môi trường XVAI_VIENEU_BASE_URL (dùng trong Docker) thắng base_url trong file.
"""

import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

import requests
from edge_tts import SubMaker
from loguru import logger

from app.config import config
from app.utils import utils
from app.xvai.vi_text import to_nfc

PREFIX = "vieneu:"
PRIVATE_PREFIX = "rieng-"  # giọng riêng của khách (voice_clone.py), không liệt kê, không cho gọi thẳng
SAMPLE_RATE = 48_000
SENTENCE_GAP_SECONDS = 0.2
MAX_ATTEMPTS = 5
REQUEST_TIMEOUT = 300


def is_vieneu_voice(voice_name: str | None) -> bool:
    return (voice_name or "").strip().lower().startswith(PREFIX)


def parse_voice(voice_name: str) -> str:
    name = to_nfc((voice_name or "").strip()[len(PREFIX):].strip())
    for suffix in ("-Female", "-Male"):
        name = name.removesuffix(suffix)
    return name.strip()


def is_private(name: str) -> bool:
    return name.strip().lower().startswith(PRIVATE_PREFIX)


def add_voice(name: str, sample: Path) -> None:
    """Nạp giọng từ đoạn mẫu 3–8 giây. VieNeu giữ trong RAM; gửi lại cùng tên là ghi đè."""
    settings = _settings()
    headers = {"Authorization": f"Bearer {settings['api_key']}"} if settings["api_key"] else {}
    with open(sample, "rb") as fh:
        response = requests.post(f"{settings['base_url']}/v1/voices", data={"name": name},
                                 files={"file": ("mau.wav", fh, "audio/wav")}, headers=headers, timeout=120)
    response.raise_for_status()


def _settings() -> dict:
    cfg = dict(config._cfg.get("vieneu", {}) or {})
    base_url = os.getenv("XVAI_VIENEU_BASE_URL") or cfg.get("base_url") or "http://127.0.0.1:8000"
    return {
        "base_url": str(base_url).rstrip("/"),
        "model": cfg.get("model") or "vieneu-v3-turbo",
        "api_key": cfg.get("api_key") or os.getenv("VIENEU_API_KEY", ""),
    }


def get_voices(*, fallback: bool = True) -> list[str]:
    """Lấy danh sách ID giọng từ server VieNeu, giữ URL và thông tin nhạy cảm khỏi log."""
    settings = _settings()
    headers = {}
    if settings["api_key"]:
        headers["Authorization"] = f"Bearer {settings['api_key']}"

    try:
        response = requests.get(
            f"{settings['base_url']}/v1/voices", headers=headers, timeout=5
        )
        if response.status_code != 200:
            logger.warning(f"vieneu voice list request failed (HTTP {response.status_code})")
            return ["vieneu:Trúc Ly"] if fallback else []

        data = response.json()
        # Server VieNeu trả {"object": "list", "data": [...]}; "voices" là dạng cũ.
        entries = (data.get("data") or data.get("voices")) if isinstance(data, dict) else None
        if not isinstance(entries, list):
            raise ValueError("invalid voice list")

        voices = []
        for entry in entries:
            voice_id = entry.get("id") if isinstance(entry, dict) else None
            if isinstance(voice_id, str) and voice_id.strip() and not is_private(voice_id):
                name = to_nfc(voice_id.strip())
                value = f"{PREFIX}{name}"
                if value not in voices:
                    voices.append(value)
        if not voices:
            raise ValueError("invalid voice list")
        return voices
    except Exception as exc:
        logger.warning(f"vieneu voice list unavailable ({type(exc).__name__})")
        return ["vieneu:Trúc Ly"] if fallback else []


def _sentences(text: str) -> list[str]:
    from app.services import voice  # tránh import vòng: voice gọi lại module này

    formatted = voice._format_text(text)
    return [
        line for line in utils.split_string_by_punctuations(formatted)
        if re.sub(r"[_\W]+", "", line)
    ]


def _speak(sentence: str, voice: str, settings: dict) -> bytes | None:
    headers = {"Content-Type": "application/json"}
    if settings["api_key"]:
        headers["Authorization"] = f"Bearer {settings['api_key']}"
    payload = {
        "model": settings["model"], "voice": voice, "input": sentence,
        "response_format": "pcm", "sample_rate": SAMPLE_RATE,
    }
    url = f"{settings['base_url']}/v1/audio/speech"
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = requests.post(url, json=payload, headers=headers, timeout=REQUEST_TIMEOUT)
        except requests.RequestException as exc:
            logger.error(f"vieneu: không gọi được {url} (lần {attempt}): {exc}")
            time.sleep(min(2 * attempt, 10))
            continue
        if response.status_code == 429:
            wait = float(response.headers.get("Retry-After", 1) or 1)
            logger.info(f"vieneu: server bận (429), chờ {wait}s rồi thử lại (lần {attempt})")
            time.sleep(wait)
            continue
        if response.status_code != 200:
            logger.error(f"vieneu: lỗi {response.status_code}: {response.text[:200]}")
            return None
        if not response.content:
            logger.error("vieneu: server trả audio rỗng")
            return None
        return response.content
    logger.error(f"vieneu: hết {MAX_ATTEMPTS} lần thử")
    return None


def _write_mp3(pcm: bytes, voice_file: str) -> bool:
    os.makedirs(os.path.dirname(os.path.abspath(voice_file)), exist_ok=True)
    fd, tmp = tempfile.mkstemp(suffix=".mp3", dir=os.path.dirname(os.path.abspath(voice_file)))
    os.close(fd)
    command = [
        utils.get_ffmpeg_binary(), "-y", "-v", "error", "-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", "1",
        "-i", "pipe:0", "-c:a", "libmp3lame", "-q:a", "2", tmp,
    ]
    try:
        subprocess.run(command, input=pcm, check=True, capture_output=True, timeout=300)
        os.replace(tmp, voice_file)
        return True
    except (subprocess.SubprocessError, OSError) as exc:
        stderr = getattr(exc, "stderr", b"") or b""
        logger.error(f"vieneu: FFmpeg không ghi được mp3: {exc} {stderr[-300:]!r}")
        if os.path.exists(tmp):
            os.remove(tmp)
        return False


def synthesize(text: str, voice_name: str, voice_file: str) -> SubMaker | None:
    voice = parse_voice(voice_name)
    if not voice:
        logger.error(f"vieneu: thiếu tên giọng trong {voice_name!r}")
        return None
    settings = _settings()
    sentences = _sentences(text)
    if not sentences:
        logger.error("vieneu: kịch bản không có câu nào để đọc")
        return None

    gap = b"\x00\x00" * int(SAMPLE_RATE * SENTENCE_GAP_SECONDS)
    audio, subs, offsets, cursor = bytearray(), [], [], 0.0
    logger.info(f"vieneu: đọc {len(sentences)} câu bằng giọng {voice!r}")
    for index, sentence in enumerate(sentences):
        pcm = _speak(sentence, voice, settings)
        if pcm is None:
            return None
        if index:
            audio += gap
            cursor += SENTENCE_GAP_SECONDS
        seconds = len(pcm) / (2 * SAMPLE_RATE)
        subs.append(sentence)
        offsets.append((round(cursor * 1e7), round((cursor + seconds) * 1e7)))
        audio += pcm
        cursor += seconds

    if not _write_mp3(bytes(audio), voice_file):
        return None
    sub_maker = SubMaker()
    sub_maker.subs = subs
    sub_maker.offset = offsets
    return sub_maker
