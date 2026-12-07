"""Kiểm video ra của smoke test T0.2 (đọc kết quả `ffprobe -show_streams -show_format`)."""

EXPECTED_WIDTH = 1080
EXPECTED_HEIGHT = 1920
MAX_DURATION_DIFF = 0.5


def check_output(probe: dict, audio_duration: float, has_subtitle: bool) -> list[str]:
    """Trả về danh sách lỗi; rỗng nghĩa là đạt."""
    errors: list[str] = []
    streams = probe.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video is None:
        errors.append("không có luồng hình")
    elif (video.get("width"), video.get("height")) != (EXPECTED_WIDTH, EXPECTED_HEIGHT):
        errors.append(
            f"độ phân giải {video.get('width')}×{video.get('height')}, "
            f"cần {EXPECTED_WIDTH}×{EXPECTED_HEIGHT}"
        )
    if not any(s.get("codec_type") == "audio" for s in streams):
        errors.append("không có luồng âm thanh")
    if not has_subtitle:
        errors.append("không có file phụ đề")
    duration = float(probe.get("format", {}).get("duration") or 0)
    if abs(duration - audio_duration) > MAX_DURATION_DIFF:
        errors.append(
            f"thời lượng video {duration:.2f}s lệch giọng đọc {audio_duration:.2f}s "
            f"quá {MAX_DURATION_DIFF}s"
        )
    return errors


def check_recipe_job(job: dict, probes: dict[str, dict]) -> dict[str, list[str]]:
    """Kiểm job công thức đã chạy xong (T1.12): mọi trạm không lỗi, đủ số phiên bản,
    hook khác nhau, và từng video đạt `check_output` (thời lượng = giọng + đuôi).

    `probes`: tên file video → kết quả ffprobe. Trả về lỗi theo từng video và "job"."""
    from app.xvai.stations.plan_sales import TAIL

    data = job.get("data", {})
    errors: list[str] = [f"trạm {name} lỗi: {st.get('error')}"
                         for name, st in job.get("stations", {}).items() if st.get("status") == "failed"]
    videos = (data.get("render") or {}).get("videos", [])
    wanted = int(job.get("inputs", {}).get("variants") or len(videos))
    if len(videos) != wanted:
        errors.append(f"chỉ dựng được {len(videos)}/{wanted} phiên bản")
    hooks = (data.get("script") or {}).get("hooks", [])[:wanted]
    if len(set(hooks)) != len(hooks):
        errors.append("có hai phiên bản trùng câu hook")
    voice = {v["variant"]: v["duration"] for v in (data.get("tts") or {}).get("variants", [])}
    files = set((data.get("export") or {}).get("files", []))
    result: dict[str, list[str]] = {}
    for v in videos:
        name = v["path"].rsplit("/", 1)[-1]
        probe = probes.get(name)
        if probe is None:
            result[name] = ["không tải được video"]
            continue
        result[name] = check_output(probe, voice.get(v["variant"], 0.0) + TAIL, f"subtitles_v{v['variant']}.ass" in files)
    result["job"] = errors
    return result
