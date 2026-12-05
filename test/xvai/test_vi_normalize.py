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


# Các ca từ lần soát PR #4 (05/12/2026)
@pytest.mark.parametrize(
    "text, expected",
    [
        # 1. Thập phân liền chữ: đọc trọn hoặc giữ nguyên, không đọc nửa vời
        ("giá 2,5tr", "giá hai triệu năm trăm nghìn"),
        ("giá 1.5tr", "giá một triệu năm trăm nghìn"),
        ("tăng 2.5x", "tăng 2.5x"),
        # 2. Thẻ ngắt nghỉ của repo gốc giữ nguyên
        ("Giá 99k [pause: 2] mua ngay", "Giá chín mươi chín nghìn [pause: 2] mua ngay"),
        ("chờ [pause: 1.5s] nhé", "chờ [pause: 1.5s] nhé"),
        # 3. Giờ
        ("lúc 10:30 sáng", "lúc mười giờ ba mươi sáng"),
        ("lúc 8:00", "lúc tám giờ"),
        # 4. Số điện thoại giữ nguyên chữ số, không đọc thành số lớn. Viết thành chữ từng số
        # làm Edge TTS hỏng 3/3 lần (thử ngày 05/12/2026); chữ số gốc thì Edge đọc được.
        ("Gọi 0912345678 ngay", "Gọi 0912345678 ngay"),
        ("Zalo 0987.654.321", "Zalo 0987.654.321"),
        ("Hotline 1900 1234", "Hotline 1900 1234"),
        # 6. Ngày không năm và phân số: giữ nguyên
        ("ngày 1/4", "ngày 1/4"),
        ("Sale 11/11", "Sale 11/11"),
        ("1/2 giá", "1/2 giá"),
        # 7. Tên công nghệ
        ("mạng 4G", "mạng bốn G"),
        ("tivi 4K", "tivi bốn K"),
        ("dung lượng 2.5M", "dung lượng 2.5M"),
        # 8. Phân cách nghìn kiểu Anh
        ("giá 1,299,000đ", "giá một triệu hai trăm chín mươi chín nghìn đồng"),
        # 10. Khoảng số
        ("giao trong 3-5 ngày", "giao trong ba đến năm ngày"),
        # Số dính dấu chấm rồi chữ: giữ nguyên để số dòng không đổi
        ("bước 5.Mua", "bước 5.Mua"),
    ],
)
def test_ca_tu_lan_soat(text, expected):
    assert normalize_for_tts(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "Giá chỉ 1,5tr. Mua ngay!",
        "Mở cửa lúc 10:30, giá chỉ 99k.",
        "Mở cửa lúc 10:30, giá 5.Mua ngay.",
        "Giá 1,299,000đ, gọi 0912345678.",
    ],
)
def test_so_dong_khong_doi(text):
    from app.utils import utils

    assert len(utils.split_string_by_punctuations(normalize_for_tts(text))) == len(
        utils.split_string_by_punctuations(text)
    )
