"""Sinh phụ đề ASS (libass) từ `texts` của Timeline.

Kiểu chữ, vùng an toàn và từ khóa nổi bật đọc từ `config/xvai/ass_styles.yaml`.
Dòng `caption` có `words` thành karaoke: mỗi từ một thẻ `\\kf`, từ đang đọc đổi
từ màu nền sang màu nổi bật. Chữ dài được ngắt bằng `subtitle_wrap.wrap_line`
(không tách từ ghép) và tự thu nhỏ cho vừa vùng an toàn.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import yaml

from app.xvai.pipeline.timeline import TextItem, Timeline, Word
from app.xvai.subtitle_wrap import wrap_line
from app.xvai.vi_text import to_nfc

STYLES_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "ass_styles.yaml"
STYLE_ORDER = ("hook", "title", "caption", "price", "cta", "label")
MIN_SCALE = 0.5
_PUNCT = ",.;:!?…\"'()"
_NUMBER = re.compile(r"^\d[\d.,]*")


@lru_cache(maxsize=4)
def load_styles(path: Path = STYLES_PATH) -> dict:
    return yaml.safe_load(Path(path).read_text("utf-8"))


def _time(seconds: float) -> str:
    cs = round(seconds * 100)
    h, rest = divmod(cs, 360000)
    m, rest = divmod(rest, 6000)
    s, cs = divmod(rest, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _clean(text: str) -> str:
    """Bỏ ký tự điều khiển của ASS để chữ người dùng không thành thẻ định dạng."""
    return to_nfc(text).replace("{", "(").replace("}", ")").replace("\\", "／")


def _margins(conf: dict, style: dict, w: int, h: int) -> tuple[int, int, int]:
    zone = conf["safe_zone"]
    margin_l = round(w * zone["left"])
    margin_r = round(w * zone["right"])
    ratio = style.get("margin_v_ratio", 0.0)
    align = style["align"]
    if align in (7, 8, 9):
        ratio = max(ratio, zone["top"])
    elif align in (1, 2, 3):
        ratio = max(ratio, zone["bottom"])
    return margin_l, margin_r, round(h * ratio)


def _style_line(name: str, conf: dict, w: int, h: int) -> str:
    st = conf["styles"][name]
    primary = st["color"]
    secondary = st.get("base_color", primary)
    border_style = 3 if st.get("box") else 1
    ml, mr, mv = _margins(conf, st, w, h)
    bold = -1 if st.get("bold") else 0
    return (
        f"Style: {name},{conf['font']},{st['size']},{primary},{secondary},"
        f"{st['outline_color']},&H80000000,{bold},0,0,0,100,100,0,0,{border_style},"
        f"{st['outline']},{st.get('shadow', 0)},{st['align']},{ml},{mr},{mv},1"
    )


def _bare(token: str) -> str:
    return token.lower().strip(_PUNCT)


def _highlighted(tokens: list[str], keywords: list[str]) -> set[int]:
    hits: set[int] = set()
    bares = [_bare(t) for t in tokens]
    for kw in (to_nfc(k).lower() for k in keywords):
        parts = kw.split()
        if len(parts) > 1:
            for i in range(len(bares) - len(parts) + 1):
                if bares[i : i + len(parts)] == parts:
                    hits.update(range(i, i + len(parts)))
            continue
        for i, bare in enumerate(bares):
            if len(kw) == 1:
                if bare.endswith(kw) and _NUMBER.match(bare) and _NUMBER.match(bare).end() == len(bare) - 1:
                    hits.add(i)
            elif bare == kw:
                hits.add(i)
    return hits


def _token_bounds(tokens: list[str], item: TextItem) -> list[float]:
    """Mốc biên của từng chữ: biên 0 là đầu dòng, biên cuối là cuối dòng.

    Chữ khớp lần lượt với `words` (so sau khi bỏ dấu câu, chữ thường); chữ không
    có mốc thì chia đều khoảng trống giữa hai mốc đã biết.
    """
    words: list[Word] = list(item.words or [])
    ends: list[float | None] = [None] * len(tokens)
    j = 0
    for i, tok in enumerate(tokens):
        if j < len(words) and _bare(words[j].w) == _bare(tok):
            ends[i] = words[j].end
            j += 1
    ends[-1] = item.end
    bounds = [item.start]
    i = 0
    while i < len(tokens):
        if ends[i] is not None:
            bounds.append(max(ends[i], bounds[-1]))
            i += 1
            continue
        k = i
        while ends[k] is None:
            k += 1
        left, right = bounds[-1], max(ends[k], bounds[-1])
        steps = k - i + 1
        for s in range(1, steps + 1):
            bounds.append(left + (right - left) * s / steps)
        i = k + 1
    return bounds


def _event_text(item: TextItem, conf: dict, w: int) -> str:
    st = conf["styles"][item.style]
    text = _clean(item.text)
    lines = wrap_line(text) or [text]
    tokens = " ".join(lines).split()
    breaks: set[int] = set()
    count = 0
    for line in lines[:-1]:
        count += len(line.split())
        breaks.add(count)

    zone = conf["safe_zone"]
    avail = w * (1 - zone["left"] - zone["right"])
    longest = max(len(line) for line in lines)
    size = float(st["size"])
    while longest * size * conf["char_width_ratio"] > avail and size > st["size"] * MIN_SCALE:
        size *= 0.9
    prefix = f"{{\\fs{int(size)}}}" if int(size) != st["size"] else ""

    hits = _highlighted(tokens, conf.get("highlight_keywords", [])) if item.style == "caption" else set()
    karaoke = item.style == "caption" and item.words
    bounds = _token_bounds(tokens, item) if karaoke else []
    tag = conf["highlight_tag"]
    parts: list[str] = []
    for i, tok in enumerate(tokens):
        if i in breaks:
            parts.append("\\N")
        elif i > 0:
            parts.append(" ")
        if karaoke:
            k = round(bounds[i + 1] * 100) - round(bounds[i] * 100)
            parts.append(f"{{\\kf{k}}}")
        if i in hits:
            parts.append(f"{tag}{tok}{{\\r}}")
        else:
            parts.append(tok)
    return prefix + "".join(parts)


BRAND_STYLES = ("cta", "price")


def ass_color(hex_color: str, alpha: str = "00") -> str:
    """`#RRGGBB` → `&HAABBGGRR` của ASS."""
    return f"&H{alpha}{hex_color[5:7]}{hex_color[3:5]}{hex_color[1:3]}".upper()


def _branded(conf: dict, t: Timeline) -> dict:
    """Hộp chữ câu kêu gọi và giá theo màu shop (T4.3). Không sửa bảng kiểu dùng chung (đã cache)."""
    brand = t.brand
    if brand is None:
        return conf
    if brand.font:
        conf = conf | {"font": brand.font}
    if brand.accent is None:
        return conf
    styles = dict(conf["styles"])
    for name in BRAND_STYLES:
        styles[name] = styles[name] | {"color": ass_color(brand.accent_text), "outline_color": ass_color(brand.accent)}
    return conf | {"styles": styles}


def build_ass(t: Timeline, styles_path: Path = STYLES_PATH) -> str:
    conf = _branded(load_styles(styles_path), t)
    w, h = t.canvas.width, t.canvas.height
    out = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {w}",
        f"PlayResY: {h}",
        "WrapStyle: 2",
        "ScaledBorderAndShadow: yes",
        "YCbCr Matrix: TV.709",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        *(_style_line(name, conf, w, h) for name in STYLE_ORDER),
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for item in t.texts:
        layer = 1 if item.style == "label" else 0
        out.append(
            f"Dialogue: {layer},{_time(item.start)},{_time(item.end)},{item.style},,0,0,0,,"
            f"{_event_text(item, conf, w)}"
        )
    return "\n".join(out) + "\n"


def write_ass(t: Timeline, path: Path, styles_path: Path = STYLES_PATH) -> Path:
    path = Path(path)
    path.write_text(build_ass(t, styles_path), encoding="utf-8")
    return path
