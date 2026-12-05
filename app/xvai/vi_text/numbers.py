"""Đọc số thành chữ tiếng Việt.

Quy tắc theo cách đọc phổ thông:
- "mốt" cho hàng đơn vị 1 sau "mươi" (21 hai mươi mốt), nhưng 11 là "mười một", 101 là "một trăm linh một".
- "tư" cho hàng đơn vị 4 sau "mươi" (24 hai mươi tư), nhưng 14 là "mười bốn".
- "lăm" cho hàng đơn vị 5 sau "mười"/"mươi" (15 mười lăm, 25 hai mươi lăm), nhưng 105 là "một trăm linh năm".
- "linh" khi hàng chục bằng 0 mà hàng đơn vị khác 0 (105 một trăm linh năm).
- Nhóm nghìn trở lên mà nhóm sau nhỏ hơn 100 thì đọc đủ "không trăm" (1005 một nghìn không trăm linh năm).
"""

DIGITS = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]
SCALES = ["", "nghìn", "triệu", "tỷ"]


def _read_tens_units(tens: int, units: int) -> list[str]:
    if tens == 0:
        return [DIGITS[units]] if units else []
    words = ["mười"] if tens == 1 else [DIGITS[tens], "mươi"]
    if units == 0:
        return words
    if units == 1 and tens > 1:
        words.append("mốt")
    elif units == 4 and tens > 1:
        words.append("tư")
    elif units == 5:
        words.append("lăm")
    else:
        words.append(DIGITS[units])
    return words


def _read_group(n: int, full: bool) -> list[str]:
    """Đọc một nhóm 3 chữ số (0–999). full=True: đọc cả "không trăm", "linh"."""
    hundreds, rest = divmod(n, 100)
    tens, units = divmod(rest, 10)
    words: list[str] = []
    if hundreds or full:
        words += [DIGITS[hundreds], "trăm"]
    if tens == 0 and units and words:
        words += ["linh", DIGITS[units]]
    else:
        words += _read_tens_units(tens, units)
    return words


def read_integer(n: int) -> str:
    if n < 0:
        return "âm " + read_integer(-n)
    if n == 0:
        return DIGITS[0]
    if n >= 1000**4:
        # Từ nghìn tỷ trở lên: đọc phần tỷ bằng đệ quy ("một nghìn tỷ").
        high, low = divmod(n, 1000**3)
        words = read_integer(high).split() + ["tỷ"]
        if low:
            words += _read_below_billion(low, full=True)
        return " ".join(words)
    return " ".join(_read_below_billion(n, full=False))


def _read_below_billion(n: int, full: bool) -> list[str]:
    groups = []
    while n:
        n, g = divmod(n, 1000)
        groups.append(g)
    words: list[str] = []
    top = len(groups) - 1
    for idx in range(top, -1, -1):
        g = groups[idx]
        if g == 0:
            continue
        words += _read_group(g, full=full or idx != top)
        if SCALES[idx]:
            words.append(SCALES[idx])
    return words


def read_digits(digits: str) -> str:
    """Đọc từng chữ số: "05" thành "không năm"."""
    return " ".join(DIGITS[int(d)] for d in digits)


def read_decimal(text: str) -> str:
    """Đọc số thập phân viết kiểu Việt Nam, dấu phẩy ngăn phần lẻ: "1,5" thành "một phẩy năm".

    Phần lẻ có số 0 đứng đầu thì đọc từng chữ số ("2,05" thành "hai phẩy không năm"),
    còn lại đọc như số nguyên ("0,25" thành "không phẩy hai mươi lăm").
    """
    whole, _, frac = text.replace(".", ",").partition(",")
    words = read_integer(int(whole or "0"))
    if not frac:
        return words
    frac_words = read_digits(frac) if frac.startswith("0") else read_integer(int(frac))
    return f"{words} phẩy {frac_words}"
