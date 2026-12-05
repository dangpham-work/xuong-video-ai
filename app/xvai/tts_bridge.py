"""Nối chuẩn hóa tiếng Việt vào pipeline của repo gốc.

- Chữ gửi cho giọng đọc: đã chuẩn hóa (số, tiền, ký hiệu thành chữ).
- Phụ đề: tạo từ mốc thời gian của bản đã chuẩn hóa, rồi thay chữ từng dòng về chữ gốc
  (mốc theo câu, không theo từ). Không ghép được thì giữ phụ đề dạng chữ đọc.
Công tắc: app.xvai_normalize_vi_tts trong config.toml (mặc định bật).
"""

import os
import re

from loguru import logger

from app.config import config
from app.utils import utils
from app.xvai.vi_text import normalize_for_tts

VI_PROVIDER_PREFIXES = ("vieneu:", "fptai:")
TTS_TEXT_FILE = "tts_text.txt"


def is_vietnamese_voice(voice_name: str) -> bool:
    name = (voice_name or "").strip().lower()
    return name.startswith("vi-") or name.startswith(VI_PROVIDER_PREFIXES)


def should_normalize(voice_name: str) -> bool:
    if not config.app.get("xvai_normalize_vi_tts", True):
        return False
    return is_vietnamese_voice(voice_name)


def tts_text_for(video_script: str, voice_name: str) -> str:
    if not should_normalize(voice_name):
        return video_script
    return normalize_for_tts(video_script)


def prepare_tts_text(task_id: str, video_script: str, voice_name: str) -> str:
    """Trả về chữ gửi TTS và lưu vào thư mục job. Log chỉ ghi số dòng đổi, không ghi nội dung."""
    tts_text = tts_text_for(video_script, voice_name)
    if tts_text != video_script:
        with open(os.path.join(utils.task_dir(task_id), TTS_TEXT_FILE), "w", encoding="utf-8") as fh:
            fh.write(tts_text)
        changed = sum(
            a != b for a, b in zip(video_script.splitlines(), tts_text.splitlines())
        )
        logger.info(
            f"xvai: đã chuẩn hóa chữ gửi TTS ({changed} dòng đổi), xem {TTS_TEXT_FILE} trong thư mục job"
        )
    return tts_text


def has_cues(subtitle_file: str) -> bool:
    """File phụ đề có ít nhất một mốc thời gian (file rỗng do staged_subtitle_file tạo sẵn thì không)."""
    from app.utils.subtitle_writer import has_subtitle_cue

    if not os.path.exists(subtitle_file):
        return False
    with open(subtitle_file, encoding="utf-8") as fh:
        return has_subtitle_cue(fh.read())


def retry_with_original(task_id: str, tts_func, tts_kwargs: dict, video_script: str):
    """Edge hỏng với chữ đã chuẩn hóa: đọc lại bằng chữ gốc để job vẫn ra video.

    Chỉ dành cho Edge (miễn phí, từng từ chối chữ đã chuẩn hóa). Giọng khác lỗi (thiếu khóa,
    server tắt) thì không gọi lại, để không tốn thêm một lần gọi dịch vụ trả phí; chuỗi dự phòng
    lo phần còn lại. Chỉ xóa tts_text.txt khi đọc lại thành công."""
    if not str(tts_kwargs.get("voice_name", "")).strip().lower().startswith("vi-"):
        return None
    logger.warning("xvai: Edge từ chối chữ đã chuẩn hóa, đọc lại bằng chữ gốc")
    sub_maker = tts_func(**dict(tts_kwargs, text=video_script))
    if sub_maker is not None:
        try:
            os.remove(os.path.join(utils.task_dir(task_id), TTS_TEXT_FILE))
        except FileNotFoundError:
            pass
    return sub_maker


def fallback_voices(voice_name: str) -> list[str]:
    """Chuỗi giọng dự phòng (app.xvai_tts_fallback), bỏ giọng đang dùng.

    Chỉ áp dụng cho giọng tiếng Việt: giọng ngôn ngữ khác lỗi thì báo lỗi như repo gốc."""
    if not is_vietnamese_voice(voice_name):
        return []
    chain = config.app.get("xvai_tts_fallback", ["vi-VN-HoaiMyNeural-Female", "none"]) or []
    current = (voice_name or "").strip()
    return [v for v in chain if str(v).strip() and str(v).strip() != current]


