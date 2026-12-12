"""Duyệt kịch bản trước khi dựng (T6.1, Figma khung 06). Không biết HTTP: lỗi báo bằng `ReviewError`.

Job dừng ở trạm `review` (`ctx.data["review"]["waiting"]`). Khách xem, sửa từng câu rồi duyệt;
hoặc bấm viết lại thì xóa kết quả các trạm `script`, `compliance`, `review` để chạy lại từ đó.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import ValidationError

from app.xvai.pipeline.context import JobContext
from app.xvai.stations import compliance
from app.xvai.stations.script import CAPTION_MAX, HOOK_MAX, SalesScript
from app.xvai.tts_bridge import tts_text_for
from app.xvai.vi_text import to_nfc

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "duyet_kich_ban.yaml"
FIELDS = ("hooks", "body", "cta", "caption", "hashtags")
REWRITE_STEPS = ("script", "compliance", "review")


class ReviewError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


@lru_cache(maxsize=1)
def settings() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def waiting(ctx: JobContext) -> bool:
    return bool((ctx.data.get("review") or {}).get("waiting"))


def max_hooks(ctx: JobContext) -> int:
    """Số câu mở đầu đã trả credit (ô `variants`); thêm nữa là dựng thêm video không tính tiền."""
    try:
        return max(1, int(ctx.inputs.get("variants") or len(ctx.data["script"]["hooks"])))
    except (TypeError, ValueError, KeyError):
        return 1


def _lines(script: dict):
    for field in ("hooks", "body"):
        for i, text in enumerate(script.get(field) or []):
            yield field, i, text
    for field in ("cta", "caption"):
        if script.get(field):
            yield field, None, script[field]


def score(script: dict) -> dict:
    """Soát lại từ khóa (chỉ cảnh báo, không tự thay): điểm 0–100 và từng cụm kèm gợi ý."""
    groups, _ = compliance.load_rules()
    hits = []
    for field, index, text in _lines(script):
        for h in compliance.check_text(text, replace=False)[1]:
            hits.append({"field": field, "index": index, "label": groups[h["group"]]["label"], **h})
    # Điểm của từng phiên bản: câu mở đầu của bản đó cộng phần lời dùng chung.
    per_hook = [compliance._score([h for h in hits if h["field"] != "hooks" or h["index"] == i])
                for i in range(len(script.get("hooks") or []))]
    return {"mode": "canh_bao", "score": compliance._score(hits), "hits": hits, "per_hook": per_hook}


def view(ctx: JobContext) -> dict:
    script = {k: ctx.data.get("script", {}).get(k) for k in FIELDS}
    voice = str(ctx.inputs.get("voice") or "")
    spoken = [{"field": f, "index": i, "spoken": s} for f, i, t in _lines(script) if f != "caption"
              for s in [tts_text_for(t, voice)] if s != t]
    return {"waiting": waiting(ctx), "script": script, "compliance": score(script), "spoken": spoken,
            "max_hooks": max_hooks(ctx), "limits": {"hook": HOOK_MAX, "caption": CAPTION_MAX,
                                                     "body_lines": settings()["max_body_lines"]},
            "rewrites_left": max(0, settings()["max_rewrites"] - int(ctx.data.get("review_rewrites") or 0)),
            "inputs": {k: ctx.inputs.get(k) for k in ("product_name", "price", "voice", "voice_speed", "variants",
                                                      "duration")}}


def _clean(body: dict, ctx: JobContext) -> dict:
    if not isinstance(body, dict):
        raise ReviewError(422, "Kịch bản không hợp lệ")
    hooks = [to_nfc(str(h)) for h in body.get("hooks") or []]
    if len(hooks) > max_hooks(ctx):
        raise ReviewError(422, f"Job này đã tính credit cho {max_hooks(ctx)} câu mở đầu, không thêm được nữa")
    try:
        new = SalesScript.model_validate({
            "hooks": hooks, "body": [to_nfc(str(b)) for b in body.get("body") or []],
            "cta": to_nfc(str(body.get("cta") or "")), "caption": to_nfc(str(body.get("caption") or "")),
            "hashtags": [to_nfc(str(t)) for t in body.get("hashtags") or []]})
    except ValidationError as err:
        raise ReviewError(422, _message(err)) from None
    return new.model_dump()


def _message(err: ValidationError) -> str:
    names = {"hooks": "Câu mở đầu", "body": "Lời thân bài", "cta": "Câu kêu gọi", "caption": "Caption",
             "hashtags": "Hashtag"}
    first = err.errors()[0]
    field = names.get(str(first["loc"][0]), "Kịch bản")
    kind = first["type"]
    if kind == "too_short":
        return f"{field}: chưa đủ số dòng hoặc đang để trống"
    if kind == "too_long":
        return f"{field}: quá dài hoặc quá nhiều dòng"
    return f"{field}: {first['msg'].removeprefix('Value error, ')}"


def save(ctx: JobContext, body: dict) -> dict:
    """Ghi kịch bản đã sửa (chỉ khi đang chờ duyệt), giữ `source` cũ, soát lại từ khóa."""
    if not waiting(ctx):
        raise ReviewError(409, "Kịch bản đã duyệt hoặc job không chờ duyệt")
    new = _clean(body, ctx)
    ctx.data["script"] = {**ctx.data.get("script", {}), **new}
    ctx.data["compliance"] = score(ctx.data["script"])
    ctx.save()
    return view(ctx)


def approve(ctx: JobContext) -> None:
    if not waiting(ctx):
        raise ReviewError(409, "Kịch bản đã duyệt hoặc job không chờ duyệt")
    ctx.data["review"] = {"waiting": False, "approved": True}
    ctx.stations.pop("review", None)
    ctx.save()


def rewrite(ctx: JobContext) -> None:
    if not waiting(ctx):
        raise ReviewError(409, "Kịch bản đã duyệt hoặc job không chờ duyệt")
    used, limit = int(ctx.data.get("review_rewrites") or 0), int(settings()["max_rewrites"])
    if used >= limit:
        raise ReviewError(409, f"Mỗi video chỉ viết lại được {limit} lần. Hãy sửa trực tiếp từng câu.")
    for step in REWRITE_STEPS:
        ctx.stations.pop(step, None)
        ctx.data.pop(step, None)
    ctx.data["review_rewrites"] = used + 1
    ctx.save()
