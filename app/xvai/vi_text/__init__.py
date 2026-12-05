"""Chuẩn hóa tiếng Việt: đưa về NFC và đổi số, ký hiệu thành chữ để giọng đọc đọc đúng."""

from app.xvai.vi_text.normalize import normalize_for_tts, to_nfc

__all__ = ["normalize_for_tts", "to_nfc"]
