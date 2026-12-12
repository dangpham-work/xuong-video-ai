"""Nhận diện shop trong video (T4.3): màu chữ đọc được trên màu chính, phần `brand` của Timeline.

Đây là quyết định của trạm lập kế hoạch; bộ dựng chỉ vẽ đúng những gì `brand` ghi.
Thông số ở `config/xvai/ho_so_shop.yaml`.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import yaml

SETTINGS_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "ho_so_shop.yaml"
_HEX = re.compile(r"^#[0-9A-F]{6}$")


@lru_cache(maxsize=1)
def settings() -> dict:
    return yaml.safe_load(SETTINGS_PATH.read_text("utf-8"))


def normalize_color(value: str) -> str:
    """`#rrggbb` → `#RRGGBB`; sai dạng thì báo `ValueError`."""
    color = str(value or "").strip().upper()
    if not _HEX.match(color):
        raise ValueError("Màu phải có dạng #RRGGBB")
    return color


def _luminance(color: str) -> float:
    def channel(c: int) -> float:
        s = c / 255
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(a: str, b: str) -> float:
    """Tỉ số tương phản WCAG 2 giữa hai màu `#RRGGBB` (1 đến 21)."""
    la, lb = sorted((_luminance(normalize_color(a)), _luminance(normalize_color(b))), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def text_color_for(background: str) -> str:
    """Chữ trắng nếu đủ tương phản, không thì chữ tối; chọn bên tương phản cao hơn khi cả hai đều thấp."""
    conf = settings()
    light, dark = conf["light_text"], conf["dark_text"]
    if contrast(background, light) >= conf["min_contrast"]:
        return light
    return dark if contrast(background, dark) >= contrast(background, light) else light


def timeline_brand(shop: dict | None, job_dir: Path) -> tuple[dict | None, list[str]]:
    """Phần `brand` của Timeline từ `ctx.data["shop"]`, kèm ghi chú khi phải bỏ bớt."""
    if not shop:
        return None, []
    notes: list[str] = []
    brand: dict = {}
    logo = shop.get("logo")
    if logo:
        if (Path(job_dir) / logo).is_file():
            brand["logo"] = logo
            brand["logo_box"] = dict(settings()["logo_box"])
        else:
            notes.append("Không tìm thấy file logo của shop, video không có logo")
    color = shop.get("accent_color")
    if color:
        try:
            accent = normalize_color(color)
        except ValueError:
            notes.append("Màu chính của shop không hợp lệ, dùng màu mặc định")
        else:
            brand["accent"] = accent
            brand["accent_text"] = text_color_for(accent)
    font = shop.get("font")
    if font:
        if font in settings().get("subtitle_fonts", []):
            brand["font"] = font
        else:
            notes.append("Phông chữ của shop không còn trong danh sách, dùng phông mặc định")
    return (brand or None), notes
