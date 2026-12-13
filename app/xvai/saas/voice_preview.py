"""Nghe thử giọng (T6.8, Figma khung 11 và nút "Nghe cả bài" ở khung 06).

Đọc một câu ngắn bằng giọng khách chọn, không tạo job, không trừ credit; giới hạn số lần mỗi giờ
theo shop vì mỗi lần tốn máy đọc giọng. Giọng riêng cũng nghe thử được (nạp mẫu lên VieNeu như lúc dựng).
"""

from __future__ import annotations

import tempfile
import threading
import time
from collections import defaultdict, deque
from functools import lru_cache
from pathlib import Path

import yaml

from app.xvai import vieneu_tts, voice_clone
from app.xvai.tts_bridge import tts_text_for
from app.xvai.vi_text import to_nfc

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "giong_doc.yaml"


class PreviewError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


@lru_cache(maxsize=1)
def settings() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def describe(value: str) -> dict:
    name = value.removeprefix(vieneu_tts.PREFIX)
    meta = (settings().get("voices") or {}).get(name) or {}
    return {"value": value, "name": name, "gender": meta.get("gender"), "region": meta.get("region")}


class HourLimiter:
    """Đếm lần nghe thử theo shop trong 1 giờ (bộ nhớ tiến trình, như giới hạn đăng nhập)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, limit: int, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > 3600:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = HourLimiter()


def _voice_name(choice: str, voices_dir: Path) -> str:
    if error := voice_clone.choice_error(choice, voices_dir):
        raise PreviewError(422, error)
    if not choice.lower().startswith(voice_clone.PREFIX):
        return choice
    path = voice_clone.sample_path(voices_dir, choice)
    name = vieneu_tts.PRIVATE_PREFIX + path.stem
    try:
        vieneu_tts.add_voice(name, path)
    except Exception:  # noqa: BLE001 - máy đọc giọng lỗi: báo bận, không lộ chi tiết
        raise PreviewError(503, "Máy đọc giọng đang bận, hãy thử lại sau ít phút") from None
    return vieneu_tts.PREFIX + name


def synthesize(workspace_key: str, choice: str, text: str, speed: float, voices_dir: Path) -> bytes:
    from app.services import voice

    conf = settings()["preview"]
    text = to_nfc(str(text or "")).strip()
    if not text:
        raise PreviewError(422, "Nhập câu muốn nghe thử")
    if len(text) > int(conf["max_chars"]):
        raise PreviewError(422, f"Câu nghe thử dài quá {conf['max_chars']} ký tự")
    if not 0.8 <= speed <= 1.3:
        raise PreviewError(422, "Tốc độ đọc phải từ 0,8 đến 1,3")
    choice = to_nfc(str(choice or "")).strip()
    name = _voice_name(choice, voices_dir)
    if not limiter.allow(workspace_key, int(conf["per_hour"])):
        raise PreviewError(429, f"Shop đã nghe thử {conf['per_hour']} lần trong 1 giờ. Hãy thử lại sau.")
    with tempfile.TemporaryDirectory(prefix="xvai-nghe-thu-") as tmp:
        out = Path(tmp) / "nghe-thu.mp3"
        try:
            made = voice.tts(text=tts_text_for(text, name), voice_name=voice.parse_voice_name(name),
                             voice_rate=speed, voice_file=str(out))
        except Exception:  # noqa: BLE001
            made = None
        if made is None or not out.is_file() or out.stat().st_size == 0:
            raise PreviewError(503, "Máy đọc giọng đang bận, hãy thử lại sau ít phút")
        return out.read_bytes()
