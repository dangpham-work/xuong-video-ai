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


def _job(n=3, failed=None, hooks=None, ass=True):
    stations = {s: {"status": "done"} for s in ("ingest", "tts", "plan_sales", "render", "export")}
    if failed:
        stations[failed] = {"status": "failed", "error": "hỏng"}
    files = [f"v{k}.mp4" for k in range(1, n + 1)] + ([f"subtitles_v{k}.ass" for k in range(1, n + 1)] if ass else [])
    return {"inputs": {"variants": n}, "stations": stations,
            "data": {"script": {"hooks": hooks or [f"Hook {k}" for k in range(1, n + 1)]},
                     "tts": {"variants": [{"variant": k, "duration": 11.8} for k in range(1, n + 1)]},
                     "render": {"videos": [{"variant": k, "path": f"output/v{k}.mp4", "seconds": 30.0}
                                           for k in range(1, n + 1)]},
                     "export": {"files": files}}}


def test_cong_thuc_dat_khi_du_ban_va_dung_thong_so():
    from app.xvai.smoke_checks import check_recipe_job
    probes = {f"v{k}.mp4": _probe(duration="12.3") for k in (1, 2, 3)}
    assert check_recipe_job(_job(), probes) == {"v1.mp4": [], "v2.mp4": [], "v3.mp4": [], "job": []}


def test_cong_thuc_bao_loi_tram_thieu_ban_trung_hook_thieu_phu_de():
    from app.xvai.smoke_checks import check_recipe_job
    job = _job(failed="tts", hooks=["Giống", "Giống", "Khác"], ass=False)
    job["data"]["render"]["videos"].pop()
    probes = {"v1.mp4": _probe(duration="12.3"), "v2.mp4": _probe(duration="20")}
    res = check_recipe_job(job, probes)
    assert any("tts" in e for e in res["job"])
    assert any("2/3" in e for e in res["job"])
    assert any("hook" in e for e in res["job"])
    assert "không có file phụ đề" in res["v1.mp4"]
    assert any("lệch" in e for e in res["v2.mp4"])
