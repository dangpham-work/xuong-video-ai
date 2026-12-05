"""Đổi số, tiền, phần trăm, ngày và từ viết tắt thành chữ trước khi gửi cho giọng đọc.

Chỉ thay từng cụm (số, ký hiệu, từ viết tắt), không thêm hay bớt dấu câu, để số dòng
khi cắt kịch bản theo dấu câu không đổi. Phụ đề dựa vào điều này để ghép lại chữ gốc.
"""

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import yaml

from app.xvai.vi_text.numbers import read_decimal, read_integer

LEXICON_FILE = Path(__file__).resolve().parents[3] / "config" / "xvai" / "doc_chu.yaml"

MONTHS = {4: "tư"}

# Số: 1.500.000 (nhóm nghìn bằng dấu chấm), 1,5 / 1.5 (thập phân), 199 (số nguyên).
_NUMBER = r"\d{1,3}(?:\.\d{3})+(?![\d.]\d)|\d+(?:[,.]\d+)?"
_DATE = re.compile(r"(?<![\w/])(\d{1,2})/(\d{1,2})/(\d{4})(?![\w/])")
_MILLION = re.compile(r"(?<![\w.,])(\d+)\s?tr(\d{0,3})(?!\w)", re.IGNORECASE)


def to_nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


@lru_cache(maxsize=1)
def _lexicon() -> dict:
    data = yaml.safe_load(LEXICON_FILE.read_text(encoding="utf-8")) or {}
    return {
        key: {to_nfc(str(k)).lower(): to_nfc(str(v)) for k, v in (data.get(key) or {}).items()}
        for key in ("cum_co_dinh", "tien", "don_vi", "viet_tat")
    }


def _alternation(words) -> str:
    return "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))


@lru_cache(maxsize=1)
def _number_pattern() -> re.Pattern:
    lex = _lexicon()
    suffixes = _alternation(list(lex["tien"]) + list(lex["don_vi"]))
    return re.compile(
        rf"(?<![\w.,])(?P<num>{_NUMBER})(?:\s?(?P<suffix>{suffixes}))?(?!\w)",
        re.IGNORECASE,
    )


def _parse_number(text: str) -> tuple[int | None, str]:
    """Trả về (số nguyên, "") hoặc (None, chuỗi thập phân kiểu "1,5")."""
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", text):
        return int(text.replace(".", "")), ""
    if re.fullmatch(r"\d+", text):
        return int(text), ""
    return None, text.replace(".", ",")


def _read_number_with_suffix(match: re.Match) -> str:
    lex = _lexicon()
    value, decimal = _parse_number(match.group("num"))
    suffix = (match.group("suffix") or "").lower()
    if suffix == "k":
        # 199k = 199.000; 1,5k = 1.500
        if value is None:
            whole, _, frac = decimal.partition(",")
            value = int(whole) * 1000 + int(frac.ljust(3, "0")[:3])
        else:
            value *= 1000
        # read_integer(199000) đã có chữ "nghìn", không ghép thêm.
        return read_integer(value)
    words = read_integer(value) if value is not None else read_decimal(decimal)
    if suffix:
        reading = lex["tien"].get(suffix) or lex["don_vi"].get(suffix)
        words = f"{words} {reading}"
    return words


def _read_million(match: re.Match) -> str:
    millions = int(match.group(1))
    rest = match.group(2)
    value = millions * 1_000_000 + (int(rest.ljust(3, "0")) * 1000 if rest else 0)
    return read_integer(value)


def _read_date(match: re.Match) -> str:
    day, month, year = (int(g) for g in match.groups())
    if not (1 <= day <= 31 and 1 <= month <= 12):
        return match.group(0)
    day_words = f"mùng {read_integer(day)}" if day <= 10 else read_integer(day)
    month_words = MONTHS.get(month, read_integer(month))
    return f"{day_words} tháng {month_words} năm {read_integer(year)}"


def _replace_words(text: str, table: dict[str, str]) -> str:
    if not table:
        return text
    pattern = re.compile(rf"(?<![\w/]){'(?:' + _alternation(table) + ')'}(?![\w/])", re.IGNORECASE)
    return pattern.sub(lambda m: table[m.group(0).lower()], text)


def normalize_for_tts(text: str) -> str:
    lex = _lexicon()
    text = to_nfc(text)
    text = _replace_words(text, lex["cum_co_dinh"])
    text = _DATE.sub(_read_date, text)
    text = _MILLION.sub(_read_million, text)
    text = _number_pattern().sub(_read_number_with_suffix, text)
    text = _replace_words(text, lex["viet_tat"])
    return re.sub(r"[ \t]{2,}", " ", text)
