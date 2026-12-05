from app.xvai.smoke_checks import check_output


def _probe(width=1080, height=1920, duration="12.3", audio=True):
    streams = [{"codec_type": "video", "width": width, "height": height}]
    if audio:
        streams.append({"codec_type": "audio", "codec_name": "aac"})
    return {"streams": streams, "format": {"duration": duration}}


def test_dat_khi_dung_moi_dieu_kien():
    assert check_output(_probe(), audio_duration=12.0, has_subtitle=True) == []


def test_sai_do_phan_giai():
    errors = check_output(_probe(width=720, height=1280), 12.0, True)
    assert any("1080×1920" in e for e in errors)


def test_thieu_am_thanh():
    errors = check_output(_probe(audio=False), 12.0, True)
    assert any("âm thanh" in e for e in errors)


def test_thieu_phu_de():
    errors = check_output(_probe(), 12.0, has_subtitle=False)
    assert any("phụ đề" in e for e in errors)


def test_thoi_luong_lech_qua_nua_giay():
    errors = check_output(_probe(duration="13.0"), audio_duration=12.0, has_subtitle=True)
    assert any("thời lượng" in e for e in errors)


def test_thoi_luong_lech_trong_nguong():
    assert check_output(_probe(duration="12.45"), 12.0, True) == []
