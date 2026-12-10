"""Giọng riêng: nhân bản giọng của người đã đồng ý, bằng VieNeu-TTS (T3.10).

- Trong ô nhập công thức, giọng riêng có dạng `rieng:<uuid>`. File mẫu nằm ở thư mục
  `voices/` của đúng workspace đó, nên job của shop khác không tìm thấy.
- VieNeu chỉ giữ giọng thêm vào trong RAM và dùng chung cho mọi khách, nên mỗi job nạp lại
  giọng trước khi đọc. Tên trên máy chủ có tiền tố `rieng-`; khách gõ thẳng
  `vieneu:rieng-…` để mượn giọng người khác thì bị từ chối.
- Video dùng giọng riêng luôn gắn nhãn AI.
"""

from __future__ import annotations

import re
import subprocess
import unicodedata
import uuid
from functools import lru_cache
from pathlib import Path

import requests
import yaml

from app.xvai import vieneu_tts
from app.xvai.ai_flags import force_ai_label
from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.station import StationError

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "xvai" / "giong_rieng.yaml"
PREFIX = "rieng:"
VOICES_DIR = "voices"
NOT_FOUND = "Không có giọng riêng này, hãy chọn giọng khác"
# Chỉ nhận định dạng âm thanh thật: danh sách phát (HLS, concat) có thể bắt FFmpeg đọc file khác.
_FORMATS = "wav,mp3,mov,mp4,m4a,matroska,webm,ogg,aac,flac"


class SampleError(ValueError):
    """Đoạn mẫu không dùng được; nội dung lỗi hiện cho khách."""


class CheckUnavailable(RuntimeError):
    """Máy chủ chưa kiểm được lời đồng ý."""


@lru_cache(maxsize=1)
def settings() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return " ".join("".join(c for c in decomposed if not unicodedata.combining(c)).split())


def sample_path(voices_dir: Path, choice: str) -> Path | None:
    """File mẫu của `rieng:<uuid>` trong thư mục giọng của workspace; không có thì None."""
    try:
        voice_id = uuid.UUID(choice.strip()[len(PREFIX):].strip())
    except ValueError:
        return None
    path = voices_dir / f"{voice_id}.wav"
    return path if path.is_file() else None


def choice_error(choice: str, voices_dir: Path) -> str | None:
    """Lỗi của giọng khách chọn, hoặc None nếu dùng được."""
    choice = choice.strip()
    if choice.lower().startswith(PREFIX):
        return None if sample_path(voices_dir, choice) else NOT_FOUND
    if vieneu_tts.is_vieneu_voice(choice) and vieneu_tts.is_private(vieneu_tts.parse_voice(choice)):
        return NOT_FOUND
    return None


def resolve(ctx: JobContext, choice: str) -> str:
    """Đổi giọng khách chọn thành tên giọng cho trạm đọc; giọng riêng thì nạp lên VieNeu."""
    voices_dir = ctx.job_dir.parent / VOICES_DIR
    if error := choice_error(choice, voices_dir):
        raise StationError(error)
    if not choice.strip().lower().startswith(PREFIX):
        return choice
    path = sample_path(voices_dir, choice)
    name = vieneu_tts.PRIVATE_PREFIX + path.stem
    try:
        vieneu_tts.add_voice(name, path)
    except requests.RequestException as err:
        # Không tự đổi sang giọng khác: khách trả tiền để nghe đúng giọng của mình.
        raise StationError(f"Chưa nạp được giọng riêng ({type(err).__name__}), hãy chạy lại") from None
    force_ai_label(ctx, "Giọng đọc nhân bản bằng AI")
    return vieneu_tts.PREFIX + name


def convert_sample(src: Path, dst: Path) -> None:
    """Đổi đoạn ghi âm khách gửi thành WAV 24 kHz một kênh, dài tối đa `max_seconds`."""
    conf = settings()
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y", "-format_whitelist", _FORMATS,
         "-protocol_whitelist", "file", "-i", str(src), "-vn", "-t", str(conf["max_seconds"]),
         "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(dst)],
        capture_output=True, text=True, timeout=60, check=False)
    if proc.returncode != 0 or not dst.is_file():
        raise SampleError("Không đọc được file ghi âm, hãy gửi file mp3, m4a hoặc wav")
    if (dst.stat().st_size - 44) / (24000 * 2) < conf["min_seconds"]:
        raise SampleError(f"Đoạn ghi âm quá ngắn, cần ít nhất {conf['min_seconds']} giây")


def _is_consent(heard: str) -> bool:
    conf, text = settings(), _plain(heard)
    in_order = r"\b.*\b".join(re.escape(w) for w in conf["consent_words"])
    return re.search(rf"\b{in_order}\b", text) is not None and not any(w in text for w in conf["refuse_words"])


def check_consent(sample: Path) -> str:
    """Chép lời đoạn mẫu và đòi có câu đồng ý. Không kiểm được thì từ chối, không cho qua."""
    from app.xvai.stations import transcribe

    conf = transcribe.load_config()
    try:
        model = transcribe.load_model(*transcribe.choose_model(conf), allow_download=False)
        # Không đưa gợi ý vào Whisper: gợi ý có câu đồng ý thì model có thể tự "nghe" ra câu đó.
        segments, _ = model.transcribe(str(sample), language="vi", vad_filter=True, beam_size=5)
        heard = " ".join(s.text.strip() for s in segments)
    except Exception as err:
        raise CheckUnavailable(type(err).__name__) from None
    if not _is_consent(heard):
        raise SampleError(f"Chưa nghe thấy câu đồng ý. Hãy ghi âm lại, đọc rõ: «{settings()['consent_text']}»")
    return heard
