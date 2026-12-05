"""Chia mốc thời gian một câu cho từng từ (âm tiết) khi không có mốc thật.

Tiếng Việt viết mỗi âm tiết một từ chính tả. Thời gian chia theo số nguyên âm
của cách đọc (số như "199k" đọc thành chữ trước khi đếm), mỗi từ tối thiểu 0,08 s.
Dấu câu đứng riêng được dính vào từ trước.
"""

from __future__ import annotations

import unicodedata

from app.xvai.vi_text import normalize_for_tts, to_nfc

MIN_WORD = 0.08
_VOWELS = set("aeiouy")


def _tokens(text: str) -> list[str]:
    tokens: list[str] = []
    for tok in to_nfc(text).split():
        if tokens and not any(ch.isalnum() for ch in tok):
            tokens[-1] += tok
        else:
            tokens.append(tok)
    return tokens


def _weight(token: str) -> int:
    spoken = normalize_for_tts(token) if any(ch.isdigit() for ch in token) else token
    base = unicodedata.normalize("NFD", spoken.lower())
    return max(1, sum(ch in _VOWELS for ch in base))


def split_by_syllables(text: str, start: float, end: float) -> list[dict]:
    tokens = _tokens(text)
    if not tokens:
        return []
    n, span = len(tokens), end - start
    if span < MIN_WORD * n:
        shares = [span / n] * n
    else:
        weights = [_weight(t) for t in tokens]
        extra = span - MIN_WORD * n
        shares = [MIN_WORD + extra * w / sum(weights) for w in weights]
    words, pos = [], start
    for k, (tok, share) in enumerate(zip(tokens, shares)):
        stop = end if k == n - 1 else pos + share
        words.append({"w": tok, "start": round(pos, 3), "end": round(stop, 3)})
        pos = stop
    return words
