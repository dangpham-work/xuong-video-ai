"""Trạm `export`: ảnh bìa, caption.txt, metadata.json, báo cáo tiếng Việt."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import yaml
from loguru import logger

from app.xvai.ai_flags import ai_label_on
from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.station import StationResult, station
from app.xvai.pipeline.timeline import load_timeline, timeline_duration

LABELS_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "bao_cao.yaml"
AI_DISCLOSURE = "Generated with Xuong Video AI"


@lru_cache(maxsize=1)
def load_labels() -> dict:
    return yaml.safe_load(LABELS_PATH.read_text("utf-8"))


def _cover(video: Path, dst: Path) -> bool:
    proc = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y", "-ss", "0.5",
                           "-i", str(video), "-frames:v", "1", "-q:v", "3", str(dst)],
                          capture_output=True, text=True, timeout=120, check=False)
    return proc.returncode == 0 and dst.is_file()


def _seconds(a: str | None, b: str | None) -> float | None:
    if not a or not b:
        return None
    return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds()


def _fmt(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def _compliance_lines(ctx: JobContext) -> list[str]:
    result = ctx.data.get("compliance")
    if not result:
        return ["- Không chạy kiểm từ khóa"]
    from app.xvai.stations.compliance import load_rules

    groups, _ = load_rules()
    mode = "tự động thay thế" if result.get("mode") == "thay_the" else "chỉ cảnh báo"
    lines = [f"- Điểm an toàn: {result.get('score', 100)}/100 ({mode})"]
    for h in result.get("hits", []):
        label = groups.get(h["group"], {}).get("label", h["group"])
        new = f" → «{h['replacement']}»" if result.get("mode") == "thay_the" else ""
        lines.append(f"- {h.get('field', '')}: «{h['text']}»{new} ({label})")
    if len(lines) == 1:
        lines.append("- Không thấy từ khóa nhạy cảm")
    return lines


def plan_block(ctx: JobContext) -> dict:
    """Kết quả của trạm lập kế hoạch đã chạy (mỗi công thức dùng một trạm khác nhau)."""
    from app.xvai.stations.render import PLAN_STATIONS

    return next((ctx.data[n] for n in PLAN_STATIONS if ctx.data.get(n)), {})


def _report(ctx: JobContext, meta: dict) -> str:
    labels = load_labels()
    lines = [f"# Báo cáo job {ctx.job_id}", "", f"- Công thức: {meta['recipe'] or '(không rõ)'}",
             f"- Mẫu dựng: {meta['template'] or '(không rõ)'}", f"- Số video: {len(meta['variants'])}", "",
             "## Các trạm", "", "| Trạm | Trạng thái | Thời gian | Dự phòng |", "| :--- | :--- | :--- | :--- |"]
    notes = []
    for name, st in ctx.stations.items():
        sec = _seconds(st.started_at, st.ended_at)
        fb = labels["fallbacks"].get(st.fallback, st.fallback) if st.fallback else ""
        lines.append(f"| {name} | {labels['status'].get(st.status, st.status)} | "
                     f"{_fmt(sec) + ' giây' if sec is not None else ''} | {fb} |")
        notes += [f"- {name}: {n}" for n in st.notes]
        if st.error:
            notes.append(f"- {name}: lỗi: {st.error}")
    lines += ["", "## Ghi chú", "", *(notes or ["- Không có"]), "", "## Kiểm từ khóa sàn", "", *_compliance_lines(ctx),
              "", "## Video", ""]
    for v in meta["variants"]:
        hook = f"hook «{v['hook']}», " if v["hook"] else ""
        lines.append(f"- {v['video']}: {_fmt(v['duration'])} giây, {hook}nhạc {v['music'] or 'không'}, "
                     f"dựng {_fmt(v['render_seconds'])} giây bằng {v['encoder']}")
    extra = plan_block(ctx).get("report") or []
    if extra:
        lines += ["", "## Thống kê", "", *(f"- {x}" for x in extra)]
    cost = ctx.data.get("cost")
    if cost and cost.get("items"):
        lines += ["", "## Chi phí AI", "", f"- Tổng: {cost['usd']:.4f} USD, {_fmt(cost['gpu_seconds'])} giây GPU"]
    return "\n".join(lines) + "\n"


def run_export(ctx: JobContext, params: dict) -> StationResult:
    out = ctx.job_dir / "output"
    out.mkdir(parents=True, exist_ok=True)
    notes: list[str] = []
    script = ctx.data.get("script") or {}
    plan = plan_block(ctx)
    ai_label = ai_label_on(ctx, params.get("ai_label", False))

    caption = script.get("caption", "").strip()
    tags = " ".join(script.get("hashtags") or [])
    (out / "caption.txt").write_text(f"{caption}\n\n{tags}\n", encoding="utf-8")

    variants = []
    for v in (ctx.data.get("render") or {}).get("videos", []):
        k = v["variant"]
        video = ctx.resolve(v["path"])
        if not _cover(video, out / f"v{k}.jpg"):
            notes.append(f"Không tạo được ảnh bìa cho v{k}")
        t = load_timeline(out / f"timeline_v{k}.json")
        variants.append({"variant": k, "video": video.name, "cover": f"v{k}.jpg",
                         "hook": t.metadata.get("hook"), "music": t.metadata.get("music"),
                         "duration": round(timeline_duration(t), 3), "encoder": v["encoder"],
                         "render_seconds": v["seconds"]})
    meta = {"job_id": ctx.job_id, "recipe": ctx.recipe_id, "template": plan.get("template"),
            "ai_label": ai_label, "script_source": script.get("source"), "variants": variants,
            "compliance": ctx.data.get("compliance")}
    if ai_label:
        meta["ai_disclosure"] = AI_DISCLOSURE
    (out / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "bao_cao.md").write_text(_report(ctx, meta), encoding="utf-8")
    ctx.data["export"] = {"files": sorted(p.name for p in out.iterdir() if p.is_file())}
    logger.bind(job_id=ctx.job_id, station="export").info("xuất {} video", len(variants))
    return StationResult(notes=notes)


station("export")(run_export)
