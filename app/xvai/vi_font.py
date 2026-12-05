"""Chọn font đủ dấu tiếng Việt cho phụ đề (T0.6).

Font mặc định của repo gốc (STHeitiMedium.ttc) thiếu nhiều ký tự tiếng Việt (ả, ạ, ệ, ợ…),
hiện thành ô vuông. Với giọng tiếng Việt, nếu font đang chọn thiếu dấu thì đổi sang
app.xvai_vi_font_name (mặc định BeVietnamPro-Bold.ttf, giấy phép SIL OFL 1.1). Để trống thì tắt.
"""

import os
from functools import lru_cache

from loguru import logger
from PIL import ImageFont

from app.config import config
from app.utils import utils
from app.xvai import tts_bridge

DEFAULT_VI_FONT = "BeVietnamPro-Bold.ttf"
# Các chữ có dấu tiếng Việt, chữ thường và hoa, đủ 5 dấu thanh trên các nguyên âm.
VI_CHARS = (
    "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
    "ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴĐ"
)


@lru_cache(maxsize=32)
def supports_vietnamese(font_name: str) -> bool:
    path = os.path.join(utils.font_dir(), font_name)
    try:
        font = ImageFont.truetype(path, 40)
    except OSError:
        return False
    missing_glyph = bytes(font.getmask("\U0010fffd"))
    return all(bytes(font.getmask(ch)) != missing_glyph for ch in VI_CHARS)


def apply(params) -> None:
    vi_font = config.app.get("xvai_vi_font_name", DEFAULT_VI_FONT)
    if not vi_font or not tts_bridge.is_vietnamese_voice(getattr(params, "voice_name", "")):
        return
    current = getattr(params, "font_name", "") or ""
    if current == vi_font or supports_vietnamese(current):
        return
    logger.info(f"xvai: font {current!r} thiếu dấu tiếng Việt, đổi sang {vi_font!r}")
    params.font_name = vi_font
