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
