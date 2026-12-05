"""T0.5: nối chuẩn hóa tiếng Việt vào pipeline: chữ gửi TTS đã chuẩn hóa, phụ đề giữ chữ gốc."""

import pytest

from app.xvai import tts_bridge
from app.xvai.vi_text import normalize_for_tts

SCRIPT = "Giá chỉ 199k, giảm thêm 50%. Hotline 24/7!"


@pytest.mark.parametrize(
    "voice, expected",
    [
        ("vi-VN-HoaiMyNeural-Female", True),
        ("vi-VN-NamMinhNeural-Male", True),
        ("vieneu:Ngọc Linh", True),
        ("fptai:banmai", True),
        ("zh-CN-XiaoxiaoNeural-Female", False),
        ("en-US-JennyNeural-Female", False),
        ("", False),
    ],
)
def test_should_normalize(voice, expected, monkeypatch):
    monkeypatch.setitem(tts_bridge.config.app, "xvai_normalize_vi_tts", True)
    assert tts_bridge.should_normalize(voice) is expected


def test_cong_tac_tat(monkeypatch):
    monkeypatch.setitem(tts_bridge.config.app, "xvai_normalize_vi_tts", False)
    assert tts_bridge.tts_text_for(SCRIPT, "vi-VN-HoaiMyNeural-Female") == SCRIPT


def test_tts_text_for_giong_viet(monkeypatch):
    monkeypatch.setitem(tts_bridge.config.app, "xvai_normalize_vi_tts", True)
    out = tts_bridge.tts_text_for(SCRIPT, "vi-VN-HoaiMyNeural-Female")
    assert "199k" not in out and "một trăm chín mươi chín nghìn" in out


def test_map_moi_dong_ve_chu_goc():
    tts = normalize_for_tts(SCRIPT)
    items = ["Giá chỉ một trăm chín mươi chín nghìn", "giảm thêm năm mươi phần trăm", "Hotline hai tư trên bảy"]
    assert tts_bridge.map_to_original(items, SCRIPT, tts) == [
        "Giá chỉ 199k", "giảm thêm 50%", "Hotline 24/7",
    ]


def test_map_dong_bi_gop():
    tts = normalize_for_tts(SCRIPT)
    items = ["Giá chỉ một trăm chín mươi chín nghìn giảm thêm năm mươi phần trăm", "Hotline hai tư trên bảy"]
    assert tts_bridge.map_to_original(items, SCRIPT, tts) == [
        "Giá chỉ 199k, giảm thêm 50%", "Hotline 24/7",
    ]


def test_map_khong_khop_tra_none():
    tts = normalize_for_tts(SCRIPT)
    assert tts_bridge.map_to_original(["chữ lạ hoàn toàn"], SCRIPT, tts) is None


SRT = """1
00:00:00,100 --> 00:00:01,900
Giá chỉ một trăm chín mươi chín nghìn

2
00:00:02,000 --> 00:00:03,500
giảm thêm năm mươi phần trăm

3
00:00:03,600 --> 00:00:05,000
Hotline hai tư trên bảy
"""


def test_restore_original_text_ghi_lai_srt(tmp_path):
    srt = tmp_path / "subtitle.srt"
    srt.write_text(SRT, encoding="utf-8")
    assert tts_bridge.restore_original_text(str(srt), SCRIPT, normalize_for_tts(SCRIPT)) is True
    out = srt.read_text(encoding="utf-8")
    assert "Giá chỉ 199k" in out and "giảm thêm 50%" in out and "Hotline 24/7" in out
    assert "00:00:02,000 --> 00:00:03,500" in out
    assert "một trăm" not in out


def test_restore_khong_khop_giu_nguyen_file(tmp_path):
    srt = tmp_path / "subtitle.srt"
    srt.write_text(SRT, encoding="utf-8")
    assert tts_bridge.restore_original_text(str(srt), "Câu khác hẳn. Hai câu.", "x") is False
    assert srt.read_text(encoding="utf-8") == SRT


def test_prepare_ghi_file_va_khong_log_noi_dung(tmp_path, monkeypatch):
    monkeypatch.setitem(tts_bridge.config.app, "xvai_normalize_vi_tts", True)
    monkeypatch.setattr(tts_bridge.utils, "task_dir", lambda task_id: str(tmp_path))
    logged = []
    monkeypatch.setattr(tts_bridge.logger, "info", lambda msg: logged.append(msg))
    out = tts_bridge.prepare_tts_text("t1", SCRIPT, "vi-VN-HoaiMyNeural-Female")
    assert (tmp_path / "tts_text.txt").read_text(encoding="utf-8") == out
    assert logged and all("199" not in m and "trăm" not in m for m in logged)


def test_map_tu_choi_khi_dong_bi_dich():
    # Số dòng bằng nhau nhưng nội dung lệch: phải trả None, không gán nhầm câu.
    original = "Câu một. Câu hai có 5 chữ. Câu ba."
    tts = "Câu một. Câu hai có năm chữ. Câu ba khác hẳn."
    items = ["Câu một", "Câu hai có năm chữ", "Câu ba khác hẳn"]
    assert tts_bridge.map_to_original(items, original, tts) is None