def synthesize_with_fallback(task_id: str, tts_func, tts_kwargs: dict, voice_name: str, parse):
    """Giọng đã chọn lỗi thì thử lần lượt các giọng dự phòng; ghi lý do vào log job."""
    previous = voice_name
    for fallback in fallback_voices(voice_name):
        logger.warning(
            f"xvai: đã chuyển sang {parse(fallback)!r} vì giọng {previous!r} không tạo được âm thanh "
            f"(task {task_id})"
        )
        sub_maker = tts_func(**dict(tts_kwargs, voice_name=parse(fallback)))
        if sub_maker is not None:
            return sub_maker
        previous = fallback
    return None


def _script_lines(text: str) -> tuple[str, list[str]]:
    # Cùng cách cắt dòng với voice.create_subtitle để số dòng khớp nhau.
    from app.services import voice

    formatted = voice._format_text(text)
    lines = [
        line
        for line in utils.split_string_by_punctuations(formatted)
        if re.sub(r"[_\W]+", "", line)
    ]
    return formatted, lines


def _key(text: str) -> str:
    return re.sub(r"[_\W]+", "", text).lower()


def map_to_original(item_texts: list[str], original: str, tts_script: str) -> list[str] | None:
    """Ghép từng dòng phụ đề (chữ đọc) về chữ gốc. Trả None nếu không khớp."""
    orig_text, orig_lines = _script_lines(original)
    _, tts_lines = _script_lines(tts_script)
    if len(orig_lines) != len(tts_lines):
        return None
    # Cùng số dòng chưa đủ: từng dòng gốc chuẩn hóa ra phải đúng dòng đọc tương ứng,
    # nếu không thì các dòng đã bị dịch và sẽ gán nhầm câu.
    if any(_key(normalize_for_tts(o)) != _key(t) for o, t in zip(orig_lines, tts_lines)):
        return None

    # Vị trí từng dòng gốc trong kịch bản, để dòng gộp giữ nguyên dấu câu như repo gốc.
    spans, cursor = [], 0
    for line in orig_lines:
        start = orig_text.find(line, cursor)
        if start < 0:
            return None
        spans.append((start, start + len(line)))
        cursor = start + len(line)

    result, i = [], 0
    for item in item_texts:
        target, acc, start = _key(item), "", i
        while i < len(tts_lines) and len(acc) < len(target):
            acc += _key(tts_lines[i])
            i += 1
        if not target or acc != target:
            return None
        result.append(orig_text[spans[start][0]:spans[i - 1][1]])
    return result if i == len(tts_lines) else None


def _parse_srt(content: str) -> list[list[str]]:
    blocks = [b for b in re.split(r"\n\s*\n", content.strip()) if b.strip()]
    return [b.splitlines() for b in blocks]


def restore_original_text(subtitle_file: str, original: str, tts_script: str) -> bool:
    """Thay chữ đọc trong file SRT bằng chữ gốc, giữ mốc thời gian. Lỗi thì không sửa file."""
    if tts_script == original:
        return True
    with open(subtitle_file, encoding="utf-8") as fh:
        blocks = _parse_srt(fh.read())
    if any(len(b) < 3 for b in blocks):
        logger.warning("xvai: file phụ đề sai định dạng, giữ phụ đề dạng chữ đọc")
        return False
    texts = map_to_original([" ".join(b[2:]) for b in blocks], original, tts_script)
    if texts is None:
        logger.warning("xvai: không ghép được phụ đề về chữ gốc, giữ phụ đề dạng chữ đọc")
        return False
    out = "\n\n".join("\n".join(b[:2] + [t]) for b, t in zip(blocks, texts)) + "\n"
    tmp = subtitle_file + ".xvai.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(out)
    os.replace(tmp, subtitle_file)
    logger.info(f"xvai: đã đổi {len(texts)} dòng phụ đề về chữ gốc")
    return True
