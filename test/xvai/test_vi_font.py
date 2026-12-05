"""T0.6: phụ đề tiếng Việt không lỗi dấu. Font mặc định của repo gốc (STHeitiMedium) thiếu
33/67 ký tự tiếng Việt, hiện thành ô vuông (thấy ở khung hình smoke ngày 05/12/2026)."""

from app.models.schema import VideoParams
from app.xvai import vi_font


def test_kiem_font_thieu_dau():
    assert vi_font.supports_vietnamese("STHeitiMedium.ttc") is False
    assert vi_font.supports_vietnamese("BeVietnamPro-Bold.ttf") is True


def _params(voice, font):
    return VideoParams(video_subject="x", voice_name=voice, font_name=font)


def test_giong_viet_font_thieu_dau_doi_sang_font_viet(monkeypatch):
    monkeypatch.setitem(vi_font.config.app, "xvai_vi_font_name", "BeVietnamPro-Bold.ttf")
    params = _params("vi-VN-HoaiMyNeural-Female", "STHeitiMedium.ttc")
    vi_font.apply(params)
    assert params.font_name == "BeVietnamPro-Bold.ttf"


def test_font_du_dau_giu_nguyen(monkeypatch):
    monkeypatch.setitem(vi_font.config.app, "xvai_vi_font_name", "BeVietnamPro-Bold.ttf")
    params = _params("vi-VN-HoaiMyNeural-Female", "Charm-Bold.ttf")
    vi_font.apply(params)
    assert params.font_name == "Charm-Bold.ttf"


def test_giong_khac_giu_nguyen(monkeypatch):
    monkeypatch.setitem(vi_font.config.app, "xvai_vi_font_name", "BeVietnamPro-Bold.ttf")
    params = _params("zh-CN-XiaoxiaoNeural-Female", "STHeitiMedium.ttc")
    vi_font.apply(params)
    assert params.font_name == "STHeitiMedium.ttc"


def test_tat_bang_cau_hinh(monkeypatch):
    monkeypatch.setitem(vi_font.config.app, "xvai_vi_font_name", "")
    params = _params("vi-VN-HoaiMyNeural-Female", "STHeitiMedium.ttc")
    vi_font.apply(params)
    assert params.font_name == "STHeitiMedium.ttc"
