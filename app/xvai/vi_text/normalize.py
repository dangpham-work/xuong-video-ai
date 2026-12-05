"""Đổi số, tiền, phần trăm, ngày, giờ, số điện thoại và từ viết tắt thành chữ trước khi đọc.

Nguyên tắc:
- Chỉ thay từng cụm, không thêm hay bớt dấu câu, để số dòng khi cắt kịch bản theo dấu câu
  không đổi (phụ đề dựa vào điều này để ghép lại chữ gốc).
- Một cụm số chỉ được đọc khi đọc trọn được; không chắc thì giữ nguyên cho giọng đọc tự đọc
  (ví dụ "2.5x", "1/4", "5.Mua").
- Không đụng vào thẻ ngắt nghỉ của repo gốc ("[pause: 2]"), URL, email và số điện thoại.
"""

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import yaml

from app.utils import utils
from app.xvai.vi_text.numbers import read_decimal, read_integer

LEXICON_FILE = Path(__file__).resolve().parents[3] / "config" / "xvai" / "doc_chu.yaml"

MONTHS = {4: "tư"}

# Không đứng sát chữ, dấu chấm, phẩy, gạch chéo ở trước; không bị nối tiếp bởi chữ, "/",
# hay dấu chấm/phẩy/hai chấm rồi chữ/số ở sau. Nhờ vậy không bao giờ đọc nửa cụm.
_BEFORE = r"(?<![\w.,/:])"
_AFTER = r"(?![\w/]|[.,:]\w)"

# Số điện thoại, hotline: giữ nguyên chữ số. Viết thành chữ từng số làm Edge TTS hỏng
# 3/3 lần (thử ngày 05/12/2026), còn chữ số gốc thì Edge đọc được.
_PHONE = rf"{_BEFORE}(?:0\d(?:[ .-]?\d){{8,9}}|1[89]00(?:[ .-]?\d){{4,6}}){_AFTER}"
_PROTECTED = re.compile(
    rf"(?:{utils.PAUSE_TAG_PATTERN.pattern})|https?://\S+|www\.\S+|[\w.+-]+@[\w-]+\.[\w.]+"
    rf"|{_PHONE}",
    re.IGNORECASE,
)
_DATE = re.compile(rf"{_BEFORE}(\d{{1,2}})/(\d{{1,2}})/(\d{{4}}){_AFTER}")
_TIME = re.compile(rf"{_BEFORE}([01]?\d|2[0-3]):([0-5]\d){_AFTER}")
_MILLION = re.compile(rf"{_BEFORE}(\d+)(?:[,.](\d+))?\s?tr(\d{{0,3}}){_AFTER}", re.IGNORECASE)
_RANGE = re.compile(rf"{_BEFORE}(\d{{1,4}})\s?-\s?(\d{{1,4}}){_AFTER}")
# 1,299,000 (nghìn kiểu Anh, từ 2 nhóm) | 1.500.000 (nghìn kiểu Việt) | 1,5 / 1.5 | 199
_NUMBER = (
    r"\d{1,3}(?:,\d{3}){2,}"
    r"|\d{1,3}(?:\.\d{3})+"
    r"|\d+(?:[,.]\d+)?"
)


def to_nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


@lru_cache(maxsize=1)
def _lexicon() -> dict:
    data = yaml.safe_load(LEXICON_FILE.read_text(encoding="utf-8")) or {}
    lex = {
        key: {to_nfc(str(k)): to_nfc(str(v)) for k, v in (data.get(key) or {}).items()}
        for key in ("cum_co_dinh", "tien", "don_vi", "viet_tat")
    }
    lex["nhan_nghin"] = [to_nfc(str(k)) for k in data.get("nhan_nghin") or []]
    return lex


def _alternation(words) -> str:
    return "|".join(re.escape(w) for w in sorted(set(words), key=len, reverse=True))


def _suffix_variants() -> dict[str, str]:
    """Hậu tố viết thường trong YAML; chữ hoa chỉ nhận với hậu tố nhiều chữ cái ("VNĐ", "KG")
    và với hậu tố nhân nghìn ("99K"), để "4G", "2.5M" không bị đọc thành gam, mét."""
    lex = _lexicon()
    readings: dict[str, str] = {}
    for table in ("tien", "don_vi"):
        for key, reading in lex[table].items():
            readings[key] = reading
            if len(key) > 1:
                readings[key.upper()] = reading
                readings[key.capitalize()] = reading
    for key in lex["nhan_nghin"]:
        readings[key] = readings[key.upper()] = ""
    return readings


