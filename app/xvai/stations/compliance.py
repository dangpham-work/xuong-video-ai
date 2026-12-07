"""Trạm `compliance` (M7): phát hiện và thay từ khóa dễ bị sàn TMĐT quét vi phạm.

Luật ở `config/xvai/compliance_rules.yaml`. So khớp trên chữ NFC, không phân biệt hoa
thường, theo ranh giới từ (chữ có dấu cũng là chữ). Hai chế độ:
- `thay_the`: thay bằng cụm an toàn trong `script` (hook, thân bài, CTA, caption).
- `canh_bao`: giữ nguyên chữ, chỉ chấm điểm 0–100 và liệt kê chỗ vi phạm.
Kết quả ghi vào `ctx.data["compliance"] = {mode, score, hits}`.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import yaml
from loguru import logger

from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.station import StationResult, station
from app.xvai.stations.script import CAPTION_MAX, HOOK_MAX
from app.xvai.vi_text import to_nfc

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "compliance_rules.yaml"
MODES = ("thay_the", "canh_bao")
_B = r"(?<![\w])"  # trước: không phải chữ/số (\w của Python gồm chữ có dấu)
_E = r"(?![\w])"


@lru_cache(maxsize=1)
def load_rules() -> tuple[dict, list[dict]]:
    conf = yaml.safe_load(CONFIG_PATH.read_text("utf-8"))
    rules = []
    for r in conf["rules"]:
        if "regex" in r:
            pattern = re.compile(_B + r["regex"] + _E, re.IGNORECASE)
            text_len = 0
        else:
            phrase = to_nfc(r["phrase"])
            pattern = re.compile(_B + re.escape(phrase) + _E, re.IGNORECASE)
            text_len = len(phrase)
        rules.append({**r, "pattern": pattern, "len": text_len,
                      "except": [re.compile(_B + re.escape(to_nfc(e)) + _E, re.IGNORECASE)
                                 for e in r.get("except", [])]})
    rules.sort(key=lambda r: -r["len"])  # cụm dài khớp trước ("inbox zalo" trước "zalo")
    return conf["groups"], rules


def _sentence_start(text: str, pos: int) -> bool:
    before = text[:pos].rstrip()
    return not before or before[-1] in ".!?\n"


def check_text(text: str, replace: bool) -> tuple[str, list[dict]]:
    """Trả (chữ sau xử lý, danh sách vi phạm). `replace=False` thì chữ giữ nguyên."""
    _, rules = load_rules()
    text = to_nfc(text)
    taken: list[tuple[int, int]] = []
    found: list[tuple[int, int, dict]] = []
    for rule in rules:
        excluded = [m.span() for e in rule["except"] for m in e.finditer(text)]
        for m in rule["pattern"].finditer(text):
            s, e = m.span()
            if any(a <= s and e <= b for a, b in excluded) or any(s < b and a < e for a, b in taken):
                continue
            taken.append((s, e))
            found.append((s, e, rule))
    found.sort(key=lambda x: x[0])
    hits = [{"text": text[s:e], "group": r["group"], "replacement": r.get("replace", "")} for s, e, r in found]
    if not replace:
        return text, hits
    out = text
    for s, e, rule in sorted(found, key=lambda x: -x[0]):
        new = rule.get("replace", "")
        if new and _sentence_start(out, s) and out[s:e][:1].isupper():
            new = new[:1].upper() + new[1:]
        out = out[:s] + new + out[e:]
    out = re.sub(r"\s{2,}", " ", out).replace(" .", ".").replace(" ,", ",").strip()
    return out, hits


def _score(hits: list[dict]) -> int:
    groups, _ = load_rules()
    return max(0, 100 - sum(int(groups[h["group"]]["weight"]) for h in hits))


def run_compliance(ctx: JobContext, params: dict) -> StationResult:
    mode = params.get("mode") or "thay_the"
    if mode not in MODES:
        mode = "thay_the"
    script = ctx.data.get("script")
    if not script:
        ctx.data["compliance"] = {"mode": mode, "score": 100, "hits": []}
        return StationResult(fallback="khong_co_kich_ban", notes=["Không có kịch bản để kiểm từ khóa"])
    log = logger.bind(job_id=ctx.job_id, station="compliance")
    replace = mode == "thay_the"
    hits: list[dict] = []
    notes: list[str] = []
    limits = {"hooks": HOOK_MAX, "caption": CAPTION_MAX}

    def handle(field: str, text: str) -> str:
        new, found = check_text(text, replace)
        hits.extend({"field": field, **h} for h in found)
        limit = limits.get(field)
        if replace and limit and len(new) > limit:
            notes.append(f"Giữ nguyên {field} vì chữ thay thế làm dài quá {limit} ký tự: «{text}»")
            return text
        return new

    for field in ("hooks", "body"):
        script[field] = [handle(field, t) for t in script.get(field, [])]
    for field in ("cta", "caption"):
        if script.get(field):
            script[field] = handle(field, script[field])
    ctx.data["compliance"] = {"mode": mode, "score": _score(hits), "hits": hits}
    log.info("kiểm từ khóa: {} chỗ, điểm {}", len(hits), ctx.data["compliance"]["score"])
    return StationResult(notes=notes)


station("compliance")(run_compliance)
