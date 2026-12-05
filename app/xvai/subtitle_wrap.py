"""Ngắt dòng phụ đề tiếng Việt không tách từ ghép (T0.6).

Tách từ bằng từ điển từ ghép (config/xvai/tu_ghep.yaml, khớp cụm dài nhất). Ngắt dòng chọn
cách có ít dòng nhất, mỗi dòng ≤ MAX_LINE_CHARS ký tự; cùng số dòng thì chọn các dòng dài
đều nhau và ưu tiên ngắt sau dấu câu. wrap_text của repo gốc giữ các dấu xuống dòng có sẵn,
nên chèn "\\n" vào SRT là đủ để video hiện đúng.
"""

import os
import re
from functools import lru_cache
from pathlib import Path

import yaml
from loguru import logger

from app.xvai.vi_text import to_nfc

MAX_LINE_CHARS = 26
MAX_COMPOUND_SYLLABLES = 4
PUNCT_BREAK_BONUS = 200
DICT_FILE = Path(__file__).resolve().parents[2] / "config" / "xvai" / "tu_ghep.yaml"
_TRAILING_PUNCT = ",.;:!?…"


@lru_cache(maxsize=1)
def _compounds() -> frozenset[str]:
    data = yaml.safe_load(DICT_FILE.read_text(encoding="utf-8")) or {}
    return frozenset(to_nfc(str(w)).lower().strip() for w in data.get("tu_ghep", []))


def _bare(word: str) -> str:
    return word.lower().strip(_TRAILING_PUNCT + "\"'()")


def segment(text: str) -> list[str]:
    """Chia câu thành các cụm: từ ghép có trong từ điển gộp thành một cụm."""
    words = to_nfc(text).split()
    compounds = _compounds()
    tokens, i = [], 0
    while i < len(words):
        size = 1
        for n in range(min(MAX_COMPOUND_SYLLABLES, len(words) - i), 1, -1):
            group = words[i : i + n]
            # Không gộp qua dấu câu: chỉ tiếng cuối của cụm được có dấu câu đi kèm.
            if any(w[-1] in _TRAILING_PUNCT for w in group[:-1]):
                continue
            if " ".join(_bare(w) for w in group) in compounds:
                size = n
                break
        tokens.append(" ".join(words[i : i + size]))
        i += size
    return tokens


def wrap_line(text: str) -> list[str]:
    text = " ".join(to_nfc(text).split())
    if len(text) <= MAX_LINE_CHARS:
        return [text] if text else []
    tokens = segment(text)
    n = len(tokens)
    # best[i] = (số dòng, chi phí, điểm ngắt trước) cho tokens[:i]
    best: list[tuple[int, int, int] | None] = [None] * (n + 1)
    best[0] = (0, 0, -1)
    for j in range(1, n + 1):
        for i in range(j - 1, -1, -1):
            line = " ".join(tokens[i:j])
            if len(line) > MAX_LINE_CHARS and j - i > 1:
                break
            if best[i] is None:
                continue
            # Tính cả dòng cuối: với số dòng cố định, tổng bình phương khoảng trống nhỏ nhất
            # khi các dòng dài đều nhau, nên không còn dòng cuối trơ một chữ.
            cost = (MAX_LINE_CHARS - len(line)) ** 2
            if j < n and line[-1] in _TRAILING_PUNCT:
                cost -= PUNCT_BREAK_BONUS
            candidate = (best[i][0] + 1, best[i][1] + cost, i)
            if best[j] is None or candidate[:2] < best[j][:2]:
                best[j] = candidate
    lines, j = [], n
    while j > 0:
        i = best[j][2]
        lines.append(" ".join(tokens[i:j]))
        j = i
    return lines[::-1]


def wrap_srt_file(subtitle_file: str) -> bool:
    """Chèn xuống dòng vào từng mốc phụ đề, giữ mốc thời gian. Lỗi thì không sửa file."""
    with open(subtitle_file, encoding="utf-8") as fh:
        content = fh.read()
    blocks = [b.splitlines() for b in re.split(r"\n\s*\n", content.strip()) if b.strip()]
    if not blocks or any(len(b) < 3 for b in blocks):
        logger.warning("xvai: file phụ đề sai định dạng, không ngắt dòng")
        return False
    out = []
    for block in blocks:
        text = " ".join(line.strip() for line in block[2:])
        out.append("\n".join(block[:2] + wrap_line(text)))
    tmp = subtitle_file + ".xvai.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write("\n\n".join(out) + "\n")
    os.replace(tmp, subtitle_file)
    logger.info(f"xvai: đã ngắt dòng {len(out)} mốc phụ đề (≤ {MAX_LINE_CHARS} ký tự mỗi dòng)")
    return True
