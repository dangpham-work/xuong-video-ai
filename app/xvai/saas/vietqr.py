"""Chuỗi VietQR (chuẩn EMVCo của NAPAS) sinh tại máy chủ (T2.5).

Không gửi số tài khoản ra dịch vụ ảnh QR bên ngoài; web app tự vẽ QR từ chuỗi này.
Cấu trúc: 00 phiên bản, 01 kiểu QR (12 = động, có số tiền), 38 thông tin người nhận
(00 GUID NAPAS, 01 [00 BIN ngân hàng, 01 số tài khoản], 02 dịch vụ QRIBFTTA = chuyển
nhanh tới tài khoản), 53 tiền tệ 704 (VND), 54 số tiền, 58 VN, 62 [08 nội dung], 63 CRC.
"""

from __future__ import annotations

NAPAS_GUID = "A000000727"
SERVICE_TO_ACCOUNT = "QRIBFTTA"


def tlv(tag: str, value: str) -> str:
    return f"{tag}{len(value):02d}{value}"


def crc16(data: str) -> str:
    """CRC-16/CCITT-FALSE (đa thức 0x1021, giá trị đầu 0xFFFF), 4 ký tự hex in hoa."""
    crc = 0xFFFF
    for byte in data.encode("utf-8"):
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return f"{crc:04X}"


def vietqr_payload(bank_bin: str, account: str, amount_vnd: int, memo: str) -> str:
    beneficiary = tlv("00", bank_bin) + tlv("01", account)
    merchant = tlv("00", NAPAS_GUID) + tlv("01", beneficiary) + tlv("02", SERVICE_TO_ACCOUNT)
    body = (tlv("00", "01") + tlv("01", "12") + tlv("38", merchant) + tlv("53", "704")
            + tlv("54", str(int(amount_vnd))) + tlv("58", "VN") + tlv("62", tlv("08", memo)) + "6304")
    return body + crc16(body)
