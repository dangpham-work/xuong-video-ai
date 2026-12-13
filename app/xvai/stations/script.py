"""Trạm `script` (M4): viết kịch bản bán hàng.

Có LLM (`llm_provider` trong config.toml đã đủ khóa) thì gọi LLM với prompt ở
`config/xvai/prompts.yaml`, kiểm kết quả bằng `SalesScript`; JSON hỏng thì sửa,
vẫn hỏng thì gọi lại một lần, vẫn hỏng hoặc lỗi mạng thì dùng mẫu. Không có LLM
thì dùng mẫu theo ngành hàng ở `config/xvai/kich_ban_mau.yaml`.
"""

from __future__ import annotations

import json
import random
import re
import zlib
from functools import lru_cache
from pathlib import Path
from string import Template
from typing import Annotated

import yaml
from loguru import logger
from pydantic import BaseModel, Field, ValidationError, field_validator

from app.config import config
from app.xvai import cost
from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.station import StationError, StationResult, station
from app.xvai.vi_text import to_nfc

CONFIG_DIR = Path(__file__).resolve().parents[3] / "config" / "xvai"
TEMPLATES_PATH = CONFIG_DIR / "kich_ban_mau.yaml"
PROMPTS_PATH = CONFIG_DIR / "prompts.yaml"
CHARS_PER_SECOND = 15
HOOK_MAX = 69
CAPTION_MAX = 149


class ScriptInvalid(ValueError):
    """Kịch bản không đúng cấu trúc."""


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", to_nfc(str(text))).strip()


def _hashtag(tag: str) -> str:
    tag = re.sub(r"[\s#]+", "", _clean(tag))
    return f"#{tag}" if tag else ""


class SalesScript(BaseModel):
    hooks: Annotated[list[str], Field(min_length=1)]
    body: Annotated[list[str], Field(min_length=3, max_length=6)]
    cta: Annotated[str, Field(min_length=1)]
    caption: Annotated[str, Field(min_length=1, max_length=CAPTION_MAX)]
    hashtags: Annotated[list[str], Field(min_length=3, max_length=5)]

    @field_validator("hooks", "body", mode="before")
    @classmethod
    def _lines(cls, v):
        return [s for s in (_clean(x) for x in v) if s]

    @field_validator("hooks")
    @classmethod
    def _hook_len(cls, v):
        for h in v:
            if len(h) > HOOK_MAX:
                raise ValueError(f"hook dài {len(h)} ký tự (tối đa {HOOK_MAX})")
        return v

    @field_validator("cta", mode="before")
    @classmethod
    def _cta(cls, v):
        return _clean(v)

    @field_validator("caption", mode="before")
    @classmethod
    def _caption(cls, v):
        v = _clean(v)
        if len(v) > CAPTION_MAX:
            v = v[:CAPTION_MAX].rsplit(" ", 1)[0].rstrip(" ,.;:")
        return v

    @field_validator("hashtags", mode="before")
    @classmethod
    def _tags(cls, v):
        seen: list[str] = []
        for t in v:
            tag = _hashtag(t)
            if tag and tag.lower() not in {s.lower() for s in seen}:
                seen.append(tag)
        return seen


def target_chars(duration_s: float) -> int:
    return round(duration_s * CHARS_PER_SECOND)


# ---------- đọc JSON của LLM ----------

def _loads_lenient(raw: str):
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        pass
    try:  # gói tùy chọn, có thì dùng
        import json_repair

        return json_repair.loads(raw)
    except ImportError:
        pass
    text = re.sub(r"```(?:json)?", "", str(raw))
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ScriptInvalid("Không thấy đối tượng JSON")
    text = re.sub(r",\s*([}\]])", r"\1", text[start : end + 1])
    try:
        return json.loads(text)
    except json.JSONDecodeError as err:
        raise ScriptInvalid(f"JSON hỏng: {err}") from None


