"""T0.5: generate_audio gửi chữ đã chuẩn hóa cho TTS; generate_subtitle giữ chữ gốc."""

from app.models.schema import VideoParams
from app.services import task as tm
from app.xvai.vi_text import normalize_for_tts

SCRIPT = "Giá chỉ 199k, giảm thêm 50%. Hotline 24/7!"
VOICE = "vi-VN-HoaiMyNeural-Female"


def _params(**kw):
    return VideoParams(video_subject="Áo thun", voice_name=VOICE, **kw)


def _setup(monkeypatch, tmp_path):
    monkeypatch.setitem(tm.config.app, "xvai_normalize_vi_tts", True)
    monkeypatch.setitem(tm.config.app, "subtitle_provider", "edge")
    monkeypatch.setattr(tm.utils, "task_dir", lambda task_id="": str(tmp_path))


def test_generate_audio_gui_chu_da_chuan_hoa(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    sent = {}

    def fake_tts(**kwargs):
        sent.update(kwargs)
        return object()

    monkeypatch.setattr(tm.voice, "tts", fake_tts)
    monkeypatch.setattr(tm.voice, "get_audio_duration", lambda target: 3.0)
    audio_file, duration, _ = tm.generate_audio("t1", _params(), SCRIPT)
    assert sent["text"] == normalize_for_tts(SCRIPT)
    assert duration == 3
    assert (tmp_path / "tts_text.txt").exists()


def _fake_create_subtitle(calls):
    def fake(text, sub_maker, subtitle_file, word_level=False):
        calls.append(text)
        if sub_maker == "cues-of-original" and text != SCRIPT:
            return  # mốc từ không khớp chữ đã chuẩn hóa: repo gốc không ghi file
        lines = [line for line in tm.utils.split_string_by_punctuations(text)]
        with open(subtitle_file, "w", encoding="utf-8") as fh:
            for i, line in enumerate(lines, 1):
                fh.write(f"{i}\n00:00:0{i},000 --> 00:00:0{i},900\n{line}\n\n")
    return fake


def test_generate_subtitle_giu_chu_goc(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    calls = []
    monkeypatch.setattr(tm.voice, "create_subtitle", _fake_create_subtitle(calls))
    path = tm.generate_subtitle("t1", _params(), SCRIPT, "cues-of-tts", str(tmp_path / "a.mp3"))
    content = open(path, encoding="utf-8").read()
    assert calls == [normalize_for_tts(SCRIPT)]
    assert "Giá chỉ 199k" in content and "Hotline 24/7" in content
    assert "một trăm" not in content


def test_generate_subtitle_audio_tai_dung_tu_chu_goc(monkeypatch, tmp_path):
    # Audio nghe thử tái dùng được đọc từ chữ gốc: thử lại với chữ gốc.
    _setup(monkeypatch, tmp_path)
    calls = []
    monkeypatch.setattr(tm.voice, "create_subtitle", _fake_create_subtitle(calls))
    path = tm.generate_subtitle("t1", _params(), SCRIPT, "cues-of-original", str(tmp_path / "a.mp3"))
    assert calls == [normalize_for_tts(SCRIPT), SCRIPT]
    assert "Giá chỉ 199k" in open(path, encoding="utf-8").read()


def test_khong_tai_dung_audio_nghe_thu_khi_chu_doi(monkeypatch, tmp_path):
    # Audio nghe thử đọc từ chữ gốc ("199k"): phải tổng hợp lại để đọc đúng số.
    _setup(monkeypatch, tmp_path)
    monkeypatch.setattr(
        tm, "_resolve_reusable_voice_preview",
        lambda *a, **k: (str(tmp_path / "preview.mp3"), 3, object()),
    )
    sent = {}
    monkeypatch.setattr(tm.voice, "tts", lambda **kw: sent.update(kw) or object())
    monkeypatch.setattr(tm.voice, "get_audio_duration", lambda target: 3.0)
    tm.generate_audio("t1", _params(), SCRIPT, voice_preview={"audio_file": "x"})
    assert sent.get("text") == normalize_for_tts(SCRIPT)


def test_whisper_so_khop_chu_doc_roi_doi_ve_chu_goc(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    monkeypatch.setitem(tm.config.app, "subtitle_provider", "whisper")
    tts = normalize_for_tts(SCRIPT)
    writer = _fake_create_subtitle([])
    monkeypatch.setattr(
        tm.subtitle, "create",
        lambda audio_file, subtitle_file, word_level=False: writer(tts, "cues-of-tts", subtitle_file),
    )
    corrected = []
    monkeypatch.setattr(
        tm.subtitle, "correct", lambda subtitle_file, video_script: corrected.append(video_script)
    )
    path = tm.generate_subtitle("t1", _params(), SCRIPT, None, str(tmp_path / "a.mp3"))
    assert corrected == [tts]
    assert "Giá chỉ 199k" in open(path, encoding="utf-8").read()


def test_tts_hong_voi_chu_chuan_hoa_thi_doc_lai_chu_goc(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    sent = []

    def flaky_tts(**kwargs):
        sent.append(kwargs["text"])
        return None if kwargs["text"] != SCRIPT else object()

    monkeypatch.setattr(tm.voice, "tts", flaky_tts)
    monkeypatch.setattr(tm.voice, "get_audio_duration", lambda target: 3.0)
    audio_file, duration, sub_maker = tm.generate_audio("t1", _params(), SCRIPT)
    assert sent == [normalize_for_tts(SCRIPT), SCRIPT]
    assert sub_maker is not None and duration == 3
LONG = "Hôm nay shop xả kho áo thun cotton, mua hai sản phẩm giảm thêm 50%."


def test_generate_subtitle_ngat_dong_tieng_viet(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    monkeypatch.setattr(tm.voice, "create_subtitle", _fake_create_subtitle([]))
    path = tm.generate_subtitle("t1", _params(), LONG, "cues-of-tts", str(tmp_path / "a.mp3"))
    blocks = open(path, encoding="utf-8").read().strip().split("\n\n")
    text_lines = [line for b in blocks for line in b.splitlines()[2:]]
    assert all(len(line) <= 26 for line in text_lines), text_lines
    assert any(b.count("\n") >= 3 for b in blocks)  # có mốc được ngắt thành 2 dòng


def test_generate_subtitle_giong_khac_khong_ngat(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    monkeypatch.setattr(tm.voice, "create_subtitle", _fake_create_subtitle([]))
    params = VideoParams(video_subject="x", voice_name="en-US-JennyNeural-Female")
    text = "This is a rather long English subtitle line for testing"
    path = tm.generate_subtitle("t1", params, text, "cues-of-tts", str(tmp_path / "a.mp3"))
    assert text in open(path, encoding="utf-8").read()


def test_run_pipeline_doi_font_cho_giong_viet(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    monkeypatch.setitem(tm.config.app, "xvai_vi_font_name", "BeVietnamPro-Bold.ttf")
    seen = {}

    def stop_here(params):
        seen["font"] = params.font_name
        raise ValueError("dừng test ở bước kiểm màu phụ đề")

    monkeypatch.setattr(tm.video, "validate_subtitle_colors", stop_here)
    params = _params(font_name="STHeitiMedium.ttc", video_script=SCRIPT)
    tm._run_pipeline("t-font", params, stop_at="video")
    assert seen["font"] == "BeVietnamPro-Bold.ttf"


def _flaky_voices(monkeypatch, ok_voices):
    tried = []

    def fake_tts(**kwargs):
        tried.append(kwargs["voice_name"])
        return object() if kwargs["voice_name"] in ok_voices else None

    monkeypatch.setattr(tm.voice, "tts", fake_tts)
    monkeypatch.setattr(tm.voice, "get_audio_duration", lambda target: 3.0)
    return tried


def test_du_phong_sang_edge_khi_giong_chinh_loi(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    monkeypatch.setitem(tm.config.app, "xvai_tts_fallback", ["vi-VN-HoaiMyNeural-Female", "none"])
    warnings = []
    monkeypatch.setattr(tm.xvai_tts_bridge.logger, "warning", warnings.append)
    tried = _flaky_voices(monkeypatch, {"vi-VN-HoaiMyNeural"})
    params = VideoParams(video_subject="x", voice_name="fptai:banmai")
    audio_file, duration, sub_maker = tm.generate_audio("t1", params, "Xin chào cả nhà")
    assert sub_maker is not None
    assert tried == ["fptai:banmai", "vi-VN-HoaiMyNeural"]
    assert any("đã chuyển sang" in w and "vi-VN-HoaiMyNeural" in w for w in warnings)


def test_du_phong_sang_khong_giong_khi_edge_cung_loi(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    monkeypatch.setitem(tm.config.app, "xvai_tts_fallback", ["vi-VN-HoaiMyNeural-Female", "none"])
    tried = _flaky_voices(monkeypatch, {"none"})
    params = VideoParams(video_subject="x", voice_name="vieneu:Ngọc Linh")
    _, _, sub_maker = tm.generate_audio("t1", params, "Xin chào cả nhà")
    assert sub_maker is not None
    assert tried == ["vieneu:Ngọc Linh", "vi-VN-HoaiMyNeural", "none"]


def test_khong_cau_hinh_du_phong_thi_bao_loi(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    monkeypatch.setitem(tm.config.app, "xvai_tts_fallback", [])
    tried = _flaky_voices(monkeypatch, set())
    params = VideoParams(video_subject="x", voice_name="fptai:banmai")
    assert tm.generate_audio("t1", params, "Xin chào cả nhà") == (None, None, None)
    assert tried == ["fptai:banmai"]


def test_giong_khong_phai_tieng_viet_thi_khong_du_phong(monkeypatch, tmp_path):
    """Bộ test gốc: giọng zh-CN lỗi phải báo lỗi như cũ, không bị đổi sang giọng Việt."""
    _setup(monkeypatch, tmp_path)
    monkeypatch.setitem(tm.config.app, "xvai_tts_fallback", ["vi-VN-HoaiMyNeural-Female", "none"])
    tried = _flaky_voices(monkeypatch, {"vi-VN-HoaiMyNeural", "none"})
    params = VideoParams(video_subject="x", voice_name="zh-CN-XiaoxiaoNeural-Female")
    assert tm.generate_audio("t1", params, "你好") == (None, None, None)
    assert tried == ["zh-CN-XiaoxiaoNeural"]


def test_giong_tra_phi_loi_thi_khong_goi_lai_bang_chu_goc(monkeypatch, tmp_path):
    """Antigravity tìm ra 05/12: fptai lỗi bị gọi lại thêm 1 lần (tốn tiền) và mất tts_text.txt."""
    _setup(monkeypatch, tmp_path)
    monkeypatch.setitem(tm.config.app, "xvai_tts_fallback", ["vi-VN-HoaiMyNeural-Female", "none"])
    calls = []

    def fake_tts(**kwargs):
        calls.append((kwargs["voice_name"], kwargs["text"]))
        return object() if kwargs["voice_name"] == "vi-VN-HoaiMyNeural" else None

    monkeypatch.setattr(tm.voice, "tts", fake_tts)
    monkeypatch.setattr(tm.voice, "get_audio_duration", lambda target: 3.0)
    params = VideoParams(video_subject="x", voice_name="fptai:banmai")
    _, _, sub_maker = tm.generate_audio("t1", params, "Giá chỉ 199k")
    assert sub_maker is not None
    assert [v for v, _ in calls] == ["fptai:banmai", "vi-VN-HoaiMyNeural"]
    assert calls[1][1] == "Giá chỉ một trăm chín mươi chín nghìn"
    assert (tmp_path / "tts_text.txt").exists()


def test_edge_doc_lai_that_bai_thi_giu_tts_text(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    monkeypatch.setitem(tm.config.app, "xvai_tts_fallback", [])
    _flaky_voices(monkeypatch, set())
    params = VideoParams(video_subject="x", voice_name="vi-VN-HoaiMyNeural-Female")
    assert tm.generate_audio("t1", params, "Giá chỉ 199k") == (None, None, None)
    assert (tmp_path / "tts_text.txt").exists()
