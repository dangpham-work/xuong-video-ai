"""Hồ sơ shop (Kế hoạch 4, T4.3): kiểm ô nhập, lưu logo, chép hồ sơ vào job lúc tạo.

Hồ sơ được **chép** vào `job_context` (`ctx.data["shop"]`) và logo được chép vào thư mục job,
nên sửa hồ sơ sau đó không làm đổi video đã tạo, chạy tiếp job cũ vẫn ra đúng như lúc tạo.
"""

from __future__ import annotations

import io
import shutil
import uuid
from pathlib import Path

from PIL import Image, UnidentifiedImageError
from sqlalchemy.orm import Session

from app.xvai.pipeline.context import JobContext
from app.xvai.saas.models import ShopProfile
from app.xvai.stations import shop_brand
from app.xvai.templates import list_templates
from app.xvai.vi_text import to_nfc

SHOP_DIR = "shop"
LOGO_NAME = "logo.png"
JOB_LOGO = "brand/shop_logo.png"


class LogoError(ValueError):
    pass


def settings() -> dict:
    return shop_brand.settings()


def logo_path(jobs_root: Path) -> Path:
    return Path(jobs_root) / SHOP_DIR / LOGO_NAME


def _text(value, limit: int) -> str | None:
    text = " ".join(to_nfc(str(value or "")).split())
    if len(text) > limit:
        raise ValueError(f"Tối đa {limit} ký tự")
    return text or None


def clean_fields(body: dict) -> tuple[dict, dict[str, str]]:
    """Kiểm ô nhập; trả (giá trị sạch, lỗi theo ô). Tên shop bắt buộc, còn lại có thể bỏ trống."""
    conf = settings()
    out: dict = {}
    errors: dict[str, str] = {}

    def take(key: str, fn):
        try:
            out[key] = fn(body.get(key))
        except ValueError as err:
            errors[key] = str(err)

    def name(v):
        text = _text(v, conf["name_max"])
        if not text:
            raise ValueError("Hãy nhập tên shop")
        return text

    def industry(v):
        text = _text(v, conf["industry_max"])
        if text and text not in conf["industries"]:
            raise ValueError("Ngành hàng không có trong danh sách")
        return text

    def color(v):
        return shop_brand.normalize_color(v) if str(v or "").strip() else None

    def template(v):
        text = _text(v, 64)
        if text and text not in list_templates():
            raise ValueError("Không có kiểu dựng này")
        return text

    take("name", name)
    take("industry", industry)
    take("accent_color", color)
    take("cta", lambda v: _text(v, conf["cta_max"]))
    take("default_voice", lambda v: _text(v, 120))
    take("default_template", template)

    def choice(key: str, message: str):
        def check(v):
            text = _text(v, 64)
            if text and text not in conf[key]:
                raise ValueError(message)
            return text
        return check

    take("subtitle_font", choice("subtitle_fonts", "Phông chữ này chưa có trong danh sách"))
    take("compliance_mode", choice("compliance_modes", "Chế độ từ khóa không hợp lệ"))
    return out, errors


def save_logo(data: bytes, jobs_root: Path) -> Path:
    """Mở ảnh bằng Pillow, mã hóa lại thành PNG (bỏ metadata và mọi thứ giấu trong file), co cạnh dài."""
    conf = settings()
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in conf["logo_formats"]:
                raise LogoError("Logo phải là ảnh PNG, JPG hoặc WEBP")
            im.load()
            img = im.convert("RGBA")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise LogoError("File không phải ảnh hợp lệ") from None
    img.thumbnail((conf["logo_max_side"], conf["logo_max_side"]))
    target = logo_path(jobs_root)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".tmp")
    img.save(tmp, format="PNG", optimize=True)
    tmp.replace(target)
    return target


def attach_to_job(db: Session, workspace_id: uuid.UUID, ctx: JobContext, jobs_root: Path) -> None:
    """Chép hồ sơ shop (nếu có) vào job mới tạo. Shop chưa điền gì thì job giữ nguyên như cũ."""
    profile = db.get(ShopProfile, workspace_id)
    if profile is None:
        return
    shop: dict = {k: v for k, v in {"industry": profile.industry, "accent_color": profile.accent_color,
                                    "cta": profile.cta, "font": profile.subtitle_font}.items() if v}
    src = logo_path(jobs_root)
    if profile.has_logo and src.is_file():
        dst = ctx.job_dir / JOB_LOGO
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        shop["logo"] = JOB_LOGO
    if not shop:
        return
    ctx.data["shop"] = shop
    ctx.save()
