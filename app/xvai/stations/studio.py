"""Trạm `studio` (M11): tách nền ảnh sản phẩm rồi đặt lên phông studio 9:16 có bóng đổ.

Tách nền qua dịch vụ `cutout` (BiRefNet). Ảnh PNG đã có nền trong suốt thì dùng luôn.
Không có dịch vụ hoặc gọi lỗi: giữ ảnh gốc, bo góc thành thẻ trên phông.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml
from loguru import logger

from app.xvai import ai_services, cost
from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.media import current_media
from app.xvai.pipeline.station import StationError, StationResult, station

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "studio.yaml"


@lru_cache(maxsize=1)
def load_config() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def _gradient(size, top, bottom):
    from PIL import Image

    strip = Image.new("RGB", (1, size[1]))
    last = max(1, size[1] - 1)
    for y in range(size[1]):
        strip.putpixel((0, y), tuple(round(a + (b - a) * y / last) for a, b in zip(top, bottom)))
    return strip.resize(size)


def has_transparency(path: Path) -> bool:
    from PIL import Image

    with Image.open(path) as im:
        if im.mode not in ("RGBA", "LA", "PA") and "transparency" not in im.info:
            return False
        return im.convert("RGBA").getchannel("A").getextrema()[0] < 250


def compose(src: Path, dst: Path, backdrop: str, cut_out: bool) -> None:
    """Ghép sản phẩm lên phông. `cut_out`: ảnh đã tách nền (dùng kênh alpha)."""
    from PIL import Image, ImageDraw, ImageFilter, ImageOps

    conf = load_config()
    size = (conf["canvas"]["width"], conf["canvas"]["height"])
    top, bottom = conf["backdrops"][backdrop]
    with Image.open(src) as im:
        im.draft("RGB", (size[0] * 2, size[1] * 2))  # JPEG lớn: giải mã nhỏ lại cho nhẹ RAM
        product = ImageOps.exif_transpose(im).convert("RGBA")
    if cut_out and (box := product.getchannel("A").getbbox()):
        product = product.crop(box)
    scale = min(size[0] * conf["max_width_ratio"] / product.width, size[1] * conf["max_height_ratio"] / product.height)
    product = product.resize((max(1, round(product.width * scale)), max(1, round(product.height * scale))),
                             Image.Resampling.LANCZOS)
    if not cut_out:
        mask = Image.new("L", product.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, *product.size), conf["corner_radius"], fill=255)
        flat = Image.new("RGBA", product.size, (255, 255, 255, 255))
        flat.alpha_composite(product)
        flat.putalpha(mask)
        product = flat
    x = (size[0] - product.width) // 2
    y = round(size[1] * conf["center_y_ratio"] - product.height / 2)
    canvas = _gradient(size, top, bottom).convert("RGBA")
    shade = conf["shadow"]
    alpha = Image.new("L", size, 0)
    alpha.paste(product.getchannel("A").point(lambda v: round(v * shade["opacity"])), (x, y + shade["offset_y"]))
    shadow = Image.new("RGBA", size, (0, 0, 0, 0))
    shadow.putalpha(alpha.filter(ImageFilter.GaussianBlur(shade["blur"])))
    canvas.alpha_composite(shadow)
    canvas.alpha_composite(product, (x, y))
    canvas.convert("RGB").save(dst, "PNG")


def run_studio(ctx: JobContext, params: dict) -> StationResult:
    backdrop = str(params.get("backdrop") or "sang")
    if backdrop not in load_config()["backdrops"]:
        raise StationError(f"Không có phông nền «{backdrop}»")
    media = current_media(ctx)
    if not any(m["kind"] == "image" for m in media):
        raise StationError("Cần ít nhất một ảnh sản phẩm")
    work = ctx.temp_dir("studio")
    out, notes = [], []
    service_ok, kept = True, 0
    for i, item in enumerate(media):
        if item["kind"] != "image":
            out.append(item)
            continue
        src = ctx.resolve(item["path"])
        dst = work / f"studio_{i:02d}.png"
        try:
            cut = src if has_transparency(src) else None
            if cut is None and service_ok:
                try:
                    res = ai_services.call("cutout", src, work / f"cut_{i:02d}.png")
                    cost.record(ctx, "studio", "cutout", res.cost_usd, res.gpu_seconds)
                    if has_transparency(res.path):
                        cut = res.path
                except ai_services.ServiceUnavailable as err:
                    service_ok = False  # không thử lại cho các ảnh sau
                    notes.append(f"Không tách được nền ({err}), đặt ảnh gốc lên phông")
            compose(cut or src, dst, backdrop, cut is not None)
        except (OSError, ValueError) as err:
            raise StationError(f"Không đọc được ảnh «{item['original_name']}»: {str(err)[:150]}") from None
        kept += cut is None
        out.append(item | {"path": ctx.relpath(dst), "width": load_config()["canvas"]["width"],
                           "height": load_config()["canvas"]["height"]})
    ctx.data["studio"] = {"media": out, "backdrop": backdrop}
    logger.bind(job_id=ctx.job_id, station="studio").info("{} ảnh, {} ảnh giữ nền gốc", len(out), kept)
    return StationResult(fallback="giu_nen_goc" if kept else None, notes=notes)


station("studio")(run_studio)
