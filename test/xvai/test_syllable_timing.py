import pytest

from app.xvai.syllable_timing import split_by_syllables


def test_split_by_syllables_covers_range():
    words = split_by_syllables("Áo thun cotton giá chỉ 199k", 1.0, 4.0)
    assert [w["w"] for w in words] == ["Áo", "thun", "cotton", "giá", "chỉ", "199k"]
    assert words[0]["start"] == 1.0 and words[-1]["end"] == 4.0
    for a, b in zip(words, words[1:]):
        assert a["end"] == pytest.approx(b["start"]) and a["end"] > a["start"]
    # "199k" đọc dài ("một trăm chín mươi chín nghìn") nên được nhiều thời gian nhất
    dur = {w["w"]: w["end"] - w["start"] for w in words}
    assert dur["199k"] == max(dur.values())


def test_split_keeps_punctuation_with_word():
    words = split_by_syllables("Mua ngay , kẻo lỡ nhé !", 0.0, 2.0)
    assert [w["w"] for w in words] == ["Mua", "ngay,", "kẻo", "lỡ", "nhé!"]


def test_min_word_duration():
    words = split_by_syllables("a b c ddddđđđ eeeeeeeeeeeeeee", 0.0, 1.0)
    assert all(w["end"] - w["start"] >= 0.08 - 1e-9 for w in words)
    assert words[-1]["end"] == 1.0


def test_too_short_range_splits_evenly():
    words = split_by_syllables("một hai ba bốn năm", 0.0, 0.2)
    assert [round(w["end"] - w["start"], 3) for w in words] == [0.04] * 5


def test_empty_text():
    assert split_by_syllables("   ", 0.0, 1.0) == []


def test_nfc():
    import unicodedata
    words = split_by_syllables(unicodedata.normalize("NFD", "giá rẻ"), 0, 1)
    assert words[0]["w"] == "giá"
