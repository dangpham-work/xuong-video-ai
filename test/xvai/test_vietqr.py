"""T2.5: chuỗi VietQR (EMVCo) sinh tại máy chủ, không cần Postgres."""

from app.xvai.saas import vietqr


def test_crc16_ccitt_false_check_value():
    # Giá trị kiểm chuẩn của CRC-16/CCITT-FALSE cho "123456789" là 0x29B1
    # (bảng tham số CRC của Greg Cook, reveng.sourceforge.io/crc-catalogue, mục CRC-16/IBM-3740).
    assert vietqr.crc16("123456789") == "29B1"


def test_payload_structure_and_crc():
    p = vietqr.vietqr_payload("970436", "0011001234567", 50000, "XV7K2Q9M")
    assert p.startswith("000201010212")
    assert "0010A000000727" in p and "0208QRIBFTTA" in p
    assert "5303704" in p and "540550000" in p and "5802VN" in p
    assert "0808XV7K2Q9M" in p
    assert p[-8:-4] == "6304" and vietqr.crc16(p[:-4]) == p[-4:]


def test_tlv_length_counts_characters():
    assert vietqr.tlv("08", "XV ABC") == "0806XV ABC"
