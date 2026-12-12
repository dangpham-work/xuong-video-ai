"""Danh sách sản phẩm của shop (Kế hoạch 4, T4.4): kiểm ô nhập, lưu ảnh, dùng sản phẩm khi tạo job.

Khi tạo job từ sản phẩm, ảnh được **chép** vào thư mục job (như file khách tải lên) và chữ được
chép vào `inputs`, nên sửa hay xóa sản phẩm sau đó không làm hỏng video đã tạo.
Thông số ở `config/xvai/san_pham.yaml`.
"""

from __future__ import annotations

import io
import json
import re
import shutil
import uuid
from functools import lru_cache
from pathlib import Path

import yaml
from PIL import Image, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.datastructures import FormData, UploadFile

from app.xvai.saas.models import Product
from app.xvai.vi_text import to_nfc

SETTINGS_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "san_pham.yaml"
PRODUCTS_DIR = "products"
NOT_FOUND = "Không có sản phẩm này"
# Tên ảnh do máy chủ đặt; mọi tên khác (kể cả `../`) đều coi như không có.
_IMAGE_NAME = re.compile(r"^[0-9a-f]{16}\.(png|jpg)$")


class ImageError(ValueError):
    pass


class ProductNotFound(Exception):
    pass


@lru_cache(maxsize=1)
def settings() -> dict:
    return yaml.safe_load(SETTINGS_PATH.read_text("utf-8"))


def product_dir(jobs_root: Path, product_id: uuid.UUID) -> Path:
    return Path(jobs_root) / PRODUCTS_DIR / str(product_id)


def image_path(jobs_root: Path, product: Product, name: str) -> Path | None:
    """Đường dẫn ảnh nếu tên hợp lệ và thuộc sản phẩm này; còn lại trả None."""
    if not _IMAGE_NAME.match(name) or name not in product.images:
        return None
    return product_dir(jobs_root, product.id) / name


def get(db: Session, workspace_id: uuid.UUID, product_id) -> Product:
    """Sản phẩm thuộc đúng workspace; id sai dạng hoặc của shop khác đều báo `ProductNotFound`."""
    try:
        pid = uuid.UUID(str(product_id))
    except ValueError:
        raise ProductNotFound(product_id) from None
    product = db.scalar(select(Product).where(Product.id == pid, Product.workspace_id == workspace_id))
    if product is None:
        raise ProductNotFound(product_id)
    return product


def _line(value, limit: int) -> str | None:
    text = " ".join(to_nfc(str(value or "")).split())
    if len(text) > limit:
        raise ValueError(f"Tối đa {limit} ký tự")
    return text or None


def _lines(value, limit: int) -> str | None:
    rows = (" ".join(r.split()) for r in to_nfc(str(value or "")).splitlines())
    text = "\n".join(r for r in rows if r)
    if len(text) > limit:
        raise ValueError(f"Tối đa {limit} ký tự")
    return text or None


def clean_fields(body: dict) -> tuple[dict, dict[str, str]]:
    """Kiểm ô nhập; trả (giá trị sạch, lỗi theo ô). Tên bắt buộc, giá và điểm nổi bật có thể trống."""
    conf = settings()
    out: dict = {}
    errors: dict[str, str] = {}

    def take(key: str, fn):
        try:
            out[key] = fn(body.get(key))
        except ValueError as err:
            errors[key] = str(err)

    def name(v):
        text = _line(v, conf["name_max"])
        if not text:
            raise ValueError("Hãy nhập tên sản phẩm")
        return text

    take("name", name)
    take("price", lambda v: _line(v, conf["price_max"]))
    take("highlights", lambda v: _lines(v, conf["highlights_max"]))
    return out, errors


def save_image(data: bytes, jobs_root: Path, product_id: uuid.UUID) -> str:
    """Mở ảnh bằng Pillow, mã hóa lại (bỏ metadata và mọi thứ giấu trong file), co cạnh dài. Trả tên file."""
    conf = settings()
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in conf["image_formats"]:
                raise ImageError("Ảnh phải là PNG, JPG hoặc WEBP")
            im.load()
            alpha = im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info)
            img = im.convert("RGBA" if alpha else "RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ImageError("File không phải ảnh hợp lệ") from None
    img.thumbnail((conf["image_max_side"], conf["image_max_side"]))
    folder = product_dir(jobs_root, product_id)
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex[:16]}.{'png' if alpha else 'jpg'}"
    tmp = folder / f".{name}.tmp"
    if alpha:
        img.save(tmp, format="PNG", optimize=True)
    else:
        img.save(tmp, format="JPEG", quality=conf["jpeg_quality"])
    tmp.replace(folder / name)
    return name


def delete_files(jobs_root: Path, product_id: uuid.UUID) -> None:
    shutil.rmtree(product_dir(jobs_root, product_id), ignore_errors=True)


def apply_to_form(db: Session, workspace_id: uuid.UUID, form: FormData, recipe, jobs_root: Path) -> FormData:
    """Form tạo job có `product_id`: thêm ảnh và chữ của sản phẩm vào chỗ khách chưa điền.

    Khách đã tải file hay đã gõ chữ vào ô nào thì giữ của khách. Sản phẩm không thuộc
    workspace thì báo `ProductNotFound`. Form không có `product_id` thì trả nguyên.
    """
    raw = str(form.get("product_id") or "").strip()
    if not raw:
        return form
    product = get(db, workspace_id, raw)
    conf = settings()
    keys = {i.key for i in recipe.inputs}
    items = [(k, v) for k, v in form.multi_items() if k not in ("product_id", "inputs")]

    try:
        inputs = json.loads(str(form.get("inputs") or "{}"))
    except ValueError:
        inputs = None
    if isinstance(inputs, dict):
        for key, attr in conf["text_fields"].items():
            value = getattr(product, attr)
            if key in keys and value and not str(inputs.get(key) or "").strip():
                inputs[key] = value
        items.append(("inputs", json.dumps(inputs, ensure_ascii=False)))
    else:  # để bước kiểm ô nhập báo lỗi như cũ
        items.append(("inputs", form.get("inputs")))

    file_keys = [i.key for i in recipe.inputs if i.type == "files"]
    target = next((k for k in conf["image_fields"] if k in file_keys), None)
    if target and not any(hasattr(v, "read") for v in form.getlist(target)):
        for name in product.images:
            path = image_path(jobs_root, product, name)
            if path is not None and path.is_file():
                items.append((target, UploadFile(io.BytesIO(path.read_bytes()), filename=name)))
    return FormData(items)