@lru_cache(maxsize=1)
def _number_pattern() -> re.Pattern:
    suffixes = _alternation(_suffix_variants())
    return re.compile(rf"{_BEFORE}(?P<num>{_NUMBER})(?:\s?(?P<suffix>{suffixes}))?{_AFTER}")


def _parse_number(text: str) -> tuple[int | None, str]:
    """Trả về (số nguyên, "") hoặc (None, chuỗi thập phân kiểu "1,5")."""
    if re.fullmatch(r"\d{1,3}(?:,\d{3}){2,}", text):
        return int(text.replace(",", "")), ""
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", text):
        return int(text.replace(".", "")), ""
    if re.fullmatch(r"\d+", text):
        return int(text), ""
    return None, text.replace(".", ",")


def _read_number_with_suffix(match: re.Match) -> str:
    value, decimal = _parse_number(match.group("num"))
    suffix = match.group("suffix") or ""
    if suffix.lower() in _lexicon()["nhan_nghin"]:
        if value is None:
            whole, _, frac = decimal.partition(",")
            value = int(whole) * 1000 + int(frac.ljust(3, "0")[:3])
        else:
            value *= 1000
        return read_integer(value)  # đã có chữ "nghìn"
    words = read_integer(value) if value is not None else read_decimal(decimal)
    if suffix:
        words = f"{words} {_suffix_variants()[suffix]}"
    return words


def _read_million(match: re.Match) -> str:
    whole, frac, rest = match.group(1), match.group(2), match.group(3)
    if frac and rest:
        return match.group(0)  # "1,5tr2": không rõ nghĩa, giữ nguyên
    tail = frac or rest
    value = int(whole) * 1_000_000 + (int(tail.ljust(3, "0")[:3]) * 1000 if tail else 0)
    return read_integer(value)


def _read_date(match: re.Match) -> str:
    day, month, year = (int(g) for g in match.groups())
    if not (1 <= day <= 31 and 1 <= month <= 12):
        return match.group(0)
    day_words = f"mùng {read_integer(day)}" if day <= 10 else read_integer(day)
    month_words = MONTHS.get(month, read_integer(month))
    return f"{day_words} tháng {month_words} năm {read_integer(year)}"


def _read_time(match: re.Match) -> str:
    hour, minute = int(match.group(1)), int(match.group(2))
    words = f"{read_integer(hour)} giờ"
    return f"{words} {read_integer(minute)}" if minute else words


def _read_range(match: re.Match) -> str:
    return f"{read_integer(int(match.group(1)))} đến {read_integer(int(match.group(2)))}"


def _replace_words(text: str, table: dict[str, str], ignore_case: bool) -> str:
    if not table:
        return text
    flags = re.IGNORECASE if ignore_case else 0
    lookup = {k.lower(): v for k, v in table.items()} if ignore_case else table
    pattern = re.compile(rf"(?<![\w/])(?:{_alternation(table)})(?![\w/])", flags)
    return pattern.sub(lambda m: lookup[m.group(0).lower() if ignore_case else m.group(0)], text)


def _normalize_chunk(text: str) -> str:
    lex = _lexicon()
    text = _replace_words(text, lex["cum_co_dinh"], ignore_case=False)
    text = _DATE.sub(_read_date, text)
    text = _TIME.sub(_read_time, text)
    text = _MILLION.sub(_read_million, text)
    text = _RANGE.sub(_read_range, text)
    text = _number_pattern().sub(_read_number_with_suffix, text)
    return _replace_words(text, lex["viet_tat"], ignore_case=True)


def normalize_for_tts(text: str) -> str:
    text = to_nfc(text)
    parts, last = [], 0
    for match in _PROTECTED.finditer(text):
        parts.append(_normalize_chunk(text[last : match.start()]))
        parts.append(match.group(0))
        last = match.end()
    parts.append(_normalize_chunk(text[last:]))
    return re.sub(r"[ \t]{2,}", " ", "".join(parts))
