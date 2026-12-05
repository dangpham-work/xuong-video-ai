"""T0.6: ngắt dòng phụ đề không tách từ ghép, mỗi dòng ≤ 26 ký tự, chữ dạng NFC.

Bộ câu bán hàng và từ ghép để kiểm nằm ở test/xvai/data/cau_ban_hang.yaml (Codex mở rộng
lên 30 câu, 20 từ ghép theo docs/xvai/phân-công.md mục 5)."""

import unicodedata
from pathlib import Path

import pytest
import yaml

from app.xvai.subtitle_wrap import MAX_LINE_CHARS, segment, wrap_line, wrap_srt_file

DATA = yaml.safe_load(
    (Path(__file__).parent / "data" / "cau_ban_hang.yaml").read_text(encoding="utf-8")
)


def _breaks_inside_compound(lines: list[str], compounds: list[str]) -> list[str]:
    bad = []
    for a, b in zip(lines, lines[1:]):
        joined = f"{a.split()[-1]} {b.split()[0]}".lower().strip(",.!?;:")
        bad += [c for c in compounds if c in f" {joined} " or joined == c]
    return bad


def test_segment_gop_tu_ghep():
    assert segment("sản phẩm chính hãng rất bền") == ["sản phẩm", "chính hãng", "rất", "bền"]


def test_segment_giu_dau_cau_dinh_vao_tu():
    assert segment("Giao hàng nhanh, thanh toán khi nhận hàng") == [
        "Giao hàng", "nhanh,", "thanh toán", "khi", "nhận hàng",
    ]


def test_dong_ngan_giu_nguyen():
    assert wrap_line("Chào cả nhà") == ["Chào cả nhà"]


def test_khong_tach_san_pham():
    lines = wrap_line("Mua ngay hôm nay hai bộ sản phẩm chăm sóc da")
    assert all(len(line) <= MAX_LINE_CHARS for line in lines)
    assert _breaks_inside_compound(lines, ["sản phẩm", "chăm sóc"]) == []


def test_uu_tien_ngat_sau_dau_phay():
    lines = wrap_line("Giao hàng toàn quốc, thanh toán khi nhận hàng")
    assert lines == ["Giao hàng toàn quốc,", "thanh toán khi nhận hàng"]


@pytest.mark.parametrize("sentence", DATA["cau"])
def test_bo_cau_ban_hang(sentence):
    lines = wrap_line(sentence)
    assert " ".join(lines) == unicodedata.normalize("NFC", sentence)
    assert all(len(line) <= MAX_LINE_CHARS for line in lines), lines
    assert _breaks_inside_compound(lines, DATA["tu_ghep"]) == [], lines
    assert all(line == unicodedata.normalize("NFC", line) for line in lines)


def test_wrap_srt_file_giu_moc_thoi_gian(tmp_path):
    srt = tmp_path / "subtitle.srt"
    srt.write_text(
        "1\n00:00:01,000 --> 00:00:03,000\nHôm nay shop xả kho áo thun cotton\n\n"
        "2\n00:00:03,100 --> 00:00:04,000\nChào cả nhà\n",
        encoding="utf-8",
    )
    assert wrap_srt_file(str(srt)) is True
    blocks = srt.read_text(encoding="utf-8").strip().split("\n\n")
    first = blocks[0].splitlines()
    assert first[1] == "00:00:01,000 --> 00:00:03,000"
    assert len(first) > 3 and all(len(line) <= MAX_LINE_CHARS for line in first[2:])
    assert blocks[1].splitlines()[2:] == ["Chào cả nhà"]


def test_wrap_srt_nfd_thanh_nfc(tmp_path):
    srt = tmp_path / "subtitle.srt"
    srt.write_text(
        "1\n00:00:01,000 --> 00:00:02,000\n" + unicodedata.normalize("NFD", "Sản phẩm mới") + "\n",
        encoding="utf-8",
    )
    wrap_srt_file(str(srt))
    assert "Sản phẩm mới" in srt.read_text(encoding="utf-8")


@pytest.mark.parametrize("text", [
    "giảm thêm 50% cho đơn từ 2 sp",
    "Bộ sản phẩm chăm sóc da chính hãng hôm nay chỉ 1,5tr",
    "hotline 0912345678 hỗ trợ 24/7",
])
def test_cac_dong_dai_deu_khong_bo_chu_mo_coi(text):
    """Smoke VieNeu 05/12: dòng cuối từng chỉ còn "1,5tr", "sp", "24/7"."""
    lines = wrap_line(text)
    assert all(len(line) <= MAX_LINE_CHARS for line in lines)
    assert len(lines[-1].split()) > 1, lines
    assert max(map(len, lines)) - min(map(len, lines)) <= 10, lines