def parse_script(raw: str, variants: int) -> SalesScript:
    data = _loads_lenient(raw)
    if not isinstance(data, dict):
        raise ScriptInvalid("JSON không phải đối tượng")
    for key in ("hooks", "body", "hashtags"):
        value = data.get(key)
        if value is not None and not (isinstance(value, list) and all(isinstance(x, str) for x in value)):
            raise ScriptInvalid(f"{key} phải là danh sách chuỗi")
    hooks = [h for h in (_clean(x) for x in data.get("hooks") or []) if h]
    short = [h for h in hooks if len(h) <= HOOK_MAX]
    if len(short) >= variants:
        hooks = short[:variants]
    elif len(hooks) < variants:
        raise ScriptInvalid(f"Cần {variants} hook, LLM trả {len(hooks)}")
    data = data | {"hooks": hooks, "body": list(data.get("body") or [])[:6],
                   "hashtags": list(data.get("hashtags") or [])[:5]}
    try:
        return SalesScript.model_validate(data)
    except ValidationError as err:
        raise ScriptInvalid("; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in err.errors())) from None


# ---------- mẫu ----------

@lru_cache(maxsize=1)
def load_templates() -> dict:
    return yaml.safe_load(TEMPLATES_PATH.read_text("utf-8"))


def pick_category(product: str) -> str:
    name = _clean(product).lower()
    for cat, block in load_templates()["categories"].items():
        for kw in block.get("keywords") or []:
            if re.search(rf"(?<!\w){re.escape(kw.lower())}(?!\w)", name):
                return cat
    return "chung"


def _short_product(product: str, limit: int) -> str:
    product = _clean(product)
    if len(product) <= limit:
        return product
    cut = product[:limit].rsplit(" ", 1)[0]
    return cut or product[:limit]


def _fill(text: str, values: dict) -> str | None:
    """Thay chỗ trống; câu cần giá trị không có thì trả None."""
    for key in re.findall(r"\{(\w+)\}", text):
        if not values.get(key):
            return None
    def sub(m: re.Match) -> str:
        value = values[m.group(1)]
        first = value.split(" ", 1)[0]
        # Giữa câu: "Áo thun" → "áo thun"; giữ tên viết hoa toàn bộ như "JBL".
        if m.start() > 0 and first[:1].isupper() and not first.isupper():
            value = value[:1].lower() + value[1:]
        return value

    return _clean(re.sub(r"\{(\w+)\}", sub, text))


def template_script(
    product: str, price: str, highlights: list[str], variants: int, category: str | None,
    seed: int, duration: float = 30,
) -> SalesScript:
    tpl = load_templates()
    cats = tpl["categories"]
    cat = category if category in cats else pick_category(product)
    block, common = cats[cat], cats["chung"]
    hl = [h for h in (_clean(x) for x in highlights) if h] or list(block["default_highlights"])
    hl += list(block["default_highlights"])
    values = {"product": _short_product(product, tpl["product_max_chars"]), "price": _clean(price),
              "highlight_1": hl[0], "highlight_2": hl[1]}
    rng = random.Random(seed)

    def options(lines: list[str]) -> list[str]:
        filled = [f for f in (_fill(x, values) for x in lines) if f]
        return list(dict.fromkeys(filled))

    hooks = options(block["hooks"])
    rng.shuffle(hooks)
    hooks = [h for h in hooks if len(h) <= HOOK_MAX]
    if len(hooks) < variants:
        extra = [h for h in options(common["hooks"]) if len(h) <= HOOK_MAX and h not in hooks]
        rng.shuffle(extra)
        hooks += extra
    hooks = hooks[:variants]

    cta = rng.choice(options(block["cta"]))
    pool = options(block["body"])
    rng.shuffle(pool)
    extra = [b for b in options(common["body"]) if b not in pool]
    rng.shuffle(extra)
    pool += extra
    target = target_chars(duration)
    fixed = max(len(h) for h in hooks) + len(cta)
    chosen: list[str] = []
    for sentence in pool:
        length = fixed + sum(len(s) + 1 for s in chosen)
        if len(chosen) >= 3 and length >= target * 0.95:
            break
        if len(chosen) >= 3 and length + len(sentence) > target * 1.15:
            break
        chosen.append(sentence)
    body = chosen
    while len(body) > 6:  # quá 6 ý: ghép hai câu ngắn nhất kề nhau
        k = min(range(len(body) - 1), key=lambda i: len(body[i]) + len(body[i + 1]))
        body = body[:k] + [f"{body[k]} {body[k + 1]}"] + body[k + 2 :]

    caption = rng.choice(options(block["captions"]))
    tags = list(block["hashtags"])
    return SalesScript(hooks=hooks, body=body, cta=cta, caption=caption, hashtags=tags[:4])


# ---------- LLM ----------

@lru_cache(maxsize=1)
def load_prompts() -> dict:
    return yaml.safe_load(PROMPTS_PATH.read_text("utf-8"))


def build_prompt(product: str, price: str, highlights: list[str], variants: int, duration: float) -> str:
    prompts = load_prompts()
    values = {
        "product": _clean(product), "price": _clean(price) or "(không ghi giá, đừng nhắc giá)",
        "highlights": "\n".join(f"- {h}" for h in highlights) or "- (không có)",
        "variants": variants, "duration": f"{duration:g}", "target_chars": target_chars(duration),
    }
    system = Template(prompts["script_system"]).safe_substitute(values).strip()
    user = Template(prompts["script_user"]).safe_substitute(values).strip()
    return f"{system}\n\n{user}"


def llm_configured() -> bool:
    from app.models.llm_provider import get_llm_provider

    name = str(config.app.get("llm_provider", "") or "").strip().lower()
    provider = get_llm_provider(name) if name else None
    if provider is None:
        return False
    return not provider.requires_api_key or bool(config.app.get(provider.config_key("api_key")))


def _call_llm(prompt: str, app_config: dict | None = None) -> str:
    from app.services.llm import _generate_response

    reply = _generate_response(prompt) if app_config is None else _generate_response(prompt, app_config=app_config)
    # Repo gốc báo lỗi (khóa sai, mất mạng…) bằng chuỗi "Error: …" thay vì ném lỗi.
    if isinstance(reply, str) and reply.lstrip().startswith("Error:"):
        raise RuntimeError(reply.strip()[:300])
    return reply


def uses_shop_key(ctx: JobContext | None) -> bool:
    """Job của gói "Tự có khóa" (T4.5): chỉ được gọi LLM bằng khóa của shop, không bao giờ bằng khóa của Xưởng."""
    return ctx is not None and (ctx.data or {}).get("ai_key") == "shop"


def llm_ready(ctx: JobContext | None = None) -> bool:
    """Có nên thử gọi LLM không. Job dùng khóa shop luôn thử (lỗi thì trạm dùng mẫu và báo shop)."""
    return True if uses_shop_key(ctx) else llm_configured()


def call_llm(ctx: JobContext | None, prompt: str) -> str:
    """Gọi LLM cho một job: khóa của shop nếu job thuộc gói Tự có khóa, ngược lại khóa của Xưởng."""
    if not uses_shop_key(ctx):
        return _call_llm(prompt)
    from app.xvai.saas import ai_keys

    conf: dict = {}
    try:
        conf = ai_keys.config_for_job(ctx.job_id)
        return _call_llm(prompt, conf)
    except Exception as err:
        key = next((v for k, v in conf.items() if k.endswith("_api_key")), None)
        message = ai_keys.redact(str(err), key)[:200]
        if not message.startswith("Khóa AI của shop"):
            message = f"Khóa AI của shop lỗi: {message}"
        raise ai_keys.ShopKeyError(message) from None


def llm_usd(ctx: JobContext | None) -> float | None:
    """Chi phí LLM Xưởng phải trả: 0 khi job dùng khóa của shop, None để tính theo đơn giá."""
    return 0.0 if uses_shop_key(ctx) else None


def _params(params: dict) -> tuple[str, str, list[str], int, float, str | None]:
    product = _clean(params.get("product") or "")
    if not product:
        raise StationError("Chưa nhập tên sản phẩm")
    try:
        variants = int(params.get("variants", 3))
        duration = float(params.get("duration", 30))
    except (TypeError, ValueError):
        raise StationError("Số phiên bản và thời lượng phải là số") from None
    if not 1 <= variants <= 5:
        raise StationError("Số phiên bản hook phải từ 1 đến 5")
    if not 5 <= duration <= 180:
        raise StationError("Thời lượng phải từ 5 đến 180 giây")
    raw = params.get("highlights") or []
    highlights = raw.splitlines() if isinstance(raw, str) else list(raw)
    highlights = [h for h in (_clean(x) for x in highlights) if h]
    return product, _clean(params.get("price") or ""), highlights, variants, duration, params.get("category")


def _call_recorded(ctx: JobContext, prompt: str) -> str:
    raw = call_llm(ctx, prompt)
    cost.record(ctx, "script", "llm", usd=llm_usd(ctx))
    return raw


def run_script(ctx: JobContext, params: dict) -> StationResult:
    product, price, highlights, variants, duration, category = _params(params)
    seed = int(params.get("seed", zlib.crc32(ctx.job_id.encode())))
    log = logger.bind(job_id=ctx.job_id, station="script")
    notes: list[str] = []
    script = None
    fallback = "mau"

    if llm_ready(ctx):
        prompt = build_prompt(product, price, highlights, variants, duration)
        try:
            raw = _call_recorded(ctx, prompt)
            try:
                script = parse_script(raw, variants)
            except ScriptInvalid as err:
                log.warning("LLM trả kịch bản hỏng, gọi lại: {}", err)
                repair = Template(load_prompts()["script_repair"]).safe_substitute(
                    error=str(err)[:200], variants=variants)
                script = parse_script(_call_recorded(ctx, f"{prompt}\n\n{repair.strip()}"), variants)
        except ScriptInvalid as err:
            notes.append(f"LLM trả kịch bản sai cấu trúc hai lần, dùng mẫu: {str(err)[:200]}")
        except Exception as err:  # lỗi mạng, khóa, giới hạn lượt…
            notes.append(f"Gọi LLM lỗi, dùng mẫu: {str(err)[:200]}")
        fallback = None if script else "mau_sau_loi_llm"

    source = "llm" if script else "mau"
    if script is None:
        script = template_script(product, price, highlights, variants, category, seed, duration)
    if shop_cta := _clean((ctx.data.get("shop") or {}).get("cta") or ""):
        script.cta = shop_cta  # câu kêu gọi của shop (T4.3): đọc và hiện đúng câu shop đã chọn
    ctx.data["script"] = script.model_dump() | {"source": source}
    log.info("kịch bản từ {} ({} hook)", source, len(script.hooks))
    return StationResult(fallback=fallback, notes=notes)


station("script")(run_script)
