"""Fixture chung cho Giai đoạn 3: giọng đọc giả, dịch vụ AI giả."""

import shutil
import subprocess
from pathlib import Path

import pytest

from app.xvai import ai_services


@pytest.fixture
def fake_voice(monkeypatch):
    """Giọng đọc giả: tiếng sin dài len/15 giây. Trả danh sách câu đã đọc."""
    from app.services import voice as voice_service
    from app.xvai.stations import script as script_station

    spoken = []

    def tts(text, voice_name, voice_rate, voice_file, **kw):
        spoken.append(text)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        f"sine=frequency=260:sample_rate=24000:duration={max(0.4, len(text) / 15):.3f}",
                        voice_file], check=True)
        return object()

    monkeypatch.setattr(script_station, "llm_configured", lambda: False)
    monkeypatch.setattr(voice_service, "tts", tts)
    monkeypatch.setattr(voice_service, "parse_voice_name", lambda v: v)
    return spoken


@pytest.fixture
def no_services(monkeypatch):
    for name in ai_services.SERVICES:
        monkeypatch.delenv(f"XVAI_SVC_{name.upper()}_URL", raising=False)


@pytest.fixture
def fake_service(monkeypatch):
    """`fake_service(tên, file kết quả)`: dịch vụ trả đúng file đó. Trả danh sách lần gọi."""
    results: dict[str, Path] = {}
    calls: list[dict] = []

    def call(name, src, dst, params=None, src2=None):
        if name not in results:
            raise ai_services.ServiceUnavailable(f"chưa cấu hình dịch vụ {name}")
        calls.append({"name": name, "src": Path(src), "src2": src2, "params": params})
        shutil.copyfile(results[name], dst)
        return ai_services.ServiceResult(Path(dst), None, 36.0)

    monkeypatch.setattr(ai_services, "call", call)

    def register(name, path):
        results[name] = Path(path)
        return calls

    return register


def stream_info(path):
    from app.xvai.render.probe import probe_streams

    return probe_streams(path, timeout=60)
