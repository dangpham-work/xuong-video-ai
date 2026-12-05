"""T0.5: đọc số nguyên và số thập phân thành chữ tiếng Việt (giọng chuẩn, dùng "linh", "nghìn")."""

import pytest

from app.xvai.vi_text.numbers import read_decimal, read_integer


@pytest.mark.parametrize(
    "n, expected",
    [
        (0, "không"),
        (5, "năm"),
        (10, "mười"),
        (11, "mười một"),
        (14, "mười bốn"),
        (15, "mười lăm"),
        (20, "hai mươi"),
        (21, "hai mươi mốt"),
        (24, "hai mươi tư"),
        (25, "hai mươi lăm"),
        (50, "năm mươi"),
        (99, "chín mươi chín"),
        (100, "một trăm"),
        (101, "một trăm linh một"),
        (104, "một trăm linh bốn"),
        (105, "một trăm linh năm"),
        (110, "một trăm mười"),
        (115, "một trăm mười lăm"),
        (199, "một trăm chín mươi chín"),
        (1000, "một nghìn"),
        (1005, "một nghìn không trăm linh năm"),
        (2025, "hai nghìn không trăm hai mươi lăm"),
        (10500, "mười nghìn năm trăm"),
        (199000, "một trăm chín mươi chín nghìn"),
        (1000000, "một triệu"),
        (1200000, "một triệu hai trăm nghìn"),
        (1000001, "một triệu không trăm linh một"),
        (2000000000, "hai tỷ"),
    ],
)
def test_read_integer(n, expected):
    assert read_integer(n) == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1,5", "một phẩy năm"),
        ("0,25", "không phẩy hai mươi lăm"),
        ("2,05", "hai phẩy không năm"),
    ],
)
def test_read_decimal(text, expected):
    assert read_decimal(text) == expected
