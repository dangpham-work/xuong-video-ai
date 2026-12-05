"""T0.5: chuẩn hóa chữ gửi TTS (Kế hoạch 0, mục 4). Ca số đọc thêm do Đăng duyệt nằm ở
test/xvai/data/bang_ca_doc_so.yaml."""

import unicodedata
from pathlib import Path

import pytest
import yaml

from app.xvai.vi_text import normalize_for_tts, to_nfc

CASES_FILE = Path(__file__).parent / "data" / "bang_ca_doc_so.yaml"


def test_to_nfc_gop_dau_to_hop():
    decomposed = unicodedata.normalize("NFD", "Sản phẩm mới")
    assert decomposed != "Sản phẩm mới"
    assert to_nfc(decomposed) == "Sản phẩm mới"


@pytest.mark.parametrize(
    "text, expected",
    [
        # Ví dụ trong đề bài
        ("giá chỉ 199k", "giá chỉ một trăm chín mươi chín nghìn"),
        ("Giá 199.000đ", "Giá một trăm chín mươi chín nghìn đồng"),
        ("giảm 50%", "giảm năm mươi phần trăm"),
        ("hỗ trợ 24/7", "hỗ trợ hai tư trên bảy"),
        ("mua 2 sp", "mua hai sản phẩm"),
        # Tiền
        ("chỉ 1tr2", "chỉ một triệu hai trăm nghìn"),
        ("chỉ 1tr", "chỉ một triệu"),
        ("chỉ 1tr5", "chỉ một triệu năm trăm nghìn"),
        ("giá 1.500.000 VNĐ", "giá một triệu năm trăm nghìn đồng"),
        ("giá 99K", "giá chín mươi chín nghìn"),
        # Phần trăm và thập phân
        ("tăng 1,5%", "tăng một phẩy năm phần trăm"),
        ("nặng 1,5 kg", "nặng một phẩy năm ki lô gam"),
        # Ngày
        ("ngày 05/12/2026", "ngày mùng năm tháng mười hai năm hai nghìn không trăm hai mươi sáu"),
        ("ngày 20/4/2025", "ngày hai mươi tháng tư năm hai nghìn không trăm hai mươi lăm"),
        # Số thường
        ("còn 21 suất", "còn hai mươi mốt suất"),
        ("tặng 1.000.000 lượt", "tặng một triệu lượt"),
        # Viết tắt và từ tiếng Anh giữ nguyên
        ("Freeship toàn quốc", "Freeship toàn quốc"),
        ("SP chính hãng", "sản phẩm chính hãng"),
    ],
)
def test_normalize_for_tts(text, expected):
    assert normalize_for_tts(text) == expected


def test_giu_nguyen_dau_cau_ngat_dong():
    text = "Giá 199.000đ, giảm 1,5% nữa. Hotline 24/7!"
    out = normalize_for_tts(text)
    assert [c for c in out if c in ",.!?;:"] == [",", ".", "!"]


def test_khong_doi_chu_trong_tu():
    # "k" trong từ thường, "sp" trong từ khác không bị thay
    assert normalize_for_tts("kem spa ok") == "kem spa ok"


def test_ket_qua_o_dang_nfc():
    out = normalize_for_tts(unicodedata.normalize("NFD", "Giảm 50% hôm nay"))
    assert out == unicodedata.normalize("NFC", out)


def _table_cases():
    data = yaml.safe_load(CASES_FILE.read_text(encoding="utf-8")) or {}
    return [(c["viet"], c["doc"]) for c in data.get("ca", []) if c.get("doc")]


@pytest.mark.parametrize("text, expected", _table_cases())
def test_bang_ca_cua_dang(text, expected):
    assert normalize_for_tts(text) == expected
